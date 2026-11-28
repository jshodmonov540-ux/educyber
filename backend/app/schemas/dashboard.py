from datetime import datetime
from typing import Optional, List, Dict, Any
import uuid
from pydantic import BaseModel, Field


# ============================================================================
# Student Dashboard Schemas
# ============================================================================

class StudentOverviewStats(BaseModel):
    enrolled_courses_count: int = 0
    completed_lessons_count: int = 0
    active_labs_count: int = 0
    overall_progress_percentage: int = 0
    level: str = "Level 1 - Boshlang'ich"
    xp: int = 0
    next_level_xp: int = 1000
    streak_days: int = 0
    certificates_count: int = 0


class StudentCourseItem(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    cover_image_url: Optional[str] = None
    category: str
    difficulty: str
    total_lessons: int = 0
    completed_lessons: int = 0
    progress_percentage: int = 0
    status: str = "active"
    enrolled_at: datetime


class ContinueLearningItem(BaseModel):
    course_id: uuid.UUID
    course_slug: str
    course_title: str
    lesson_id: uuid.UUID
    lesson_slug: str
    lesson_title: str
    lesson_type: str
    duration_minutes: int
    course_progress_percentage: int
    last_accessed_at: datetime


class RoadmapStageItem(BaseModel):
    id: uuid.UUID
    title: str
    description: Optional[str] = None
    order_index: int


class RoadmapItem(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    icon: Optional[str] = "Shield"
    current_stage: Optional[str] = None
    progress_percentage: int = 0
    stages: List[RoadmapStageItem] = []


class LabSessionItem(BaseModel):
    id: uuid.UUID
    lab_id: uuid.UUID
    lab_slug: str
    lab_title: str
    lab_type: str
    difficulty: str
    status: str
    ip_address: Optional[str] = None
    port: Optional[int] = None
    expires_at: datetime
    created_at: datetime


class UpcomingClassItem(BaseModel):
    id: uuid.UUID
    title: str
    description: Optional[str] = None
    instructor_name: str
    scheduled_at: datetime
    duration_minutes: int
    is_live: bool
    meeting_url: Optional[str] = None


class AchievementItem(BaseModel):
    id: uuid.UUID
    badge_code: str
    title: str
    description: str
    icon: Optional[str] = "Award"
    unlocked_at: datetime


class ActivityItem(BaseModel):
    id: uuid.UUID
    activity_type: str
    title: str
    description: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime


class NotificationItem(BaseModel):
    id: uuid.UUID
    title: str
    message: str
    notification_type: str
    is_read: bool
    created_at: datetime


class StudentDashboardResponse(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    role: str
    overview: StudentOverviewStats
    continue_learning: Optional[ContinueLearningItem] = None
    courses: List[StudentCourseItem] = []
    roadmaps: List[RoadmapItem] = []
    active_labs: List[LabSessionItem] = []
    upcoming_classes: List[UpcomingClassItem] = []
    achievements: List[AchievementItem] = []
    recent_activity: List[ActivityItem] = []
    notifications: List[NotificationItem] = []


# ============================================================================
# Admin Dashboard Schemas
# ============================================================================

class AdminOverviewMetrics(BaseModel):
    total_students: int = 0
    active_students: int = 0
    total_courses: int = 0
    published_courses: int = 0
    total_lessons: int = 0
    active_lab_sessions: int = 0


class CourseEnrollmentStat(BaseModel):
    course_id: uuid.UUID
    course_title: str
    slug: str
    category: str
    enrollments_count: int = 0
    completions_count: int = 0


class RecentStudentRegistration(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    is_verified: bool
    created_at: datetime


class StudentActivityFeedItem(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    user_email: str
    activity_type: str
    title: str
    created_at: datetime


class PlatformHealthStatus(BaseModel):
    status: str
    database_connected: bool
    redis_connected: bool
    celery_status: str
    active_workers: int
    timestamp: datetime


class AdminDashboardResponse(BaseModel):
    metrics: AdminOverviewMetrics
    enrollment_stats: List[CourseEnrollmentStat] = []
    recent_registrations: List[RecentStudentRegistration] = []
    recent_activities: List[StudentActivityFeedItem] = []
    platform_health: PlatformHealthStatus
