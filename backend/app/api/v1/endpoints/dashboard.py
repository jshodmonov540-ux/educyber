from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole
from backend.app.api.deps import get_current_user, require_role
from backend.app.services.dashboard_service import DashboardService
from backend.app.schemas.dashboard import (
    StudentDashboardResponse,
    StudentCourseItem,
    StudentOverviewStats,
    ActivityItem,
    AdminDashboardResponse,
    AdminOverviewMetrics,
    CourseEnrollmentStat,
)

router = APIRouter()


# ============================================================================
# Student Dashboard Endpoints
# ============================================================================

@router.get("/student", response_model=StudentDashboardResponse)
async def get_student_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Returns complete dashboard data for the authenticated student.
    All data is strictly scoped to the student's user ID.
    """
    service = DashboardService(db)
    return await service.get_student_dashboard(current_user)


@router.get("/student/courses", response_model=List[StudentCourseItem])
async def get_student_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns the list of courses the student is currently enrolled in."""
    service = DashboardService(db)
    return await service.repo.get_student_courses(current_user.id)


@router.get("/student/progress", response_model=StudentOverviewStats)
async def get_student_progress(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns high-level learning progress stats for the student."""
    service = DashboardService(db)
    return await service.repo.get_student_overview(current_user.id)


@router.get("/student/activity", response_model=List[ActivityItem])
async def get_student_activity(
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns recent activities for the authenticated student."""
    service = DashboardService(db)
    return await service.repo.get_recent_activities(current_user.id, limit=limit)


# ============================================================================
# Admin Dashboard Endpoints (RBAC Restricted to Admin only)
# ============================================================================

@router.get(
    "/admin/overview",
    response_model=AdminDashboardResponse,
    dependencies=[Depends(require_role(UserRole.ADMIN))]
)
async def get_admin_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Returns platform-level overview metrics, recent registrations,
    enrollment stats, student activities, and platform health.
    Strictly restricted to Admin role.
    """
    service = DashboardService(db)
    return await service.get_admin_dashboard(current_user)


@router.get(
    "/admin/statistics",
    response_model=List[CourseEnrollmentStat],
    dependencies=[Depends(require_role(UserRole.ADMIN))]
)
async def get_admin_course_statistics(
    db: AsyncSession = Depends(get_db)
):
    """Returns course enrollment and completion breakdown for all platform courses."""
    service = DashboardService(db)
    return await service.repo.get_course_enrollment_stats()


@router.get(
    "/admin/recent-activity",
    dependencies=[Depends(require_role(UserRole.ADMIN))]
)
async def get_admin_recent_activity(
    limit: int = Query(default=15, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Returns recent platform-wide student registrations and learning activities."""
    service = DashboardService(db)
    registrations = await service.repo.get_recent_registrations(limit=limit)
    activities = await service.repo.get_recent_student_activities(limit=limit)
    return {
        "recent_registrations": registrations,
        "recent_activities": activities,
    }
