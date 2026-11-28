from typing import List, Optional, Tuple, Dict, Any, Set
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, Module, Lesson, CourseAccessType
from backend.app.models.enrollment import EnrollmentStatus
from backend.app.models.offline_group import OfflineGroup, OfflineStudent
from backend.app.repositories.education_repo import EducationRepository
from backend.app.schemas.education import (
    CourseCreate,
    CourseUpdate,
    CourseRead,
    CourseDetailRead,
    ModuleCreate,
    ModuleUpdate,
    ModuleRead,
    LessonCreate,
    LessonUpdate,
    LessonSummaryRead,
    LessonDetailRead,
    ReorderItem,
    OfflineGroupCreate,
    OfflineGroupRead,
)


class EducationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = EducationRepository(db)

    def _verify_course_ownership_or_admin(self, course: Course, user: User) -> None:
        if user.role == UserRole.ADMIN:
            return
        if user.role == UserRole.INSTRUCTOR and course.created_by == user.id:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ushbu kursni boshqarish uchun sizda yetarli ruxsat yo'q (Faqat egasi yoki Admin boshqara oladi)"
        )

    # =========================================================================
    # Course Catalog & Details
    # =========================================================================

    async def list_catalog(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        difficulty: Optional[str] = None,
        access_type: Optional[str] = None,
        is_published: Optional[bool] = None,
        is_archived: Optional[bool] = False,
        instructor_only: bool = False,
        current_user: Optional[User] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        Public or authenticated course catalog showing published, non-archived courses,
        or role-based course listing for Admin and Instructor management.
        """
        created_by_filter: Optional[uuid.UUID] = None

        if not current_user or current_user.role == UserRole.STUDENT:
            # Enforce public catalog view: only published and non-archived
            is_published = True
            is_archived = False
        elif current_user.role == UserRole.INSTRUCTOR:
            if instructor_only or is_published is not True or is_archived is True:
                created_by_filter = current_user.id
        elif current_user.role == UserRole.ADMIN:
            if instructor_only:
                created_by_filter = current_user.id

        courses, total = await self.repo.list_courses(
            search=search,
            category=category,
            difficulty=difficulty,
            access_type=access_type,
            is_published=is_published,
            is_archived=is_archived,
            created_by=created_by_filter,
            skip=skip,
            limit=limit,
        )

        items: List[CourseRead] = []
        for c in courses:
            total_lessons = sum(len(m.lessons) for m in c.modules)
            total_duration = sum(sum(l.duration_minutes for l in m.lessons) for m in c.modules)
            is_enrolled = False
            progress_pct = 0

            if current_user:
                enr = await self.repo.get_user_enrollment(current_user.id, c.id)
                has_offline = await self.repo.check_offline_group_access(current_user.id, c.id)
                if enr or has_offline:
                    is_enrolled = True
                    completed_ids = await self.repo.get_student_completed_lessons(current_user.id, c.id)
                    if total_lessons > 0:
                        progress_pct = min(100, int((len(completed_ids) / total_lessons) * 100))

            items.append(
                CourseRead(
                    id=c.id,
                    slug=c.slug,
                    title=c.title,
                    description=c.description,
                    cover_image_url=c.cover_image_url,
                    category=c.category,
                    difficulty=c.difficulty,
                    estimated_hours=c.estimated_hours,
                    access_type=c.access_type,
                    price=c.price,
                    free_preview_lessons_count=c.free_preview_lessons_count,
                    learning_objectives=c.learning_objectives or [],
                    is_published=c.is_published,
                    is_archived=c.is_archived,
                    created_by=c.created_by,
                    created_at=c.created_at,
                    updated_at=c.updated_at,
                    modules_count=len(c.modules),
                    lessons_count=total_lessons,
                    total_duration_minutes=total_duration,
                    is_enrolled=is_enrolled,
                    progress_percentage=progress_pct,
                )
            )

        return {
            "items": items,
            "total": total,
            "skip": skip,
            "limit": limit,
        }

    async def get_course_detail(
        self, slug_or_id: str, current_user: Optional[User] = None
    ) -> CourseDetailRead:
        """
        Loads course detail along with syllabus modules and lesson access markers.
        """
        course = None
        try:
            val_uuid = uuid.UUID(slug_or_id)
            course = await self.repo.get_course_by_id(val_uuid)
        except ValueError:
            course = await self.repo.get_course_by_slug(slug_or_id)

        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Kurs topilmadi"
            )

        # Unpublished courses are only visible to Admin or the owning Instructor
        if not course.is_published:
            if not current_user or (
                current_user.role != UserRole.ADMIN
                and not (current_user.role == UserRole.INSTRUCTOR and course.created_by == current_user.id)
            ):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        total_lessons = sum(len(m.lessons) for m in course.modules)
        total_duration = sum(sum(l.duration_minutes for l in m.lessons) for m in course.modules)
        is_enrolled = False
        progress_pct = 0
        completed_set: Set[uuid.UUID] = set()

        if current_user:
            enr = await self.repo.get_user_enrollment(current_user.id, course.id)
            has_offline = await self.repo.check_offline_group_access(current_user.id, course.id)
            if enr or has_offline or current_user.role == UserRole.ADMIN or course.created_by == current_user.id:
                is_enrolled = True
            completed_set = await self.repo.get_student_completed_lessons(current_user.id, course.id)
            if total_lessons > 0:
                progress_pct = min(100, int((len(completed_set) / total_lessons) * 100))

        # Check full access
        has_full_access = False
        if current_user:
            has_full_access = await self.repo.has_course_access(current_user, course)

        # Build module and lesson trees with accessible flags
        modules_data: List[ModuleRead] = []
        global_lesson_idx = 0

        for mod in course.modules:
            lessons_data: List[LessonSummaryRead] = []
            for les in mod.lessons:
                is_preview_allowed = les.is_preview or global_lesson_idx < course.free_preview_lessons_count
                is_accessible = has_full_access or is_preview_allowed

                lessons_data.append(
                    LessonSummaryRead(
                        id=les.id,
                        module_id=les.module_id,
                        title=les.title,
                        slug=les.slug,
                        lesson_type=les.lesson_type,
                        duration_minutes=les.duration_minutes,
                        is_preview=les.is_preview,
                        is_published=les.is_published,
                        order_index=les.order_index,
                        is_completed=les.id in completed_set,
                        is_accessible=is_accessible,
                    )
                )
                global_lesson_idx += 1

            modules_data.append(
                ModuleRead(
                    id=mod.id,
                    course_id=mod.course_id,
                    title=mod.title,
                    description=mod.description,
                    order_index=mod.order_index,
                    lessons=lessons_data,
                )
            )

        return CourseDetailRead(
            id=course.id,
            slug=course.slug,
            title=course.title,
            description=course.description,
            cover_image_url=course.cover_image_url,
            category=course.category,
            difficulty=course.difficulty,
            estimated_hours=course.estimated_hours,
            access_type=course.access_type,
            price=course.price,
            free_preview_lessons_count=course.free_preview_lessons_count,
            learning_objectives=course.learning_objectives or [],
            is_published=course.is_published,
            is_archived=course.is_archived,
            created_by=course.created_by,
            created_at=course.created_at,
            updated_at=course.updated_at,
            modules_count=len(course.modules),
            lessons_count=total_lessons,
            total_duration_minutes=total_duration,
            is_enrolled=is_enrolled,
            progress_percentage=progress_pct,
            modules=modules_data,
        )

    # =========================================================================
    # Course Authoring (Admin & Instructor)
    # =========================================================================

    async def create_course(self, data: CourseCreate, current_user: User) -> Course:
        # Check slug uniqueness
        existing = await self.repo.get_course_by_slug(data.slug)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ushbu slug '{data.slug}' bilan kurs allaqachon mavjud"
            )

        return await self.repo.create_course(data, creator_id=current_user.id)

    async def update_course(
        self, course_id: uuid.UUID, data: CourseUpdate, current_user: User
    ) -> Course:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        self._verify_course_ownership_or_admin(course, current_user)

        if data.slug and data.slug != course.slug:
            existing = await self.repo.get_course_by_slug(data.slug)
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Ushbu slug '{data.slug}' boshqa kurs tomonidan band qilingan"
                )

        return await self.repo.update_course(course, data)

    async def delete_course(self, course_id: uuid.UUID, current_user: User) -> None:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        self._verify_course_ownership_or_admin(course, current_user)
        await self.repo.delete_course(course)

    async def set_course_publish_status(
        self, course_id: uuid.UUID, is_published: bool, current_user: User
    ) -> Course:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        self._verify_course_ownership_or_admin(course, current_user)
        return await self.repo.update_course(course, CourseUpdate(is_published=is_published))

    async def set_course_archive_status(
        self, course_id: uuid.UUID, is_archived: bool, current_user: User
    ) -> Course:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        self._verify_course_ownership_or_admin(course, current_user)
        return await self.repo.update_course(course, CourseUpdate(is_archived=is_archived))

    # =========================================================================
    # Modules & Lessons Authoring
    # =========================================================================

    async def create_module(
        self, course_id: uuid.UUID, data: ModuleCreate, current_user: User
    ) -> Module:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        self._verify_course_ownership_or_admin(course, current_user)
        return await self.repo.create_module(course_id, data)

    async def update_module(
        self, module_id: uuid.UUID, data: ModuleUpdate, current_user: User
    ) -> Module:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modul topilmadi")

        course = await self.repo.get_course_by_id(module.course_id)
        if course:
            self._verify_course_ownership_or_admin(course, current_user)

        return await self.repo.update_module(module, data)

    async def delete_module(self, module_id: uuid.UUID, current_user: User) -> None:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modul topilmadi")

        course = await self.repo.get_course_by_id(module.course_id)
        if course:
            self._verify_course_ownership_or_admin(course, current_user)

        await self.repo.delete_module(module)

    async def reorder_modules(
        self, course_id: uuid.UUID, items: List[ReorderItem], current_user: User
    ) -> None:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        self._verify_course_ownership_or_admin(course, current_user)
        await self.repo.reorder_modules(course_id, items)

    async def create_lesson(
        self, module_id: uuid.UUID, data: LessonCreate, current_user: User
    ) -> Lesson:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modul topilmadi")

        course = await self.repo.get_course_by_id(module.course_id)
        if course:
            self._verify_course_ownership_or_admin(course, current_user)

        return await self.repo.create_lesson(module_id, data)

    async def update_lesson(
        self, lesson_id: uuid.UUID, data: LessonUpdate, current_user: User
    ) -> Lesson:
        lesson = await self.repo.get_lesson_by_id(lesson_id)
        if not lesson:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars topilmadi")

        module = await self.repo.get_module_by_id(lesson.module_id)
        if module:
            course = await self.repo.get_course_by_id(module.course_id)
            if course:
                self._verify_course_ownership_or_admin(course, current_user)

        return await self.repo.update_lesson(lesson, data)

    async def delete_lesson(self, lesson_id: uuid.UUID, current_user: User) -> None:
        lesson = await self.repo.get_lesson_by_id(lesson_id)
        if not lesson:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars topilmadi")

        module = await self.repo.get_module_by_id(lesson.module_id)
        if module:
            course = await self.repo.get_course_by_id(module.course_id)
            if course:
                self._verify_course_ownership_or_admin(course, current_user)

        await self.repo.delete_lesson(lesson)

    async def reorder_lessons(
        self, module_id: uuid.UUID, items: List[ReorderItem], current_user: User
    ) -> None:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modul topilmadi")

        course = await self.repo.get_course_by_id(module.course_id)
        if course:
            self._verify_course_ownership_or_admin(course, current_user)

        await self.repo.reorder_lessons(module_id, items)

    # =========================================================================
    # Student Enrollment & Learning Flow
    # =========================================================================

    async def enroll_course(self, course_id: uuid.UUID, current_user: User) -> Dict[str, Any]:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        if not course.is_published:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ushbu kurs hali chop etilmagan")

        # Check existing enrollment
        existing = await self.repo.get_user_enrollment(current_user.id, course_id)
        if existing:
            return {"success": True, "message": "Siz allaqachon ushbu kursga yozilgansiz", "enrolled": True}

        # Check offline group entitlement
        if await self.repo.check_offline_group_access(current_user.id, course_id):
            enrollment = await self.repo.enroll_student(current_user.id, course_id)
            return {"success": True, "message": "Offline guruh orqali kursga kirish huquqi faollashtirildi", "enrolled": True}

        # If free course: enroll immediately
        if course.access_type in (CourseAccessType.FREE.value, "free") or course.price == 0:
            enrollment = await self.repo.enroll_student(current_user.id, course_id)
            return {"success": True, "message": "Bepul kursga muvaffaqiyatli yozildingiz!", "enrolled": True}

        # Check subscription entitlement for paid/premium courses
        from backend.app.monetization.entitlements import EntitlementService
        try:
            await EntitlementService(self.db).check_course_access(current_user, course.access_type)
            enrollment = await self.repo.enroll_student(current_user.id, course_id)
            return {"success": True, "message": "Obuna huquqi orqali kursga muvaffaqiyatli yozildingiz!", "enrolled": True}
        except PermissionError as e:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=str(e),
            )

    async def get_lesson_for_learning(
        self, course_id: uuid.UUID, lesson_id: uuid.UUID, current_user: Optional[User]
    ) -> LessonDetailRead:
        """
        Loads the lesson for reading/viewing with strict backend access enforcement.
        """
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        lesson = await self.repo.get_lesson_by_id(lesson_id)
        if not lesson:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars topilmadi")

        # Calculate lesson's global index in the syllabus
        global_idx = 0
        found = False
        for mod in course.modules:
            for l in mod.lessons:
                if l.id == lesson_id:
                    found = True
                    break
                global_idx += 1
            if found:
                break

        # Check access permission on backend
        can_access = await self.repo.can_access_lesson(
            user=current_user,
            course=course,
            lesson=lesson,
            lesson_global_index=global_idx,
        )

        if not can_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ushbu darsni ko'rish uchun ruxsat yetarli emas (Dars pullik yoki yopiq modulga tegishli)"
            )

        is_completed = False
        if current_user:
            completed_set = await self.repo.get_student_completed_lessons(current_user.id, course.id)
            is_completed = lesson.id in completed_set

        return LessonDetailRead(
            id=lesson.id,
            module_id=lesson.module_id,
            title=lesson.title,
            slug=lesson.slug,
            lesson_type=lesson.lesson_type,
            duration_minutes=lesson.duration_minutes,
            is_preview=lesson.is_preview,
            is_published=lesson.is_published,
            order_index=lesson.order_index,
            is_completed=is_completed,
            is_accessible=True,
            content_markdown=lesson.content_markdown,
            video_url=lesson.video_url,
            file_attachment_url=lesson.file_attachment_url,
        )

    async def complete_lesson(
        self, course_id: uuid.UUID, lesson_id: uuid.UUID, current_user: User
    ) -> Dict[str, Any]:
        """
        Marks lesson as completed and recalculates overall course progress.
        """
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kurs topilmadi")

        # Automatically enroll if free and not enrolled yet
        await self.repo.enroll_student(current_user.id, course_id)

        prog = await self.repo.mark_lesson_completed(current_user.id, course_id, lesson_id)

        # Recalculate progress
        total_lessons = sum(len(m.lessons) for m in course.modules)
        completed_set = await self.repo.get_student_completed_lessons(current_user.id, course_id)
        progress_pct = 0
        if total_lessons > 0:
            progress_pct = min(100, int((len(completed_set) / total_lessons) * 100))

        # Check if course is now fully completed
        if progress_pct == 100:
            enr = await self.repo.get_user_enrollment(current_user.id, course_id)
            if enr and enr.status != EnrollmentStatus.COMPLETED.value:
                enr.status = EnrollmentStatus.COMPLETED.value
                await self.db.commit()

        return {
            "success": True,
            "lesson_id": lesson_id,
            "course_id": course_id,
            "is_completed": True,
            "completed_lessons_count": len(completed_set),
            "total_lessons_count": total_lessons,
            "course_progress_percentage": progress_pct,
        }

    # =========================================================================
    # Offline Group Management
    # =========================================================================

    async def list_offline_groups(self, current_user: User) -> List[OfflineGroupRead]:
        instructor_id = current_user.id if current_user.role == UserRole.INSTRUCTOR else None
        groups = await self.repo.list_offline_groups(instructor_id=instructor_id)

        return [
            OfflineGroupRead(
                id=g.id,
                name=g.name,
                course_id=g.course_id,
                course_title=g.course.title if g.course else None,
                instructor_id=g.instructor_id,
                instructor_name=g.instructor.full_name if g.instructor else None,
                schedule_info=g.schedule_info,
                is_active=g.is_active,
                students_count=len(g.students),
                created_at=g.created_at,
            )
            for g in groups
        ]

    async def create_offline_group(self, data: OfflineGroupCreate, current_user: User) -> OfflineGroupRead:
        instructor_id = data.instructor_id or current_user.id
        group = await self.repo.create_offline_group(
            name=data.name,
            course_id=data.course_id,
            instructor_id=instructor_id,
            schedule_info=data.schedule_info,
        )
        loaded = await self.repo.get_offline_group_by_id(group.id)
        return OfflineGroupRead(
            id=loaded.id,
            name=loaded.name,
            course_id=loaded.course_id,
            course_title=loaded.course.title if loaded.course else None,
            instructor_id=loaded.instructor_id,
            instructor_name=loaded.instructor.full_name if loaded.instructor else None,
            schedule_info=loaded.schedule_info,
            is_active=loaded.is_active,
            students_count=len(loaded.students),
            created_at=loaded.created_at,
        )
