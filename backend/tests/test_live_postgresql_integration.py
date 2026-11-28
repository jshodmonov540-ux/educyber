import pytest
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool
from sqlalchemy import text, select

from backend.app.core.config import settings
from backend.app.core.security import hash_password, verify_password
from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, CourseDifficulty, Module, Lesson, LessonType
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.roadmap import Roadmap, RoadmapStage, RoadmapTopic
from backend.app.models.lab import (
    Lab,
    LabStatus,
    LabType,
    LabDifficulty,
    LabSession,
    LabSessionStatus,
    LabSessionEvent,
    LabWorker,
)
from backend.app.lab_engine.cleaner import DockerCleaner


@pytest.fixture
def pg_session_factory():
    """Provides a sessionmaker connected directly to live PostgreSQL."""
    db_url = settings.async_database_url
    assert "postgresql" in db_url, f"Live PostgreSQL test must use postgresql URL, got: {db_url}"
    engine = create_async_engine(db_url, poolclass=NullPool, echo=False)
    assert engine.dialect.name == "postgresql", f"Dialect must be postgresql, got: {engine.dialect.name}"
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    return session_factory


@pytest.mark.asyncio
async def test_live_pg_connectivity_and_dialect(pg_session_factory):
    """Verifies that the application connects to real PostgreSQL, not SQLite."""
    async with pg_session_factory() as session:
        result = await session.execute(text("SELECT version(), current_database(), current_schema()"))
        row = result.fetchone()
        version, db_name, schema_name = row
        assert "PostgreSQL" in version, f"Must be PostgreSQL, got: {version}"
        assert db_name == settings.POSTGRES_DB
        assert schema_name == "public"


@pytest.mark.asyncio
async def test_live_pg_auth_and_user_crud(pg_session_factory):
    """Tests User model persistence, password hashing, and role checks in PostgreSQL."""
    unique_email = f"pg_user_{uuid.uuid4().hex[:8]}@cyberacademy.uz"
    async with pg_session_factory() as session:
        user = User(
            email=unique_email,
            full_name="PostgreSQL Live Test User",
            hashed_password=hash_password("SuperSecure2026!#"),
            role=UserRole.STUDENT,
            is_active=True,
            is_verified=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        assert user.id is not None
        user_id = user.id

    # New session: query and verify
    async with pg_session_factory() as session:
        q = await session.execute(select(User).where(User.id == user_id))
        fetched = q.scalar_one_or_none()
        assert fetched is not None
        assert fetched.email == unique_email
        assert fetched.role == UserRole.STUDENT
        assert verify_password("SuperSecure2026!#", fetched.hashed_password) is True


@pytest.mark.asyncio
async def test_live_pg_course_and_enrollment_lifecycle(pg_session_factory):
    """Tests Course, Module, Lesson, and Enrollment relationships in PostgreSQL."""
    unique_slug = f"pg-course-{uuid.uuid4().hex[:8]}"
    async with pg_session_factory() as session:
        # Create author
        author = User(
            email=f"instructor_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Instructor PG",
            hashed_password=hash_password("InstPass2026!"),
            role=UserRole.INSTRUCTOR,
        )
        student = User(
            email=f"student_enr_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Enrolled Student PG",
            hashed_password=hash_password("StudPass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([author, student])
        await session.commit()
        await session.refresh(author)
        await session.refresh(student)

        # Create Course
        course = Course(
            title="Live PostgreSQL Network Defense",
            slug=unique_slug,
            description="Testing course hierarchy in live PostgreSQL",
            difficulty=CourseDifficulty.INTERMEDIATE.value,
            is_published=True,
            created_by=author.id,
            learning_objectives=["Master live database migrations", "Defend networks"],
        )
        session.add(course)
        await session.commit()
        await session.refresh(course)

        # Add Module & Lesson
        module = Module(course_id=course.id, title="Module 1: Fundamentals", order_index=1)
        session.add(module)
        await session.commit()
        await session.refresh(module)

        lesson = Lesson(
            module_id=module.id,
            title="Lesson 1: Introduction",
            slug=f"lesson-1-{uuid.uuid4().hex[:6]}",
            lesson_type=LessonType.TEXT.value,
            order_index=1,
            is_published=True,
        )
        session.add(lesson)

        # Enroll student
        enrollment = Enrollment(user_id=student.id, course_id=course.id, status=EnrollmentStatus.ACTIVE)
        session.add(enrollment)
        await session.commit()

        # Query back
        q_enr = await session.execute(
            select(Enrollment).where(Enrollment.user_id == student.id, Enrollment.course_id == course.id)
        )
        assert q_enr.scalar_one_or_none() is not None


@pytest.mark.asyncio
async def test_live_pg_roadmap_lifecycle(pg_session_factory):
    """Tests Roadmap, RoadmapStage, and RoadmapTopic models in PostgreSQL."""
    slug = f"pg-roadmap-{uuid.uuid4().hex[:8]}"
    async with pg_session_factory() as session:
        admin = User(
            email=f"admin_rm_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Roadmap Admin PG",
            hashed_password=hash_password("AdminPass2026!"),
            role=UserRole.ADMIN,
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)

        rm = Roadmap(
            title="SOC Analyst Career Path PG",
            slug=slug,
            description="Complete roadmap in PostgreSQL",
            difficulty="beginner",
            is_published=True,
            created_by=admin.id,
            skills_to_acquire=["SIEM", "Log Analysis", "Incident Response"],
        )
        session.add(rm)
        await session.commit()
        await session.refresh(rm)

        stage = RoadmapStage(roadmap_id=rm.id, title="Stage 1: Core Networking", order_index=1)
        session.add(stage)
        await session.commit()
        await session.refresh(stage)

        topic = RoadmapTopic(
            stage_id=stage.id,
            title="TCP/IP Packet Inspection",
            slug=f"tcp-ip-{uuid.uuid4().hex[:6]}",
            description="Deep packet inspection with Wireshark and tcpdump",
            order_index=1,
            learning_objectives=["Understand TCP handshake", "Wireshark PCAP analysis"],
        )
        session.add(topic)
        await session.commit()

        q_topic = await session.execute(select(RoadmapTopic).where(RoadmapTopic.stage_id == stage.id))
        assert q_topic.scalar_one_or_none() is not None


@pytest.mark.asyncio
async def test_live_pg_docker_lab_session_persistence_and_states(pg_session_factory):
    """
    Tests Phase 7 Docker Lab Engine tables in live PostgreSQL:
    - Lab with JSON configuration
    - LabSession with all Phase 7 fields
    - State transitions and timestamps
    - LabSessionEvent audit logs
    - LabWorker heartbeat updates
    """
    lab_slug = f"pg-docker-lab-{uuid.uuid4().hex[:8]}"
    async with pg_session_factory() as session:
        admin = User(
            email=f"lab_admin_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Lab Admin PG",
            hashed_password=hash_password("LabAdminPass2026!"),
            role=UserRole.ADMIN,
        )
        student = User(
            email=f"lab_student_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Lab Student PG",
            hashed_password=hash_password("LabStudentPass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([admin, student])
        await session.commit()
        await session.refresh(admin)
        await session.refresh(student)

        # 1. Create Lab in PostgreSQL
        lab_config = {
            "title": "PostgreSQL SQLi Challenge",
            "docker_config": {
                "image": "alpine:latest",
                "cpu_limit": 1.0,
                "memory_limit_mb": 512,
                "pids_limit": 100,
            },
            "tasks": [{"id": "t1", "title": "Inject payload", "points": 100}],
        }
        lab = Lab(
            title="PostgreSQL SQLi Challenge",
            slug=lab_slug,
            description="Testing lab in real PostgreSQL",
            lab_type=LabType.DOCKER.value,
            difficulty=LabDifficulty.MEDIUM.value,
            category="web_security",
            estimated_time_minutes=45,
            is_published=True,
            status=LabStatus.PUBLISHED.value,
            created_by=admin.id,
            config=lab_config,
        )
        session.add(lab)
        await session.commit()
        await session.refresh(lab)

        # 2. Register LabWorker in PostgreSQL
        worker_id = f"worker-pg-{uuid.uuid4().hex[:6]}"
        worker = LabWorker(
            worker_id=worker_id,
            hostname="pg-node-01.cyberacademy.uz",
            ip_address="10.0.5.1",
            status="active",
            docker_version="29.0.1",
            daemon_connected=True,
            max_concurrent_sessions=20,
            current_sessions_count=1,
            total_cpu_cores=8.0,
            total_memory_mb=16384.0,
            available_memory_mb=12288.0,
            last_heartbeat_at=datetime.now(timezone.utc),
            metadata_json={"region": "uz-tashkent-1", "storage_type": "nvme"},
        )
        session.add(worker)
        await session.commit()
        await session.refresh(worker)

        # 3. Create LabSession in PENDING state
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=45)
        lab_session = LabSession(
            user_id=student.id,
            lab_id=lab.id,
            lab_version=1,
            status=LabSessionStatus.PENDING.value,
            worker_id=worker.worker_id,
            expires_at=expires_at,
            configuration_snapshot=lab_config,
        )
        session.add(lab_session)
        await session.commit()
        await session.refresh(lab_session)
        sess_id = lab_session.id

        # 4. State updates: PENDING -> PROVISIONING -> STARTING -> RUNNING
        lab_session.status = LabSessionStatus.PROVISIONING.value
        lab_session.docker_network_id = f"pca-net-{str(sess_id)[:8]}"
        await session.commit()

        lab_session.status = LabSessionStatus.STARTING.value
        lab_session.docker_container_id = f"c_{uuid.uuid4().hex[:16]}"
        lab_session.ip_address = "127.0.0.1"
        lab_session.port = 24500
        await session.commit()

        lab_session.status = LabSessionStatus.RUNNING.value
        lab_session.started_at = datetime.now(timezone.utc)
        lab_session.cpu_usage_percent = 1.8
        lab_session.memory_usage_mb = 64.5
        lab_session.access_token = "hmac_verified_token_pg_test"
        lab_session.access_url = "http://127.0.0.1:24500?token=hmac_verified_token_pg_test"

        # Log session event in PostgreSQL
        event = LabSessionEvent(
            session_id=sess_id,
            from_status=LabSessionStatus.STARTING.value,
            to_status=LabSessionStatus.RUNNING.value,
            event_type="SESSION_RUNNING",
            message="Live PostgreSQL test session running",
            metadata_json={"port": 24500, "host": "127.0.0.1"},
        )
        session.add(event)
        await session.commit()

        # 5. Query and verify all Phase 7 fields persisted in PostgreSQL
        q_sess = await session.execute(select(LabSession).where(LabSession.id == sess_id))
        fetched_sess = q_sess.scalar_one_or_none()
        assert fetched_sess is not None
        assert fetched_sess.status == LabSessionStatus.RUNNING.value
        assert fetched_sess.worker_id == worker_id
        assert fetched_sess.port == 24500
        assert fetched_sess.cpu_usage_percent == 1.8
        assert fetched_sess.configuration_snapshot == lab_config
        assert fetched_sess.access_token == "hmac_verified_token_pg_test"

        # 6. Verify event log
        q_ev = await session.execute(select(LabSessionEvent).where(LabSessionEvent.session_id == sess_id))
        fetched_events = q_ev.scalars().all()
        assert len(fetched_events) >= 1
        assert fetched_events[0].to_status == "running"

        # 7. Terminate session
        lab_session.status = LabSessionStatus.TERMINATED.value
        lab_session.stopped_at = datetime.now(timezone.utc)
        await session.commit()

        q_term = await session.execute(select(LabSession).where(LabSession.id == sess_id))
        assert q_term.scalar_one().status == "terminated"


@pytest.mark.asyncio
async def test_live_pg_expired_session_cleaner_sweep(pg_session_factory):
    """Tests DockerCleaner.sweep_expired_sessions query execution against live PostgreSQL."""
    async with pg_session_factory() as session:
        # Create expired session
        student = User(
            email=f"cleaner_test_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Cleaner Student PG",
            hashed_password=hash_password("Pass123!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)

        # Get any existing lab
        q_lab = await session.execute(select(Lab).limit(1))
        lab = q_lab.scalar_one_or_none()
        assert lab is not None, "Need at least one lab in DB"

        past_time = datetime.now(timezone.utc) - timedelta(minutes=15)
        exp_session = LabSession(
            user_id=student.id,
            lab_id=lab.id,
            lab_version=1,
            status=LabSessionStatus.RUNNING.value,
            expires_at=past_time,
        )
        session.add(exp_session)
        await session.commit()
        await session.refresh(exp_session)
        exp_id = exp_session.id

        # Run sweep
        swept_count = await DockerCleaner.sweep_expired_sessions(session)
        assert swept_count >= 1

        # Confirm session is now TERMINATED in PostgreSQL
        q_sw = await session.execute(select(LabSession).where(LabSession.id == exp_id))
        swept_sess = q_sw.scalar_one()
        assert swept_sess.status == LabSessionStatus.TERMINATED.value
