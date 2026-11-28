from datetime import datetime, timezone
import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from fastapi import HTTPException, status

from backend.app.models.user import User, UserRole
from backend.app.repositories.dashboard_repo import DashboardRepository
from backend.app.schemas.dashboard import (
    StudentDashboardResponse,
    AdminDashboardResponse,
    PlatformHealthStatus,
)
from backend.app.core.redis import get_redis_client


class DashboardService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = DashboardRepository(db)

    async def get_student_dashboard(self, current_user: User) -> StudentDashboardResponse:
        """
        Builds the complete student dashboard strictly isolated to the authenticated user.
        Ensures zero data leakage from other users.
        """
        user_id = current_user.id

        overview = await self.repo.get_student_overview(user_id)
        continue_learning = await self.repo.get_continue_learning(user_id)
        courses = await self.repo.get_student_courses(user_id)
        roadmaps = await self.repo.get_student_roadmaps(user_id)
        active_labs = await self.repo.get_active_labs(user_id)
        upcoming_classes = await self.repo.get_upcoming_classes(limit=5)
        achievements = await self.repo.get_achievements(user_id)
        recent_activity = await self.repo.get_recent_activities(user_id, limit=10)
        notifications = await self.repo.get_notifications(user_id, limit=10)

        return StudentDashboardResponse(
            user_id=user_id,
            full_name=current_user.full_name,
            email=current_user.email,
            role=current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role),
            overview=overview,
            continue_learning=continue_learning,
            courses=courses,
            roadmaps=roadmaps,
            active_labs=active_labs,
            upcoming_classes=upcoming_classes,
            achievements=achievements,
            recent_activity=recent_activity,
            notifications=notifications,
        )

    async def get_admin_dashboard(self, current_user: User) -> AdminDashboardResponse:
        """
        Builds the platform-wide administrator analytics and health dashboard.
        Requires Admin role.
        """
        if current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ushbu boshqaruv paneliga faqat administratorlar kira oladi"
            )

        metrics = await self.repo.get_admin_metrics()
        enrollment_stats = await self.repo.get_course_enrollment_stats()
        recent_registrations = await self.repo.get_recent_registrations(limit=10)
        recent_activities = await self.repo.get_recent_student_activities(limit=15)

        # Platform health probe
        db_healthy = False
        try:
            await self.db.execute(text("SELECT 1"))
            db_healthy = True
        except Exception:
            db_healthy = False

        redis_healthy = False
        try:
            redis = await get_redis_client()
            if redis:
                await redis.ping()
                redis_healthy = True
        except Exception:
            redis_healthy = False

        overall_status = "healthy" if db_healthy else "degraded"

        health = PlatformHealthStatus(
            status=overall_status,
            database_connected=db_healthy,
            redis_connected=redis_healthy,
            celery_status="online" if redis_healthy else "offline_or_fallback",
            active_workers=1 if redis_healthy else 0,
            timestamp=datetime.now(timezone.utc),
        )

        return AdminDashboardResponse(
            metrics=metrics,
            enrollment_stats=enrollment_stats,
            recent_registrations=recent_registrations,
            recent_activities=recent_activities,
            platform_health=health,
        )
