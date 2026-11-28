from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple, Dict, Any, Set
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc, case
from sqlalchemy.orm import selectinload

from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, Module, Lesson
from backend.app.models.enrollment import Enrollment, StudentProgress, EnrollmentStatus
from backend.app.models.lab import Lab, LabSession, LabSessionStatus
from backend.app.models.roadmap import Roadmap, RoadmapStage, UserRoadmapProgress
from backend.app.models.activity import UserActivity, Notification, Achievement, UpcomingClass
from backend.app.schemas.dashboard import (
    StudentOverviewStats,
    StudentCourseItem,
    ContinueLearningItem,
    RoadmapItem,
    RoadmapStageItem,
    LabSessionItem,
    UpcomingClassItem,
    AchievementItem,
    ActivityItem,
    NotificationItem,
    AdminOverviewMetrics,
    CourseEnrollmentStat,
    RecentStudentRegistration,
    StudentActivityFeedItem,
)


class DashboardRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # =========================================================================
    # Student Data Access Methods
    # =========================================================================

    async def get_student_overview(self, user_id: uuid.UUID) -> StudentOverviewStats:
        # 1. Enrolled courses count
        enrolled_stmt = select(func.count(Enrollment.id)).where(
            and_(Enrollment.user_id == user_id, Enrollment.status != EnrollmentStatus.DROPPED.value)
        )
        enrolled_res = await self.db.execute(enrolled_stmt)
        enrolled_count = enrolled_res.scalar() or 0

        # 2. Completed lessons count
        completed_stmt = select(func.count(StudentProgress.id)).where(
            and_(StudentProgress.user_id == user_id, StudentProgress.is_completed == True)
        )
        completed_res = await self.db.execute(completed_stmt)
        completed_count = completed_res.scalar() or 0

        # 3. Active lab sessions count
        lab_stmt = select(func.count(LabSession.id)).where(
            and_(LabSession.user_id == user_id, LabSession.status == LabSessionStatus.RUNNING.value)
        )
        lab_res = await self.db.execute(lab_stmt)
        active_labs = lab_res.scalar() or 0

        # 4. Completed certificates
        cert_stmt = select(func.count(Enrollment.id)).where(
            and_(Enrollment.user_id == user_id, Enrollment.status == EnrollmentStatus.COMPLETED.value)
        )
        cert_res = await self.db.execute(cert_stmt)
        certificates_count = cert_res.scalar() or 0

        # 5. Total lessons across enrolled courses
        total_lessons_stmt = (
            select(func.count(Lesson.id))
            .select_from(Enrollment)
            .join(Course, Course.id == Enrollment.course_id)
            .join(Module, Module.course_id == Course.id)
            .join(Lesson, Lesson.module_id == Module.id)
            .where(and_(Enrollment.user_id == user_id, Enrollment.status != EnrollmentStatus.DROPPED.value))
        )
        total_lessons_res = await self.db.execute(total_lessons_stmt)
        total_lessons = total_lessons_res.scalar() or 0

        overall_progress = 0
        if total_lessons > 0:
            overall_progress = min(100, int((completed_count / total_lessons) * 100))

        # 6. XP calculation formula: 50 XP per completed lesson + 100 XP per active lab + 500 XP per certificate
        xp = (completed_count * 50) + (active_labs * 100) + (certificates_count * 500)

        # Dynamic cyber level based on XP
        if xp >= 5000:
            level = "Level 5 - Expert Lead"
            next_xp = 10000
        elif xp >= 2500:
            level = "Level 4 - Senior Defender"
            next_xp = 5000
        elif xp >= 1000:
            level = "Level 3 - Security Analyst"
            next_xp = 2500
        elif xp >= 300:
            level = "Level 2 - Junior Operator"
            next_xp = 1000
        else:
            level = "Level 1 - Boshlang'ich"
            next_xp = 300

        # 7. Real Learning Streak calculation:
        # Check consecutive calendar days with lesson completion or activity
        streak_days = 0
        dates_stmt = (
            select(func.date(StudentProgress.last_accessed_at).label("act_date"))
            .where(
                and_(
                    StudentProgress.user_id == user_id,
                    StudentProgress.is_completed == True
                )
            )
            .distinct()
        )
        dates_res = await self.db.execute(dates_stmt)
        raw_dates = dates_res.scalars().all()
        act_dates: Set[Any] = set()
        for d in raw_dates:
            if isinstance(d, str):
                try:
                    act_dates.add(datetime.fromisoformat(d.split()[0]).date())
                except Exception:
                    pass
            elif hasattr(d, "year"):
                act_dates.add(d)

        today = datetime.now(timezone.utc).date()
        yesterday = today - timedelta(days=1)
        if today in act_dates or yesterday in act_dates:
            curr = today if today in act_dates else yesterday
            while curr in act_dates:
                streak_days += 1
                curr -= timedelta(days=1)

        return StudentOverviewStats(
            enrolled_courses_count=enrolled_count,
            completed_lessons_count=completed_count,
            active_labs_count=active_labs,
            overall_progress_percentage=overall_progress,
            level=level,
            xp=xp,
            next_level_xp=next_xp,
            streak_days=streak_days,
            certificates_count=certificates_count,
        )

    async def get_student_courses(self, user_id: uuid.UUID) -> List[StudentCourseItem]:
        """
        Retrieves enrolled courses with lessons count and completion progress.
        Optimized with SQL subqueries to eliminate N+1 query execution.
        """
        # Subquery: Total lessons per course
        total_lessons_subq = (
            select(
                Module.course_id.label("course_id"),
                func.count(Lesson.id).label("total_lessons")
            )
            .join(Lesson, Lesson.module_id == Module.id)
            .group_by(Module.course_id)
            .subquery()
        )

        # Subquery: Completed lessons per course for this user
        comp_lessons_subq = (
            select(
                StudentProgress.course_id.label("course_id"),
                func.count(StudentProgress.id).label("completed_lessons")
            )
            .where(
                and_(
                    StudentProgress.user_id == user_id,
                    StudentProgress.is_completed == True
                )
            )
            .group_by(StudentProgress.course_id)
            .subquery()
        )

        # Main query joining courses, enrollments, and aggregated counts in 1 execution
        stmt = (
            select(
                Course,
                Enrollment,
                func.coalesce(total_lessons_subq.c.total_lessons, 0).label("total_lessons"),
                func.coalesce(comp_lessons_subq.c.completed_lessons, 0).label("completed_lessons")
            )
            .join(Enrollment, Course.id == Enrollment.course_id)
            .outerjoin(total_lessons_subq, Course.id == total_lessons_subq.c.course_id)
            .outerjoin(comp_lessons_subq, Course.id == comp_lessons_subq.c.course_id)
            .where(
                and_(
                    Enrollment.user_id == user_id,
                    Enrollment.status != EnrollmentStatus.DROPPED.value
                )
            )
            .order_by(desc(Enrollment.enrolled_at))
        )

        results = await self.db.execute(stmt)
        records = results.all()

        items: List[StudentCourseItem] = []
        for course, enrollment, total_lessons, completed_lessons in records:
            progress_pct = 0
            if total_lessons > 0:
                progress_pct = min(100, int((completed_lessons / total_lessons) * 100))

            items.append(
                StudentCourseItem(
                    id=course.id,
                    slug=course.slug,
                    title=course.title,
                    description=course.description,
                    cover_image_url=course.cover_image_url,
                    category=course.category,
                    difficulty=course.difficulty,
                    total_lessons=int(total_lessons),
                    completed_lessons=int(completed_lessons),
                    progress_percentage=progress_pct,
                    status=enrollment.status,
                    enrolled_at=enrollment.enrolled_at,
                )
            )
        return items

    async def get_continue_learning(self, user_id: uuid.UUID) -> Optional[ContinueLearningItem]:
        # Look for the most recently accessed incomplete student progress
        stmt = (
            select(StudentProgress, Lesson, Course)
            .join(Lesson, StudentProgress.lesson_id == Lesson.id)
            .join(Course, StudentProgress.course_id == Course.id)
            .where(
                and_(
                    StudentProgress.user_id == user_id,
                    StudentProgress.is_completed == False,
                )
            )
            .order_by(desc(StudentProgress.last_accessed_at))
            .limit(1)
        )
        res = await self.db.execute(stmt)
        row = res.first()

        if row:
            progress, lesson, course = row
            # Calculate overall progress for this course
            total_stmt = (
                select(func.count(Lesson.id))
                .select_from(Module)
                .join(Lesson, Lesson.module_id == Module.id)
                .where(Module.course_id == course.id)
            )
            total_res = await self.db.execute(total_stmt)
            total_lessons = total_res.scalar() or 1

            comp_stmt = select(func.count(StudentProgress.id)).where(
                and_(
                    StudentProgress.user_id == user_id,
                    StudentProgress.course_id == course.id,
                    StudentProgress.is_completed == True,
                )
            )
            comp_res = await self.db.execute(comp_stmt)
            completed_count = comp_res.scalar() or 0
            progress_pct = min(100, int((completed_count / total_lessons) * 100))

            return ContinueLearningItem(
                course_id=course.id,
                course_slug=course.slug,
                course_title=course.title,
                lesson_id=lesson.id,
                lesson_slug=lesson.slug,
                lesson_title=lesson.title,
                lesson_type=lesson.lesson_type,
                duration_minutes=lesson.duration_minutes,
                course_progress_percentage=progress_pct,
                last_accessed_at=progress.last_accessed_at,
            )

        # Fallback: find earliest enrolled course that has lessons
        fallback_stmt = (
            select(Enrollment, Course)
            .join(Course, Enrollment.course_id == Course.id)
            .where(
                and_(
                    Enrollment.user_id == user_id,
                    Enrollment.status == EnrollmentStatus.ACTIVE.value,
                )
            )
            .order_by(desc(Enrollment.enrolled_at))
            .limit(1)
        )
        fallback_res = await self.db.execute(fallback_stmt)
        fallback_row = fallback_res.first()

        if fallback_row:
            enrollment, course = fallback_row
            lesson_stmt = (
                select(Lesson)
                .join(Module, Lesson.module_id == Module.id)
                .where(Module.course_id == course.id)
                .order_by(Module.order_index, Lesson.order_index)
                .limit(1)
            )
            lesson_res = await self.db.execute(lesson_stmt)
            first_lesson = lesson_res.scalar_one_or_none()

            if first_lesson:
                return ContinueLearningItem(
                    course_id=course.id,
                    course_slug=course.slug,
                    course_title=course.title,
                    lesson_id=first_lesson.id,
                    lesson_slug=first_lesson.slug,
                    lesson_title=first_lesson.title,
                    lesson_type=first_lesson.lesson_type,
                    duration_minutes=first_lesson.duration_minutes,
                    course_progress_percentage=0,
                    last_accessed_at=enrollment.enrolled_at,
                )
        return None

    async def get_student_roadmaps(self, user_id: uuid.UUID) -> List[RoadmapItem]:
        stmt = (
            select(Roadmap)
            .options(selectinload(Roadmap.stages))
            .where(Roadmap.is_published == True)
            .order_by(Roadmap.created_at)
        )
        res = await self.db.execute(stmt)
        roadmaps = res.scalars().all()

        items: List[RoadmapItem] = []
        for rm in roadmaps:
            prog_stmt = select(UserRoadmapProgress).where(
                and_(
                    UserRoadmapProgress.user_id == user_id,
                    UserRoadmapProgress.roadmap_id == rm.id,
                )
            )
            prog_res = await self.db.execute(prog_stmt)
            user_prog = prog_res.scalar_one_or_none()

            current_stage_title = None
            progress_pct = 0
            if user_prog:
                progress_pct = user_prog.progress_percentage
                if user_prog.current_stage_id:
                    for stage in rm.stages:
                        if stage.id == user_prog.current_stage_id:
                            current_stage_title = stage.title
                            break

            stages_data = [
                RoadmapStageItem(
                    id=st.id,
                    title=st.title,
                    description=st.description,
                    order_index=st.order_index,
                )
                for st in rm.stages
            ]

            items.append(
                RoadmapItem(
                    id=rm.id,
                    slug=rm.slug,
                    title=rm.title,
                    description=rm.description,
                    icon=rm.icon,
                    current_stage=current_stage_title or (rm.stages[0].title if rm.stages else None),
                    progress_percentage=progress_pct,
                    stages=stages_data,
                )
            )
        return items

    async def get_active_labs(self, user_id: uuid.UUID) -> List[LabSessionItem]:
        stmt = (
            select(LabSession, Lab)
            .join(Lab, LabSession.lab_id == Lab.id)
            .where(
                and_(
                    LabSession.user_id == user_id,
                    LabSession.status.in_([LabSessionStatus.PROVISIONING.value, LabSessionStatus.RUNNING.value]),
                )
            )
            .order_by(desc(LabSession.created_at))
        )
        res = await self.db.execute(stmt)
        records = res.all()

        return [
            LabSessionItem(
                id=session.id,
                lab_id=lab.id,
                lab_slug=lab.slug,
                lab_title=lab.title,
                lab_type=lab.lab_type,
                difficulty=lab.difficulty,
                status=session.status,
                ip_address=session.ip_address,
                port=session.port,
                expires_at=session.expires_at,
                created_at=session.created_at,
            )
            for session, lab in records
        ]

    async def get_upcoming_classes(self, limit: int = 5) -> List[UpcomingClassItem]:
        stmt = (
            select(UpcomingClass)
            .order_by(UpcomingClass.scheduled_at)
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        classes = res.scalars().all()

        return [
            UpcomingClassItem(
                id=c.id,
                title=c.title,
                description=c.description,
                instructor_name=c.instructor_name,
                scheduled_at=c.scheduled_at,
                duration_minutes=c.duration_minutes,
                is_live=c.is_live,
                meeting_url=c.meeting_url,
            )
            for c in classes
        ]

    async def get_achievements(self, user_id: uuid.UUID) -> List[AchievementItem]:
        stmt = (
            select(Achievement)
            .where(Achievement.user_id == user_id)
            .order_by(desc(Achievement.unlocked_at))
        )
        res = await self.db.execute(stmt)
        achievements = res.scalars().all()

        return [
            AchievementItem(
                id=a.id,
                badge_code=a.badge_code,
                title=a.title,
                description=a.description,
                icon=a.icon,
                unlocked_at=a.unlocked_at,
            )
            for a in achievements
        ]

    async def get_recent_activities(self, user_id: uuid.UUID, limit: int = 10) -> List[ActivityItem]:
        stmt = (
            select(UserActivity)
            .where(UserActivity.user_id == user_id)
            .order_by(desc(UserActivity.created_at))
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        activities = res.scalars().all()

        return [
            ActivityItem(
                id=act.id,
                activity_type=act.activity_type,
                title=act.title,
                description=act.description,
                metadata_json=act.metadata_json,
                created_at=act.created_at,
            )
            for act in activities
        ]

    async def get_notifications(self, user_id: uuid.UUID, limit: int = 10) -> List[NotificationItem]:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(desc(Notification.created_at))
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        notifications = res.scalars().all()

        return [
            NotificationItem(
                id=n.id,
                title=n.title,
                message=n.message,
                notification_type=n.notification_type,
                is_read=n.is_read,
                created_at=n.created_at,
            )
            for n in notifications
        ]

    # =========================================================================
    # Admin Data Access Methods
    # =========================================================================

    async def get_admin_metrics(self) -> AdminOverviewMetrics:
        # Total students
        students_stmt = select(func.count(User.id)).where(User.role == UserRole.STUDENT)
        students_res = await self.db.execute(students_stmt)
        total_students = students_res.scalar() or 0

        # Active students
        active_stmt = select(func.count(User.id)).where(
            and_(User.role == UserRole.STUDENT, User.is_active == True)
        )
        active_res = await self.db.execute(active_stmt)
        active_students = active_res.scalar() or 0

        # Total courses
        courses_stmt = select(func.count(Course.id))
        courses_res = await self.db.execute(courses_stmt)
        total_courses = courses_res.scalar() or 0

        # Published courses
        published_stmt = select(func.count(Course.id)).where(Course.is_published == True)
        published_res = await self.db.execute(published_stmt)
        published_courses = published_res.scalar() or 0

        # Total lessons
        lessons_stmt = select(func.count(Lesson.id))
        lessons_res = await self.db.execute(lessons_stmt)
        total_lessons = lessons_res.scalar() or 0

        # Active lab sessions
        labs_stmt = select(func.count(LabSession.id)).where(
            LabSession.status == LabSessionStatus.RUNNING.value
        )
        labs_res = await self.db.execute(labs_stmt)
        active_labs = labs_res.scalar() or 0

        return AdminOverviewMetrics(
            total_students=total_students,
            active_students=active_students,
            total_courses=total_courses,
            published_courses=published_courses,
            total_lessons=total_lessons,
            active_lab_sessions=active_labs,
        )

    async def get_course_enrollment_stats(self) -> List[CourseEnrollmentStat]:
        """
        Retrieves course enrollment and completion breakdown for all courses.
        Optimized with aggregation subquery to eliminate N+1 loop queries.
        """
        # Subquery: Count active enrollments and completions per course
        enr_subq = (
            select(
                Enrollment.course_id.label("course_id"),
                func.count(Enrollment.id).label("enrollments_count"),
                func.sum(
                    case(
                        (Enrollment.status == EnrollmentStatus.COMPLETED.value, 1),
                        else_=0
                    )
                ).label("completions_count")
            )
            .where(Enrollment.status != EnrollmentStatus.DROPPED.value)
            .group_by(Enrollment.course_id)
            .subquery()
        )

        stmt = (
            select(
                Course,
                func.coalesce(enr_subq.c.enrollments_count, 0).label("enrollments_count"),
                func.coalesce(enr_subq.c.completions_count, 0).label("completions_count")
            )
            .outerjoin(enr_subq, Course.id == enr_subq.c.course_id)
            .order_by(Course.created_at)
        )

        results = await self.db.execute(stmt)
        records = results.all()

        return [
            CourseEnrollmentStat(
                course_id=course.id,
                course_title=course.title,
                slug=course.slug,
                category=course.category,
                enrollments_count=int(enrollments_count),
                completions_count=int(completions_count),
            )
            for course, enrollments_count, completions_count in records
        ]

    async def get_recent_registrations(self, limit: int = 10) -> List[RecentStudentRegistration]:
        stmt = (
            select(User)
            .where(User.role == UserRole.STUDENT)
            .order_by(desc(User.created_at))
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        users = res.scalars().all()

        return [
            RecentStudentRegistration(
                id=u.id,
                full_name=u.full_name,
                email=u.email,
                is_active=u.is_active,
                is_verified=u.is_verified,
                created_at=u.created_at,
            )
            for u in users
        ]

    async def get_recent_student_activities(self, limit: int = 15) -> List[StudentActivityFeedItem]:
        stmt = (
            select(UserActivity, User)
            .join(User, UserActivity.user_id == User.id)
            .order_by(desc(UserActivity.created_at))
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        rows = res.all()

        return [
            StudentActivityFeedItem(
                id=act.id,
                user_id=u.id,
                user_name=u.full_name,
                user_email=u.email,
                activity_type=act.activity_type,
                title=act.title,
                created_at=act.created_at,
            )
            for act, u in rows
        ]
