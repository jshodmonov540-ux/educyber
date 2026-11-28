import asyncio
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.lab import Lab, LabType, LabStatus
from backend.app.advanced_labs.service import AdvancedLabService
from backend.app.advanced_labs.schemas import AdvancedLabCreateRequest, StageCreateInput, TaskCreateInput, HintCreateInput


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


@pytest.mark.asyncio
async def test_phase9_concurrency_flag_and_hint_scoring(pg_session_factory):
    """
    Tests concurrent operations on live PostgreSQL:
    1. Two simultaneous correct submissions for the same task -> only 1 awards points, 1 returns already_solved.
    2. Two simultaneous hint unlocks for the same hint -> penalty applied only once.
    3. Concurrent final stage completion -> completion bonus awarded only once.
    """
    async with pg_session_factory() as session:
        admin = User(
            email=f"audit_adm_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Audit Admin",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.ADMIN,
        )
        student = User(
            email=f"audit_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Audit Student",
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
                slug=f"conc-audit-{uuid.uuid4().hex[:6]}",
                title="Concurrency Audit Lab",
                description="Testing row locks and unique constraints",
                scenario="Concurrent flag and hint test",
                category="web_security",
                max_score=500,
                completion_bonus=50,
                stages=[
                    StageCreateInput(
                        order_index=1,
                        title="Stage 1",
                        description="Single stage",
                        stage_completion_bonus=20,
                        tasks=[
                            TaskCreateInput(
                                order_index=1,
                                title="Task 1",
                                description="Solve Task 1",
                                points=100,
                                flag="PCA{conc_task_1}",
                                hints=[
                                    HintCreateInput(order_index=1, content="Hint 1", point_penalty=10)
                                ],
                            ),
                            TaskCreateInput(
                                order_index=2,
                                title="Task 2",
                                description="Solve Task 2",
                                points=100,
                                flag="PCA{conc_task_2}",
                            ),
                        ],
                    )
                ],
            ),
            creator=admin,
        )
        detail = await svc.get_lab_detail(str(lab.id), user=student)
        task1_id = detail.stages[0].tasks[0].id
        task2_id = detail.stages[0].tasks[1].id
        hint1_id = detail.stages[0].tasks[0].hints[0].id

        # Initialize progress row first
        await svc.start_or_resume_lab(lab.id, student)

    # 1. Two simultaneous hint unlocks
    async def _unlock():
        async with pg_session_factory() as s:
            return await AdvancedLabService(s).unlock_hint(lab.id, hint1_id, student)

    hint_results = await asyncio.gather(_unlock(), _unlock())
    penalties = [r.penalty_applied for r in hint_results]
    assert penalties.count(10) == 1
    assert penalties.count(0) == 1

    # 2. Two simultaneous correct submissions for Task 1
    async def _submit(tid: uuid.UUID, flag: str):
        async with pg_session_factory() as s:
            return await AdvancedLabService(s).submit_flag(lab.id, tid, flag, student)

    t1_results = await asyncio.gather(
        _submit(task1_id, "PCA{conc_task_1}"),
        _submit(task1_id, "PCA{conc_task_1}"),
    )
    deltas = [r.points_delta for r in t1_results]
    assert deltas.count(100) == 1
    assert deltas.count(0) == 1
    assert [r.already_solved for r in t1_results].count(True) == 1

    # 3. Two simultaneous submissions for final Task 2 -> lab completion bonus awarded ONLY ONCE
    t2_results = await asyncio.gather(
        _submit(task2_id, "PCA{conc_task_2}"),
        _submit(task2_id, "PCA{conc_task_2}"),
    )
    bonuses = [r.bonus_awarded for r in t2_results]
    # Stage bonus (20) + Lab completion bonus (50) = 70 awarded once, 0 on duplicate
    assert bonuses.count(70) == 1
    assert bonuses.count(0) == 1

    async with pg_session_factory() as session:
        final_res = await AdvancedLabService(session).get_lab_result(lab.id, student)
        # 0 (clamped after -10 hint) + 100 (task1) + 100 (task2) + 20 (stage) + 50 (completion) = 270
        assert final_res.score == 270
        assert final_res.status == "completed"


@pytest.mark.asyncio
async def test_phase9_rate_limit_rbac_and_linked_environments(pg_session_factory):
    """
    Tests:
    - Rate limiter triggers 429 after 10 attempts/minute
    - Student receives 403 on all admin endpoints (list, status patch, preview)
    - linked_lab_id integration with Docker Lab Engine and VM Engine
    """
    async with pg_session_factory() as session:
        admin = User(
            email=f"audit2_adm_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Audit2 Admin",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.ADMIN,
        )
        student = User(
            email=f"audit2_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Audit2 Student",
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

        vm_base_lab = Lab(
            title="Linked VM Base",
            slug=f"linked-vm-{uuid.uuid4().hex[:6]}",
            description="Base VM lab",
            lab_type=LabType.VM.value,
            is_published=True,
            status=LabStatus.PUBLISHED.value,
            config={},
            created_by=admin.id,
        )
        session.add(vm_base_lab)
        await session.commit()
        await session.refresh(vm_base_lab)

        svc = AdvancedLabService(session)
        adv_vm_lab = await svc.create_lab(
            AdvancedLabCreateRequest(
                slug=f"adv-vm-{uuid.uuid4().hex[:6]}",
                title="Advanced Linux PrivEsc",
                description="Linked to VM Engine",
                scenario="Escalate privileges on target VM.",
                category="linux_security",
                environment_type="vm",
                linked_lab_id=vm_base_lab.id,
                max_flag_attempts_per_task=20,
                stages=[
                    StageCreateInput(
                        order_index=1,
                        title="Stage 1",
                        description="Initial foothold",
                        tasks=[
                            TaskCreateInput(
                                order_index=1,
                                title="User Flag",
                                description="Get user.txt",
                                points=100,
                                flag="PCA{user_flag}",
                            )
                        ],
                    )
                ],
            ),
            creator=admin,
        )
        detail = await svc.get_lab_detail(str(adv_vm_lab.id), user=student)
        task_id = detail.stages[0].tasks[0].id

    student_token = create_access_token(user_id=student.id, role=student.role.value, email=student.email)
    headers_student = {"Authorization": f"Bearer {student_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Student blocked from ALL admin endpoints
        assert (await ac.get("/api/v1/admin/advanced-labs", headers=headers_student)).status_code == 403
        assert (await ac.get(f"/api/v1/admin/advanced-labs/{adv_vm_lab.id}/preview", headers=headers_student)).status_code == 403
        assert (
            await ac.patch(
                f"/api/v1/admin/advanced-labs/{adv_vm_lab.id}/status",
                headers=headers_student,
                json={"is_active": False},
            )
        ).status_code == 403

        # 2. Launch linked VM environment (honestly reports SIMULATION in dev)
        start_res = await ac.post(f"/api/v1/advanced-labs/{adv_vm_lab.id}/start", headers=headers_student)
        assert start_res.status_code == 200
        start_data = start_res.json()
        assert start_data["vm_id"] is not None
        assert start_data["execution_status"] == "SIMULATION"
        assert start_data["is_simulated"] is True

        # 3. Rate limiter triggers 429 on 11th submission within 1 minute
        for i in range(10):
            r = await ac.post(
                f"/api/v1/advanced-labs/{adv_vm_lab.id}/tasks/{task_id}/submit",
                headers=headers_student,
                json={"flag": f"PCA{{wrong_{i}}}"},
            )
            assert r.status_code == 200

        r_limited = await ac.post(
            f"/api/v1/advanced-labs/{adv_vm_lab.id}/tasks/{task_id}/submit",
            headers=headers_student,
            json={"flag": "PCA{wrong_11}"},
        )
        assert r_limited.status_code == 429

        # Cleanup created VM
        await ac.post(f"/api/v1/vms/{start_data['vm_id']}/terminate", headers=headers_student)
