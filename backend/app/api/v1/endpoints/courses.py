import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, Query, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole
from backend.app.api.deps import get_current_user, get_optional_current_user, require_role
from backend.app.services.education_service import EducationService
from backend.app.services.storage_service import storage_service, ALLOWED_IMAGE_TYPES, ALLOWED_DOC_TYPES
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
    LessonDetailRead,
    ReorderRequest,
    OfflineGroupCreate,
    OfflineGroupRead,
    OfflineStudentAdd,
)

router = APIRouter()


# ============================================================================
# Course Catalog & Public/Personalized Details
# ============================================================================

@router.get("", response_model=Dict[str, Any])
async def list_courses(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    access_type: Optional[str] = Query(None),
    is_published: Optional[bool] = Query(None),
    is_archived: Optional[bool] = Query(False),
    instructor_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Browse public course catalog with search, filters, or admin/instructor course management."""
    service = EducationService(db)
    return await service.list_catalog(
        search=search,
        category=category,
        difficulty=difficulty,
        access_type=access_type,
        is_published=is_published,
        is_archived=is_archived,
        instructor_only=instructor_only,
        current_user=current_user,
        skip=skip,
        limit=limit,
    )


@router.get("/{slug_or_id}", response_model=CourseDetailRead)
async def get_course_detail(
    slug_or_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve course detail with syllabus, preview markers, and accessibility indicators."""
    service = EducationService(db)
    return await service.get_course_detail(slug_or_id, current_user=current_user)


# ============================================================================
# Course Authoring (Admin & Instructor)
# ============================================================================

@router.post("", response_model=CourseDetailRead, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Create a new course (Admin or Instructor)."""
    service = EducationService(db)
    course = await service.create_course(payload, current_user=current_user)
    return await service.get_course_detail(str(course.id), current_user=current_user)


@router.put("/{course_id}", response_model=CourseDetailRead)
async def update_course(
    course_id: uuid.UUID,
    payload: CourseUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Update existing course. Instructor can only edit their own courses."""
    service = EducationService(db)
    await service.update_course(course_id, payload, current_user=current_user)
    return await service.get_course_detail(str(course_id), current_user=current_user)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Delete a course. Instructor can only delete their own courses."""
    service = EducationService(db)
    await service.delete_course(course_id, current_user=current_user)


@router.post("/{course_id}/publish", response_model=CourseDetailRead)
async def publish_course(
    course_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Publish a draft course making it visible in the student catalog."""
    service = EducationService(db)
    await service.set_course_publish_status(course_id, is_published=True, current_user=current_user)
    return await service.get_course_detail(str(course_id), current_user=current_user)


@router.post("/{course_id}/unpublish", response_model=CourseDetailRead)
async def unpublish_course(
    course_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Unpublish a course back into draft mode."""
    service = EducationService(db)
    await service.set_course_publish_status(course_id, is_published=False, current_user=current_user)
    return await service.get_course_detail(str(course_id), current_user=current_user)


@router.post("/{course_id}/archive", response_model=CourseDetailRead)
async def archive_course(
    course_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Archive a course."""
    service = EducationService(db)
    await service.set_course_archive_status(course_id, is_archived=True, current_user=current_user)
    return await service.get_course_detail(str(course_id), current_user=current_user)


# ============================================================================
# Module Management
# ============================================================================

@router.post("/{course_id}/modules", status_code=status.HTTP_201_CREATED)
async def create_module(
    course_id: uuid.UUID,
    payload: ModuleCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Add a new module to a course syllabus."""
    service = EducationService(db)
    return await service.create_module(course_id, payload, current_user=current_user)


@router.put("/modules/{module_id}")
async def update_module(
    module_id: uuid.UUID,
    payload: ModuleUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Edit module metadata."""
    service = EducationService(db)
    return await service.update_module(module_id, payload, current_user=current_user)


@router.delete("/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_module(
    module_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Delete a module and all its lessons."""
    service = EducationService(db)
    await service.delete_module(module_id, current_user=current_user)


@router.post("/{course_id}/modules/reorder")
async def reorder_modules(
    course_id: uuid.UUID,
    payload: ReorderRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Reorder modules in a course."""
    service = EducationService(db)
    await service.reorder_modules(course_id, payload.items, current_user=current_user)
    return {"success": True, "message": "Modullar tartibi yangilandi"}


# ============================================================================
# Lesson Management
# ============================================================================

@router.post("/modules/{module_id}/lessons", status_code=status.HTTP_201_CREATED)
async def create_lesson(
    module_id: uuid.UUID,
    payload: LessonCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Create a new lesson inside a module."""
    service = EducationService(db)
    return await service.create_lesson(module_id, payload, current_user=current_user)


@router.put("/lessons/{lesson_id}")
async def update_lesson(
    lesson_id: uuid.UUID,
    payload: LessonUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Update lesson content, video, attachment or preview flag."""
    service = EducationService(db)
    return await service.update_lesson(lesson_id, payload, current_user=current_user)


@router.delete("/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lesson(
    lesson_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Delete a lesson."""
    service = EducationService(db)
    await service.delete_lesson(lesson_id, current_user=current_user)


@router.post("/modules/{module_id}/lessons/reorder")
async def reorder_lessons(
    module_id: uuid.UUID,
    payload: ReorderRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Reorder lessons inside a module."""
    service = EducationService(db)
    await service.reorder_lessons(module_id, payload.items, current_user=current_user)
    return {"success": True, "message": "Darslar tartibi yangilandi"}


# ============================================================================
# Student Enrollment & Learning Flow
# ============================================================================

@router.post("/{course_id}/enroll")
async def enroll_course(
    course_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Enroll student in free or entitled course."""
    service = EducationService(db)
    return await service.enroll_course(course_id, current_user=current_user)


@router.get("/{course_id}/lessons/{lesson_id}", response_model=LessonDetailRead)
async def get_lesson_for_learning(
    course_id: uuid.UUID,
    lesson_id: uuid.UUID,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Open lesson content. Enforces strict backend access control:
    - Free preview lessons are open.
    - Protected lessons require active enrollment or offline group membership.
    """
    service = EducationService(db)
    return await service.get_lesson_for_learning(course_id, lesson_id, current_user=current_user)


@router.post("/{course_id}/lessons/{lesson_id}/complete")
async def complete_lesson(
    course_id: uuid.UUID,
    lesson_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Mark lesson as completed and recalculate course progress."""
    service = EducationService(db)
    return await service.complete_lesson(course_id, lesson_id, current_user=current_user)


# ============================================================================
# Storage Uploads
# ============================================================================

@router.post("/upload")
async def upload_course_asset(
    file: UploadFile = File(...),
    folder: str = Query("courses", pattern="^(courses|lessons|materials)$"),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    """Upload course thumbnail or lesson document with validation."""
    allowed_types = ALLOWED_IMAGE_TYPES if folder == "courses" else (ALLOWED_IMAGE_TYPES | ALLOWED_DOC_TYPES)
    file_url = await storage_service.save_file(
        file=file,
        subfolder=folder,
        allowed_types=allowed_types,
    )
    return {"url": file_url, "filename": file.filename}


# ============================================================================
# Offline Groups
# ============================================================================

@router.get("/offline-groups/list", response_model=List[OfflineGroupRead])
async def list_offline_groups(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """List offline training groups."""
    service = EducationService(db)
    return await service.list_offline_groups(current_user=current_user)


@router.post("/offline-groups/create", response_model=OfflineGroupRead, status_code=status.HTTP_201_CREATED)
async def create_offline_group(
    payload: OfflineGroupCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Create an offline study group."""
    service = EducationService(db)
    return await service.create_offline_group(payload, current_user=current_user)


@router.post("/offline-groups/{group_id}/students")
async def add_student_to_offline_group(
    group_id: uuid.UUID,
    payload: OfflineStudentAdd,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db)
):
    """Add a student to an offline group granting course access."""
    service = EducationService(db)
    group = await service.repo.get_offline_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offline guruh topilmadi")

    # Resolve student user ID
    target_user_id = payload.user_id
    if not target_user_id and payload.email:
        from sqlalchemy import select
        res = await db.execute(select(User).where(User.email == payload.email))
        student_user = res.scalar_one_or_none()
        if not student_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ushbu emailli foydalanuvchi topilmadi")
        target_user_id = student_user.id

    if not target_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="user_id yoki email kiritilishi shart")

    await service.repo.add_student_to_offline_group(group_id, target_user_id)
    # Also auto-enroll in course
    await service.repo.enroll_student(target_user_id, group.course_id)

    return {"success": True, "message": "O'quvchi offline guruhga biriktirildi va kursga ruxsat berildi"}
