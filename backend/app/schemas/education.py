from datetime import datetime
from typing import Optional, List, Any
import uuid
from pydantic import BaseModel, Field


# ============================================================================
# Reorder Schema
# ============================================================================

class ReorderItem(BaseModel):
    id: uuid.UUID
    order_index: int


class ReorderRequest(BaseModel):
    items: List[ReorderItem]


# ============================================================================
# Lesson Schemas
# ============================================================================

class LessonCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=150)
    lesson_type: str = "video"
    content_markdown: Optional[str] = None
    video_url: Optional[str] = None
    file_attachment_url: Optional[str] = None
    duration_minutes: int = 15
    is_preview: bool = False
    is_published: bool = True
    order_index: int = 0


class LessonUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    lesson_type: Optional[str] = None
    content_markdown: Optional[str] = None
    video_url: Optional[str] = None
    file_attachment_url: Optional[str] = None
    duration_minutes: Optional[int] = None
    is_preview: Optional[bool] = None
    is_published: Optional[bool] = None
    order_index: Optional[int] = None


class LessonSummaryRead(BaseModel):
    id: uuid.UUID
    module_id: uuid.UUID
    title: str
    slug: str
    lesson_type: str
    duration_minutes: int
    is_preview: bool
    is_published: bool
    order_index: int
    is_completed: bool = False
    is_accessible: bool = False


class LessonDetailRead(LessonSummaryRead):
    content_markdown: Optional[str] = None
    video_url: Optional[str] = None
    file_attachment_url: Optional[str] = None


# ============================================================================
# Module Schemas
# ============================================================================

class ModuleCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    order_index: int = 0


class ModuleUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    order_index: Optional[int] = None


class ModuleRead(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    description: Optional[str] = None
    order_index: int
    lessons: List[LessonSummaryRead] = []


# ============================================================================
# Course Schemas
# ============================================================================

class CourseCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    slug: str = Field(..., min_length=3, max_length=120)
    description: str
    category: str = "Cybersecurity"
    difficulty: str = "beginner"
    estimated_hours: int = 10
    access_type: str = "free"
    price: int = 0
    free_preview_lessons_count: int = 2
    learning_objectives: List[str] = []
    cover_image_url: Optional[str] = None
    is_published: bool = False


class CourseUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    difficulty: Optional[str] = None
    estimated_hours: Optional[int] = None
    access_type: Optional[str] = None
    price: Optional[int] = None
    free_preview_lessons_count: Optional[int] = None
    learning_objectives: Optional[List[str]] = None
    cover_image_url: Optional[str] = None
    is_published: Optional[bool] = None
    is_archived: Optional[bool] = None


class CourseRead(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    cover_image_url: Optional[str] = None
    category: str
    difficulty: str
    estimated_hours: int
    access_type: str
    price: int
    free_preview_lessons_count: int
    learning_objectives: List[str] = []
    is_published: bool
    is_archived: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    modules_count: int = 0
    lessons_count: int = 0
    total_duration_minutes: int = 0
    is_enrolled: bool = False
    progress_percentage: int = 0


class CourseDetailRead(CourseRead):
    modules: List[ModuleRead] = []


# ============================================================================
# Offline Group Schemas
# ============================================================================

class OfflineGroupCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    course_id: uuid.UUID
    instructor_id: Optional[uuid.UUID] = None
    schedule_info: Optional[str] = None


class OfflineGroupRead(BaseModel):
    id: uuid.UUID
    name: str
    course_id: uuid.UUID
    course_title: Optional[str] = None
    instructor_id: uuid.UUID
    instructor_name: Optional[str] = None
    schedule_info: Optional[str] = None
    is_active: bool
    students_count: int = 0
    created_at: datetime


class OfflineStudentAdd(BaseModel):
    email: Optional[str] = None
    user_id: Optional[uuid.UUID] = None
