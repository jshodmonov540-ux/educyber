from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any, Set
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, update, delete
from sqlalchemy.orm import selectinload

from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, Module, Lesson, CourseAccessType
from backend.app.models.enrollment import Enrollment, StudentProgress, EnrollmentStatus
from backend.app.models.offline_group import OfflineGroup, OfflineStudent
from backend.app.models.activity import UserActivity
from backend.app.schemas.education import (
    CourseCreate,
    CourseUpdate,
    ModuleCreate,
    ModuleUpdate,
    LessonCreate,
    LessonUpdate,
    ReorderItem,
)


class EducationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # =========================================================================
    # Course Methods
    # =========================================================================

    async def list_courses(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        difficulty: Optional[str] = None,
        access_type: Optional[str] = None,
        is_published: Optional[bool] = None,
        is_archived: Optional[bool] = False,
        created_by: Optional[uuid.UUID] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[Course], int]:
        query = select(Course)

        if is_archived is not None:
            query = query.where(Course.is_archived == is_archived)
        if is_published is not None:
            query = query.where(Course.is_published == is_published)
        if category:
            query = query.where(Course.category.ilike(f"%{category}%"))
        if difficulty:
            query = query.where(Course.difficulty == difficulty)
        if access_type:
            query = query.where(Course.access_type == access_type)
        if created_by:
            query = query.where(Course.created_by == created_by)
        if search:
            query = query.where(
                or_(
                    Course.title.ilike(f"%{search}%"),
                    Course.description.ilike(f"%{search}%"),
                    Course.slug.ilike(f"%{search}%"),
                )
            )

        # Count total
        count_stmt = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_stmt)
        total = total_res.scalar() or 0

        # Execute paginated query with modules & lessons preloaded
        query = (
            query.options(
                selectinload(Course.modules).selectinload(Module.lessons)
            )
            .order_by(desc(Course.created_at))
            .offset(skip)
            .limit(limit)
        )
        res = await self.db.execute(query)
        courses = res.scalars().all()
        return courses, total

    async def get_course_by_id(self, course_id: uuid.UUID) -> Optional[Course]:
        stmt = (
            select(Course)
            .options(selectinload(Course.modules).selectinload(Module.lessons))
            .where(Course.id == course_id)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_course_by_slug(self, slug: str) -> Optional[Course]:
        stmt = (
            select(Course)
            .options(selectinload(Course.modules).selectinload(Module.lessons))
            .where(Course.slug == slug)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_course(self, data: CourseCreate, creator_id: uuid.UUID) -> Course:
        course = Course(
            slug=data.slug,
            title=data.title,
            description=data.description,
            category=data.category,
            difficulty=data.difficulty,
            estimated_hours=data.estimated_hours,
            access_type=data.access_type,
            price=data.price,
            free_preview_lessons_count=data.free_preview_lessons_count,
            learning_objectives=data.learning_objectives,
            cover_image_url=data.cover_image_url,
            is_published=data.is_published,
            is_archived=False,
            created_by=creator_id,
        )
        self.db.add(course)
        await self.db.commit()
        await self.db.refresh(course)
        return course

    async def update_course(self, course: Course, data: CourseUpdate) -> Course:
        update_dict = data.model_dump(exclude_unset=True)
        for key, val in update_dict.items():
            setattr(course, key, val)
        await self.db.commit()
        await self.db.refresh(course)
        return course

    async def delete_course(self, course: Course) -> None:
        await self.db.delete(course)
        await self.db.commit()

    # =========================================================================
    # Module Methods
    # =========================================================================

    async def get_module_by_id(self, module_id: uuid.UUID) -> Optional[Module]:
        stmt = select(Module).options(selectinload(Module.lessons)).where(Module.id == module_id)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_module(self, course_id: uuid.UUID, data: ModuleCreate) -> Module:
        # If order_index not set, place at end
        if data.order_index == 0:
            max_order_stmt = select(func.coalesce(func.max(Module.order_index), -1)).where(
                Module.course_id == course_id
            )
            max_order_res = await self.db.execute(max_order_stmt)
            max_order = max_order_res.scalar() or -1
            order_index = max_order + 1
        else:
            order_index = data.order_index

        module = Module(
            course_id=course_id,
            title=data.title,
            description=data.description,
            order_index=order_index,
        )
        self.db.add(module)
        await self.db.commit()
        await self.db.refresh(module)
        return module

    async def update_module(self, module: Module, data: ModuleUpdate) -> Module:
        update_dict = data.model_dump(exclude_unset=True)
        for key, val in update_dict.items():
            setattr(module, key, val)
        await self.db.commit()
        await self.db.refresh(module)
        return module

    async def delete_module(self, module: Module) -> None:
        await self.db.delete(module)
        await self.db.commit()

    async def reorder_modules(self, course_id: uuid.UUID, items: List[ReorderItem]) -> None:
        for item in items:
            await self.db.execute(
                update(Module)
                .where(and_(Module.id == item.id, Module.course_id == course_id))
                .values(order_index=item.order_index)
            )
        await self.db.commit()

    # =========================================================================
    # Lesson Methods
    # =========================================================================

    async def get_lesson_by_id(self, lesson_id: uuid.UUID) -> Optional[Lesson]:
        stmt = select(Lesson).where(Lesson.id == lesson_id)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_lesson(self, module_id: uuid.UUID, data: LessonCreate) -> Lesson:
        if data.order_index == 0:
            max_order_stmt = select(func.coalesce(func.max(Lesson.order_index), -1)).where(
                Lesson.module_id == module_id
            )
            max_order_res = await self.db.execute(max_order_stmt)
            max_order = max_order_res.scalar() or -1
            order_index = max_order + 1
        else:
            order_index = data.order_index

        lesson = Lesson(
            module_id=module_id,
            title=data.title,
            slug=data.slug,
            lesson_type=data.lesson_type,
            content_markdown=data.content_markdown,
            video_url=data.video_url,
            file_attachment_url=data.file_attachment_url,
            duration_minutes=data.duration_minutes,
            is_preview=data.is_preview,
            is_published=data.is_published,
            order_index=order_index,
        )
        self.db.add(lesson)
        await self.db.commit()
        await self.db.refresh(lesson)
        return lesson

    async def update_lesson(self, lesson: Lesson, data: LessonUpdate) -> Lesson:
        update_dict = data.model_dump(exclude_unset=True)
        for key, val in update_dict.items():
            setattr(lesson, key, val)
        await self.db.commit()
        await self.db.refresh(lesson)
        return lesson

    async def delete_lesson(self, lesson: Lesson) -> None:
        await self.db.delete(lesson)
        await self.db.commit()

    async def reorder_lessons(self, module_id: uuid.UUID, items: List[ReorderItem]) -> None:
        for item in items:
            await self.db.execute(
                update(Lesson)
                .where(and_(Lesson.id == item.id, Lesson.module_id == module_id))
                .values(order_index=item.order_index)
            )
        await self.db.commit()

    # =========================================================================
    # Enrollment & Access Control Methods
    # =========================================================================

    async def get_user_enrollment(self, user_id: uuid.UUID, course_id: uuid.UUID) -> Optional[Enrollment]:
        stmt = select(Enrollment).where(
            and_(
                Enrollment.user_id == user_id,
                Enrollment.course_id == course_id,
                Enrollment.status != EnrollmentStatus.DROPPED.value,
            )
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def enroll_student(self, user_id: uuid.UUID, course_id: uuid.UUID) -> Enrollment:
        existing = await self.get_user_enrollment(user_id, course_id)
        if existing:
            return existing

        enrollment = Enrollment(
            user_id=user_id,
            course_id=course_id,
            status=EnrollmentStatus.ACTIVE.value,
        )
        self.db.add(enrollment)
        
        # Log activity
        course_stmt = select(Course.title).where(Course.id == course_id)
        c_res = await self.db.execute(course_stmt)
        c_title = c_res.scalar() or "Kurs"
        act = UserActivity(
            user_id=user_id,
            activity_type="course_enrolled",
            title=f"Kursga yozildi: {c_title}"
        )
        self.db.add(act)

        await self.db.commit()
        await self.db.refresh(enrollment)
        return enrollment

    async def check_offline_group_access(self, user_id: uuid.UUID, course_id: uuid.UUID) -> bool:
        """
        Returns True if the student is actively enrolled in an offline group for this course.
        """
        stmt = (
            select(OfflineStudent.id)
            .join(OfflineGroup, OfflineStudent.group_id == OfflineGroup.id)
            .where(
                and_(
                    OfflineStudent.user_id == user_id,
                    OfflineGroup.course_id == course_id,
                    OfflineGroup.is_active == True,
                )
            )
        )
        res = await self.db.execute(stmt)
        return res.first() is not None

    async def has_course_access(self, user: User, course: Course) -> bool:
        """
        Checks if user has complete access to the entire course:
        - Admin has full access.
        - Instructor who created the course has full access.
        - Free course enrolled student has access.
        - Offline group student has access.
        - Enrolled student has access.
        """
        if user.role == UserRole.ADMIN:
            return True
        if user.role == UserRole.INSTRUCTOR and course.created_by == user.id:
            return True

        # Check offline group entitlement
        if await self.check_offline_group_access(user.id, course.id):
            return True

        # Check online enrollment
        enr = await self.get_user_enrollment(user.id, course.id)
        if enr and enr.status in (EnrollmentStatus.ACTIVE.value, EnrollmentStatus.COMPLETED.value):
            return True

        return False

    async def can_access_lesson(
        self,
        user: Optional[User],
        course: Course,
        lesson: Lesson,
        lesson_global_index: int = 0
    ) -> bool:
        """
        Evaluates whether a user can view full lesson contents (video, files, markdown).
        Strictly enforced on the backend.
        """
        # 1. Preview lessons are open even for unauthenticated or non-enrolled students
        if lesson.is_preview or lesson_global_index < course.free_preview_lessons_count:
            return True

        # 2. Non-preview lessons require authenticated user with valid access
        if not user:
            return False

        return await self.has_course_access(user, course)

    # =========================================================================
    # Student Progress Methods
    # =========================================================================

    async def get_student_completed_lessons(
        self, user_id: uuid.UUID, course_id: uuid.UUID
    ) -> Set[uuid.UUID]:
        stmt = select(StudentProgress.lesson_id).where(
            and_(
                StudentProgress.user_id == user_id,
                StudentProgress.course_id == course_id,
                StudentProgress.is_completed == True,
            )
        )
        res = await self.db.execute(stmt)
        return set(res.scalars().all())

    async def mark_lesson_completed(
        self, user_id: uuid.UUID, course_id: uuid.UUID, lesson_id: uuid.UUID
    ) -> StudentProgress:
        stmt = select(StudentProgress).where(
            and_(
                StudentProgress.user_id == user_id,
                StudentProgress.lesson_id == lesson_id,
            )
        )
        res = await self.db.execute(stmt)
        prog = res.scalar_one_or_none()
        now = datetime.now(timezone.utc)

        if prog:
            prog.is_completed = True
            prog.last_accessed_at = now
            if not prog.completed_at:
                prog.completed_at = now
        else:
            prog = StudentProgress(
                user_id=user_id,
                course_id=course_id,
                lesson_id=lesson_id,
                is_completed=True,
                last_accessed_at=now,
                completed_at=now,
            )
            self.db.add(prog)

        # Log activity
        les_stmt = select(Lesson.title).where(Lesson.id == lesson_id)
        l_res = await self.db.execute(les_stmt)
        l_title = l_res.scalar() or "Dars"
        act = UserActivity(
            user_id=user_id,
            activity_type="lesson_completed",
            title=f"Dars yakunlandi: {l_title}"
        )
        self.db.add(act)

        await self.db.commit()
        await self.db.refresh(prog)
        return prog

    # =========================================================================
    # Offline Group Methods
    # =========================================================================

    async def list_offline_groups(
        self, instructor_id: Optional[uuid.UUID] = None
    ) -> List[OfflineGroup]:
        stmt = (
            select(OfflineGroup)
            .options(
                selectinload(OfflineGroup.course),
                selectinload(OfflineGroup.instructor),
                selectinload(OfflineGroup.students),
            )
            .order_by(desc(OfflineGroup.created_at))
        )
        if instructor_id:
            stmt = stmt.where(OfflineGroup.instructor_id == instructor_id)
        res = await self.db.execute(stmt)
        return res.scalars().all()

    async def get_offline_group_by_id(self, group_id: uuid.UUID) -> Optional[OfflineGroup]:
        stmt = (
            select(OfflineGroup)
            .options(
                selectinload(OfflineGroup.course),
                selectinload(OfflineGroup.instructor),
                selectinload(OfflineGroup.students),
            )
            .where(OfflineGroup.id == group_id)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_offline_group(
        self,
        name: str,
        course_id: uuid.UUID,
        instructor_id: uuid.UUID,
        schedule_info: Optional[str] = None
    ) -> OfflineGroup:
        group = OfflineGroup(
            name=name,
            course_id=course_id,
            instructor_id=instructor_id,
            schedule_info=schedule_info,
            is_active=True,
        )
        self.db.add(group)
        await self.db.commit()
        await self.db.refresh(group)
        return group

    async def add_student_to_offline_group(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> OfflineStudent:
        stmt = select(OfflineStudent).where(
            and_(
                OfflineStudent.group_id == group_id,
                OfflineStudent.user_id == user_id,
            )
        )
        res = await self.db.execute(stmt)
        existing = res.scalar_one_or_none()
        if existing:
            return existing

        offline_student = OfflineStudent(group_id=group_id, user_id=user_id)
        self.db.add(offline_student)
        await self.db.commit()
        await self.db.refresh(offline_student)
        return offline_student
