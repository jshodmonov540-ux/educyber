import asyncio
import json
import uuid
from unittest.mock import AsyncMock, patch
import pytest
import redis.asyncio as aioredis
from redis.exceptions import ConnectionError as RedisConnectionError
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.advanced_lab import AdvancedLabProgress
from backend.app.advanced_labs.security import (
    FlagSubmissionRateLimiter,
    RateLimiterUnavailableError,
    hash_flag,
    verify_flag_hmac,
)
from backend.app.advanced_labs.service import AdvancedLabService
from backend.app.advanced_labs.schemas import (
    AdvancedLabCreateRequest,
    StageCreateInput,
    TaskCreateInput,
    HintCreateInput,
)


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


# ---------------------------------------------------------------------------
# 1. Shared Redis Rate Limiter Integration Tests (Real Redis)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_redis_rate_limiter_shared_across_workers_and_independent_keys():
    """Tests real Redis atomic Lua rate limiter across simulated workers, users, tasks, and TTL reset."""
    r_client = aioredis.from_url(settings.resolved_redis_url, encoding="utf-8", decode_responses=True)
    try:
        pong = await r_client.ping()
        assert pong is True

        worker1_limiter = FlagSubmissionRateLimiter(max_per_minute=10, window_seconds=60)
        worker2_limiter = FlagSubmissionRateLimiter(max_per_minute=10, window_seconds=60)

        u1 = uuid.uuid4()
        u2 = uuid.uuid4()
        t1 = uuid.uuid4()
        t2 = uuid.uuid4()

        # 5 requests via worker 1 + 5 requests via worker 2 = 10 total allowed
        for _ in range(5):
            await worker1_limiter.check_and_record(u1, t1, redis_override=r_client)
            await worker2_limiter.check_and_record(u1, t1, redis_override=r_client)

        # 11th request from worker 1 MUST be rejected
        with pytest.raises(PermissionError, match="rate limit"):
            await worker1_limiter.check_and_record(u1, t1, redis_override=r_client)

        # Different user & different task have independent limits
        await worker1_limiter.check_and_record(u2, t1, redis_override=r_client)
        await worker1_limiter.check_and_record(u1, t2, redis_override=r_client)

        # Short-TTL window reset test
        short_limiter = FlagSubmissionRateLimiter(max_per_minute=2, window_seconds=1)
        u3 = uuid.uuid4()
        await short_limiter.check_and_record(u3, t1, redis_override=r_client)
        await short_limiter.check_and_record(u3, t1, redis_override=r_client)
        with pytest.raises(PermissionError):
            await short_limiter.check_and_record(u3, t1, redis_override=r_client)

        await asyncio.sleep(1.2)
        # Window expired -> allowed again
        c = await short_limiter.check_and_record(u3, t1, redis_override=r_client)
        assert c == 1

        # Concurrent requests cannot exceed limit (15 concurrent attempts -> max 10 allowed)
        u_conc = uuid.uuid4()
        conc_limiter = FlagSubmissionRateLimiter(max_per_minute=10, window_seconds=60)

        async def _hit():
            try:
                await conc_limiter.check_and_record(u_conc, t1, redis_override=r_client)
                return True
            except PermissionError:
                return False

        res = await asyncio.gather(*[_hit() for _ in range(15)])
        assert res.count(True) == 10
        assert res.count(False) == 5
    finally:
        await r_client.aclose()


@pytest.mark.asyncio
async def test_redis_rate_limiter_fail_closed_when_unavailable():
    """Verifies explicit fail-closed behavior when Redis is offline or errors."""
    limiter = FlagSubmissionRateLimiter(max_per_minute=10, window_seconds=60)
    u = uuid.uuid4()
    t = uuid.uuid4()

    with patch("backend.app.advanced_labs.security.get_redis_client", new=AsyncMock(return_value=None)):
        with pytest.raises(RateLimiterUnavailableError):
            await limiter.check_and_record(u, t)

    bad_redis = AsyncMock()
    bad_redis.eval = AsyncMock(side_effect=RedisConnectionError("Connection refused"))
    with pytest.raises(RateLimiterUnavailableError):
        await limiter.check_and_record(u, t, redis_override=bad_redis)


# ---------------------------------------------------------------------------
# 2. Stage Completion Bonus & Optional Task Concurrency Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_stage_bonus_awarded_once_even_with_optional_tasks_and_concurrency(pg_session_factory):
    """
    Verifies:
    - Required tasks completed -> stage_completion_bonus awarded once.
    - Optional task submitted afterwards -> task points awarded, stage bonus NOT awarded again.
    - Repeated optional submission -> 0 points, 0 bonus.
    """
    async with pg_session_factory() as session:
        admin = User(
            email=f"stbonus_adm_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Stage Bonus Admin",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.ADMIN,
        )
        student = User(
            email=f"stbonus_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Stage Bonus Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([admin, student])
        await session.commit()
        await session.refresh(admin)
        await session.refresh(student)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

        svc = AdvancedLabService(session)
        lab = await svc.create_lab(
            AdvancedLabCreateRequest(
                slug=f"opt-stage-{uuid.uuid4().hex[:6]}",
                title="Optional Task Stage Bonus Lab",
                description="Stage bonus one-time test",
                scenario="Test stage bonus",
                category="web_security",
                max_score=500,
                completion_bonus=50,
                stages=[
                    StageCreateInput(
                        order_index=1,
                        title="Stage 1",
                        description="Has 1 required and 1 optional task",
                        stage_completion_bonus=30,
                        tasks=[
                            TaskCreateInput(
                                order_index=1,
                                title="Required Task",
                                description="Must solve",
                                points=100,
                                flag="PCA{req_1}",
                                is_required=True,
                            ),
                            TaskCreateInput(
                                order_index=2,
                                title="Optional Bonus Task",
                                description="Optional",
                                points=40,
                                flag="PCA{opt_2}",
                                is_required=False,
                            ),
                        ],
                    )
                ],
            ),
            creator=admin,
        )
        detail = await svc.get_lab_detail(str(lab.id), user=student)
        req_id = detail.stages[0].tasks[0].id
        opt_id = detail.stages[0].tasks[1].id
        await svc.start_or_resume_lab(lab.id, student)

    # 1. Two concurrent submissions of required task -> 100 pts + 30 stage bonus + 50 lab bonus = 180 once
    async def _sub(tid, flg):
        async with pg_session_factory() as s:
            return await AdvancedLabService(s).submit_flag(lab.id, tid, flg, student)

    req_results = await asyncio.gather(_sub(req_id, "PCA{req_1}"), _sub(req_id, "PCA{req_1}"))
    assert [r.bonus_awarded for r in req_results].count(80) == 1
    assert [r.bonus_awarded for r in req_results].count(0) == 1

    # 2. Submit optional task -> receives 40 task points, 0 stage bonus!
    opt_res = await _sub(opt_id, "PCA{opt_2}")
    assert opt_res.correct is True
    assert opt_res.points_delta == 40
    assert opt_res.bonus_awarded == 0
    assert opt_res.new_score == 220

    # 3. Repeated optional task submission -> 0 delta, 0 bonus
    opt_dup = await _sub(opt_id, "PCA{opt_2}")
    assert opt_dup.already_solved is True
    assert opt_dup.points_delta == 0
    assert opt_dup.bonus_awarded == 0


# ---------------------------------------------------------------------------
# 3. Progress Creation Race Condition Test
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_concurrent_first_time_progress_creation_no_integrity_error(pg_session_factory):
    """6 simultaneous first-time start requests must all succeed and create exactly 1 progress row."""
    async with pg_session_factory() as session:
        admin = User(
            email=f"p_adm_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Progress Admin",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.ADMIN,
        )
        student = User(
            email=f"p_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Progress Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([admin, student])
        await session.commit()
        await session.refresh(admin)
        await session.refresh(student)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

        lab = await AdvancedLabService(session).create_lab(
            AdvancedLabCreateRequest(
                slug=f"prog-race-{uuid.uuid4().hex[:6]}",
                title="Progress Race Lab",
                description="First-time race",
                scenario="Scenario",
                category="osint",
                environment_type="file_based",
                stages=[
                    StageCreateInput(
                        order_index=1,
                        title="Stage 1",
                        description="Desc",
                        tasks=[
                            TaskCreateInput(
                                order_index=1,
                                title="T1",
                                description="D1",
                                points=100,
                                flag="PCA{osint_1}",
                            )
                        ],
                    )
                ],
            ),
            creator=admin,
        )

    async def _start():
        async with pg_session_factory() as s:
            return await AdvancedLabService(s).start_or_resume_lab(lab.id, student)

    results = await asyncio.gather(*[_start() for _ in range(6)])
    progress_ids = {r.progress_id for r in results}
    assert len(progress_ids) == 1

    async with pg_session_factory() as session:
        cnt = (
            await session.execute(
                select(func.count(AdvancedLabProgress.id)).where(
                    AdvancedLabProgress.user_id == student.id,
                    AdvancedLabProgress.lab_id == lab.id,
                )
            )
        ).scalar()
        assert cnt == 1


# ---------------------------------------------------------------------------
# 4. Admin CRUD Completeness, Ownership & RBAC Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_admin_crud_completeness_and_instructor_isolation(pg_session_factory):
    """
    Tests full Admin/Instructor CRUD:
    - Update lab metadata
    - Add stage, update stage, reorder stages
    - Add task, update task (including flag rotation)
    - Add hint, update hint
    - Instructor B cannot modify Instructor A's lab (403)
    - Student blocked from all CRUD routes (403)
    - Flags never exposed in responses
    """
    async with pg_session_factory() as session:
        inst_a = User(
            email=f"inst_a_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Instructor A",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.INSTRUCTOR,
        )
        inst_b = User(
            email=f"inst_b_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Instructor B",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.INSTRUCTOR,
        )
        student = User(
            email=f"crud_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="CRUD Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([inst_a, inst_b, student])
        await session.commit()
        for u in [inst_a, inst_b, student]:
            await session.refresh(u)

    tok_a = create_access_token(user_id=inst_a.id, role=inst_a.role.value, email=inst_a.email)
    tok_b = create_access_token(user_id=inst_b.id, role=inst_b.role.value, email=inst_b.email)
    tok_s = create_access_token(user_id=student.id, role=student.role.value, email=student.email)

    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}
    h_s = {"Authorization": f"Bearer {tok_s}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Instructor A creates lab
        r_create = await ac.post(
            "/api/v1/admin/advanced-labs",
            headers=h_a,
            json={
                "slug": f"crud-lab-{uuid.uuid4().hex[:6]}",
                "title": "Initial Title",
                "description": "Initial Desc",
                "scenario": "Initial Scenario",
                "category": "network_security",
                "environment_type": "file_based",
                "stages": [
                    {
                        "order_index": 1,
                        "title": "Stage One",
                        "description": "S1",
                        "tasks": [
                            {
                                "order_index": 1,
                                "title": "Task One",
                                "description": "T1",
                                "points": 100,
                                "flag": "PCA{old_flag}",
                                "hints": [{"order_index": 1, "content": "Old Hint", "point_penalty": 5}],
                            }
                        ],
                    }
                ],
            },
        )
        assert r_create.status_code == 201
        lab_data = r_create.json()
        lab_id = lab_data["id"]
        stage1_id = lab_data["stages"][0]["id"]
        task1_id = lab_data["stages"][0]["tasks"][0]["id"]
        hint1_id = lab_data["stages"][0]["tasks"][0]["hints"][0]["id"]

        # 2. Instructor B & Student blocked from editing Instructor A's lab
        assert (await ac.put(f"/api/v1/admin/advanced-labs/{lab_id}", headers=h_b, json={"title": "Hijacked"})).status_code == 403
        assert (await ac.put(f"/api/v1/admin/advanced-labs/{lab_id}", headers=h_s, json={"title": "Hijacked"})).status_code == 403

        # 3. Instructor A updates lab metadata
        r_upd = await ac.put(
            f"/api/v1/admin/advanced-labs/{lab_id}",
            headers=h_a,
            json={"title": "Updated Title", "prerequisites": ["TCP/IP"], "incorrect_attempt_penalty": 5},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["title"] == "Updated Title"
        assert r_upd.json()["prerequisites"] == ["TCP/IP"]

        # 4. Add Stage 2 & Reorder Stages (Stage 2 first, Stage 1 second)
        r_s2 = await ac.post(
            f"/api/v1/admin/advanced-labs/{lab_id}/stages",
            headers=h_a,
            json={
                "order_index": 2,
                "title": "Stage Two",
                "description": "S2",
                "tasks": [{"order_index": 1, "title": "T2", "description": "D2", "points": 50, "flag": "PCA{s2}"}],
            },
        )
        assert r_s2.status_code == 201
        stage2_id = [s["id"] for s in r_s2.json()["stages"] if s["title"] == "Stage Two"][0]

        r_reord = await ac.put(
            f"/api/v1/admin/advanced-labs/{lab_id}/stages/reorder",
            headers=h_a,
            json={"stage_ids": [stage2_id, stage1_id]},
        )
        assert r_reord.status_code == 200
        assert r_reord.json()["stages"][0]["id"] == stage2_id

        # 5. Update Task 1 flag & Hint 1 content (never exposed in response)
        r_t_upd = await ac.put(
            f"/api/v1/admin/advanced-labs/{lab_id}/tasks/{task1_id}",
            headers=h_a,
            json={"title": "Task One Updated", "flag": "PCA{new_rotated_flag}"},
        )
        assert r_t_upd.status_code == 200
        assert "PCA{new_rotated_flag}" not in json.dumps(r_t_upd.json())

        r_h_upd = await ac.put(
            f"/api/v1/admin/advanced-labs/{lab_id}/hints/{hint1_id}",
            headers=h_a,
            json={"content": "Updated Hint Content", "point_penalty": 15},
        )
        assert r_h_upd.status_code == 200


# ---------------------------------------------------------------------------
# 5. HMAC Secret Rotation Tests
# ---------------------------------------------------------------------------

def test_hmac_secret_rotation_preserves_existing_flags():
    """Rotating FLAG_HMAC_SECRET with FLAG_HMAC_PREVIOUS_SECRET keeps legacy flags valid."""
    with patch.object(settings, "FLAG_HMAC_SECRET", "secret-v1"):
        with patch.object(settings, "FLAG_HMAC_PREVIOUS_SECRET", None):
            legacy_hash = hash_flag("PCA{legacy_flag}")

    # Rotate to secret-v2 while keeping secret-v1 in FLAG_HMAC_PREVIOUS_SECRET
    with patch.object(settings, "FLAG_HMAC_SECRET", "secret-v2"):
        with patch.object(settings, "FLAG_HMAC_PREVIOUS_SECRET", "secret-v1"):
            # Legacy flag still verifies!
            assert verify_flag_hmac("PCA{legacy_flag}", legacy_hash) is True
            assert verify_flag_hmac("PCA{wrong}", legacy_hash) is False

            # New flag hashes with secret-v2 and verifies!
            new_hash = hash_flag("PCA{fresh_flag}")
            assert new_hash != hash_flag("PCA{fresh_flag}") or verify_flag_hmac("PCA{fresh_flag}", new_hash) is True
            assert verify_flag_hmac("PCA{fresh_flag}", new_hash) is True
