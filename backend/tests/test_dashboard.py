from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, Module, Lesson, CourseDifficulty, CourseAccessType, LessonType
from backend.app.models.enrollment import Enrollment, StudentProgress, EnrollmentStatus
from backend.app.models.lab import Lab, LabSession, LabSessionStatus, LabType, LabDifficulty
from backend.app.models.roadmap import Roadmap, RoadmapStage, UserRoadmapProgress
from backend.app.models.activity import UserActivity, Notification, Achievement, UpcomingClass


async def create_user(db: AsyncSession, email: str, role: UserRole, full_name: str) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password("DashboardTest123!"),
        role=role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def get_token(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "DashboardTest123!"
    })
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_student_dashboard_empty_state(client: TestClient, db_session: AsyncSession):
    """Verifies clean empty state when student has no enrollments or activities."""
    student = await create_user(db_session, "empty_student@pca.uz", UserRole.STUDENT, "Azizbek Student")
    token = get_token(client, "empty_student@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/v1/dashboard/student", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["full_name"] == "Azizbek Student"
    assert data["email"] == "empty_student@pca.uz"
    assert data["role"] == "student"
    assert data["overview"]["enrolled_courses_count"] == 0
    assert data["overview"]["completed_lessons_count"] == 0
    assert data["overview"]["active_labs_count"] == 0
    assert data["overview"]["overall_progress_percentage"] == 0
    assert data["continue_learning"] is None
    assert data["courses"] == []
    assert data["active_labs"] == []
    assert data["achievements"] == []
    assert data["recent_activity"] == []


@pytest.mark.asyncio
async def test_student_dashboard_populated_data(client: TestClient, db_session: AsyncSession):
    """Verifies student dashboard calculates exact metrics from database records."""
    admin = await create_user(db_session, "instructor@pca.uz", UserRole.INSTRUCTOR, "Ustoz Instructor")
    student = await create_user(db_session, "sardor@pca.uz", UserRole.STUDENT, "Sardor O'quvchi")

    # 1. Create Course, Modules, Lessons
    course = Course(
        slug="soc-analyst-fundamentals",
        title="SOC Analyst Fundamentals",
        description="Security Operations Center asoslari",
        category="SOC",
        difficulty=CourseDifficulty.INTERMEDIATE.value,
        estimated_hours=20,
        access_type=CourseAccessType.MIXED.value,
        is_published=True,
        created_by=admin.id,
    )
    db_session.add(course)
    await db_session.flush()

    mod1 = Module(course_id=course.id, title="Kirish va asoslar", order_index=1)
    db_session.add(mod1)
    await db_session.flush()

    l1 = Lesson(module_id=mod1.id, title="SOC nima?", slug="soc-nima", lesson_type=LessonType.VIDEO.value, duration_minutes=15, order_index=1)
    l2 = Lesson(module_id=mod1.id, title="SOC arxitekturasi", slug="soc-arxitekturasi", lesson_type=LessonType.VIDEO.value, duration_minutes=20, order_index=2)
    db_session.add_all([l1, l2])
    await db_session.flush()

    # 2. Enroll student & record 1 completed lesson
    enrollment = Enrollment(user_id=student.id, course_id=course.id, status=EnrollmentStatus.ACTIVE.value)
    progress1 = StudentProgress(user_id=student.id, course_id=course.id, lesson_id=l1.id, is_completed=True)
    progress2 = StudentProgress(user_id=student.id, course_id=course.id, lesson_id=l2.id, is_completed=False, last_accessed_at=datetime.now(timezone.utc))
    db_session.add_all([enrollment, progress1, progress2])

    # 3. Create Lab & Active Session
    lab = Lab(
        slug="soc-log-tahlili",
        title="SOC: Log tahlili amaliyoti",
        description="Linux authentication loglarini tahlil qilish",
        lab_type=LabType.VM.value,
        difficulty=LabDifficulty.MEDIUM.value,
        is_published=True,
    )
    db_session.add(lab)
    await db_session.flush()

    session = LabSession(
        user_id=student.id,
        lab_id=lab.id,
        status=LabSessionStatus.RUNNING.value,
        ip_address="10.0.12.44",
        port=2222,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
    )
    db_session.add(session)

    # 4. Create Achievement, Activity, Notification, UpcomingClass
    ach = Achievement(user_id=student.id, badge_code="first_lab", title="Birinchi lab", description="Birinchi laboratoriyani boshladingiz!")
    act = UserActivity(user_id=student.id, activity_type="lesson_completed", title="Dars yakunlandi: SOC nima?")
    notif = Notification(user_id=student.id, title="Yangi vazifa", message="Bugungi laboratoriya topshirig'i yuklandi.")
    cls = UpcomingClass(
        course_id=course.id,
        title="Networking: TCP/IP va asosiy protokollar",
        instructor_name="Ustoz Instructor",
        scheduled_at=datetime.now(timezone.utc) + timedelta(days=1),
        duration_minutes=90,
        is_live=True,
    )
    db_session.add_all([ach, act, notif, cls])
    await db_session.commit()

    # Query Student Dashboard
    token = get_token(client, "sardor@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/v1/dashboard/student", headers=headers)
    assert res.status_code == 200
    d = res.json()

    assert d["full_name"] == "Sardor O'quvchi"
    assert d["overview"]["enrolled_courses_count"] == 1
    assert d["overview"]["completed_lessons_count"] == 1
    assert d["overview"]["active_labs_count"] == 1
    assert d["overview"]["overall_progress_percentage"] == 50  # 1 of 2 completed
    assert d["overview"]["xp"] > 0

    # Continue learning points to incomplete lesson l2
    assert d["continue_learning"] is not None
    assert d["continue_learning"]["lesson_title"] == "SOC arxitekturasi"
    assert d["continue_learning"]["course_title"] == "SOC Analyst Fundamentals"

    # Courses
    assert len(d["courses"]) == 1
    assert d["courses"][0]["title"] == "SOC Analyst Fundamentals"
    assert d["courses"][0]["completed_lessons"] == 1
    assert d["courses"][0]["total_lessons"] == 2
    assert d["courses"][0]["progress_percentage"] == 50

    # Active labs
    assert len(d["active_labs"]) == 1
    assert d["active_labs"][0]["lab_title"] == "SOC: Log tahlili amaliyoti"
    assert d["active_labs"][0]["status"] == "running"
    assert d["active_labs"][0]["ip_address"] == "10.0.12.44"

    # Achievements & Notifications
    assert len(d["achievements"]) == 1
    assert d["achievements"][0]["badge_code"] == "first_lab"
    assert len(d["notifications"]) == 1
    assert d["notifications"][0]["title"] == "Yangi vazifa"
    assert len(d["upcoming_classes"]) == 1


@pytest.mark.asyncio
async def test_student_data_isolation(client: TestClient, db_session: AsyncSession):
    """Confirms Student A cannot see any data belonging to Student B."""
    student_a = await create_user(db_session, "student_a@pca.uz", UserRole.STUDENT, "Student A")
    student_b = await create_user(db_session, "student_b@pca.uz", UserRole.STUDENT, "Student B")

    # Add secret notification and lab for Student B
    notif_b = Notification(user_id=student_b.id, title="Secret B", message="Only for B")
    act_b = UserActivity(user_id=student_b.id, activity_type="secret", title="B Secret Activity")
    db_session.add_all([notif_b, act_b])
    await db_session.commit()

    # Query as Student A
    token_a = get_token(client, "student_a@pca.uz")
    res_a = client.get("/api/v1/dashboard/student", headers={"Authorization": f"Bearer {token_a}"})
    assert res_a.status_code == 200
    data_a = res_a.json()

    # Student A sees ZERO of Student B's data
    assert len(data_a["notifications"]) == 0
    assert len(data_a["recent_activity"]) == 0
    assert data_a["user_id"] == str(student_a.id)
    assert data_a["email"] == "student_a@pca.uz"


@pytest.mark.asyncio
async def test_admin_dashboard_rbac_access_control(client: TestClient, db_session: AsyncSession):
    """Ensures students receive 403 Forbidden on all admin dashboard endpoints."""
    await create_user(db_session, "unauthorized_student@pca.uz", UserRole.STUDENT, "Student Hacker")
    token = get_token(client, "unauthorized_student@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    # /admin/overview -> 403
    r1 = client.get("/api/v1/dashboard/admin/overview", headers=headers)
    assert r1.status_code == 403
    assert "ruxsat yetarli emas" in r1.json()["error"]["message"]

    # /admin/statistics -> 403
    r2 = client.get("/api/v1/dashboard/admin/statistics", headers=headers)
    assert r2.status_code == 403

    # /admin/recent-activity -> 403
    r3 = client.get("/api/v1/dashboard/admin/recent-activity", headers=headers)
    assert r3.status_code == 403


@pytest.mark.asyncio
async def test_admin_dashboard_metrics_and_health(client: TestClient, db_session: AsyncSession):
    """Verifies admin dashboard returns real platform metrics and health status."""
    admin = await create_user(db_session, "superadmin@pca.uz", UserRole.ADMIN, "Admin Rustam")
    s1 = await create_user(db_session, "stud1@pca.uz", UserRole.STUDENT, "Student One")
    s2 = await create_user(db_session, "stud2@pca.uz", UserRole.STUDENT, "Student Two")

    c = Course(
        slug="admin-course-metric",
        title="Cyber Defense Pro",
        description="Advanced defense techniques",
        is_published=True,
        created_by=admin.id,
    )
    db_session.add(c)
    await db_session.flush()

    m = Module(course_id=c.id, title="Module 1")
    db_session.add(m)
    await db_session.flush()

    les = Lesson(module_id=m.id, title="Lesson 1", slug="l-1")
    db_session.add(les)
    await db_session.commit()

    token = get_token(client, "superadmin@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Admin Overview
    res = client.get("/api/v1/dashboard/admin/overview", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["metrics"]["total_students"] >= 2
    assert data["metrics"]["active_students"] >= 2
    assert data["metrics"]["total_courses"] >= 1
    assert data["metrics"]["published_courses"] >= 1
    assert data["metrics"]["total_lessons"] >= 1
    assert data["platform_health"]["status"] in ("healthy", "degraded")
    assert data["platform_health"]["database_connected"] is True

    # 2. Admin Statistics
    stats_res = client.get("/api/v1/dashboard/admin/statistics", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert len(stats) >= 1
    assert stats[0]["course_title"] == "Cyber Defense Pro"

    # 3. Admin Recent Activity
    act_res = client.get("/api/v1/dashboard/admin/recent-activity", headers=headers)
    assert act_res.status_code == 200
    act_data = act_res.json()
    assert "recent_registrations" in act_data
    assert len(act_data["recent_registrations"]) >= 2


@pytest.mark.asyncio
async def test_streak_days_calculation(client: TestClient, db_session: AsyncSession):
    """Verifies that learning streak days are computed accurately."""
    student = await create_user(db_session, "streak_student@pca.uz", UserRole.STUDENT, "Streak Tester")
    token = get_token(client, "streak_student@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    # Case 1: No activity -> streak 0
    res = client.get("/api/v1/dashboard/student", headers=headers)
    assert res.json()["overview"]["streak_days"] == 0

    # Create dummy course & lesson
    course = Course(slug="c-streak", title="Streak Course", description="Test", created_by=student.id)
    db_session.add(course)
    await db_session.flush()
    mod = Module(course_id=course.id, title="M1")
    db_session.add(mod)
    await db_session.flush()
    les1 = Lesson(module_id=mod.id, title="L1", slug="l1")
    les2 = Lesson(module_id=mod.id, title="L2", slug="l2")
    db_session.add_all([les1, les2])
    await db_session.flush()

    # Case 2: Activity today -> streak 1
    now = datetime.now(timezone.utc)
    p1 = StudentProgress(user_id=student.id, course_id=course.id, lesson_id=les1.id, is_completed=True, last_accessed_at=now)
    db_session.add(p1)
    await db_session.commit()

    res = client.get("/api/v1/dashboard/student", headers=headers)
    assert res.json()["overview"]["streak_days"] == 1

    # Case 3: Activity today AND yesterday -> streak 2
    yesterday = now - timedelta(days=1)
    p2 = StudentProgress(user_id=student.id, course_id=course.id, lesson_id=les2.id, is_completed=True, last_accessed_at=yesterday)
    db_session.add(p2)
    await db_session.commit()

    res = client.get("/api/v1/dashboard/student", headers=headers)
    assert res.json()["overview"]["streak_days"] == 2


@pytest.mark.asyncio
async def test_course_completion_rate_aggregation(client: TestClient, db_session: AsyncSession):
    """Verifies course enrollment stats and completion rates in single-query aggregation."""
    admin = await create_user(db_session, "admin_stats@pca.uz", UserRole.ADMIN, "Admin Stats")
    s1 = await create_user(db_session, "st_stat1@pca.uz", UserRole.STUDENT, "Student Stat 1")
    s2 = await create_user(db_session, "st_stat2@pca.uz", UserRole.STUDENT, "Student Stat 2")

    c = Course(slug="course-comp-rate", title="Incident Response Master", description="Test", is_published=True, created_by=admin.id)
    db_session.add(c)
    await db_session.flush()

    # Enroll 2 students: s1 completed, s2 active
    e1 = Enrollment(user_id=s1.id, course_id=c.id, status=EnrollmentStatus.COMPLETED.value)
    e2 = Enrollment(user_id=s2.id, course_id=c.id, status=EnrollmentStatus.ACTIVE.value)
    db_session.add_all([e1, e2])
    await db_session.commit()

    token = get_token(client, "admin_stats@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/v1/dashboard/admin/statistics", headers=headers)
    assert res.status_code == 200
    stats = [item for item in res.json() if item["slug"] == "course-comp-rate"]
    assert len(stats) == 1
    assert stats[0]["enrollments_count"] == 2
    assert stats[0]["completions_count"] == 1
