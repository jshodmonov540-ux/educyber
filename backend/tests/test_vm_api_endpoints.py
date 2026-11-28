import uuid
import pytest
from httpx import AsyncClient, ASGITransport

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.lab import Lab, LabType, LabStatus
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


@pytest.mark.asyncio
async def test_vm_api_endpoints_flow(pg_session_factory):
    """End-to-end API test covering VM launch, status check, ticket issuance, and admin inspection."""
    async with pg_session_factory() as session:
        # 1. Create student and admin users
        student = User(
            email=f"api_student_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="API Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        admin = User(
            email=f"api_admin_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="API Admin",
            hashed_password=hash_password("AdminPass2026!"),
            role=UserRole.ADMIN,
        )
        session.add_all([student, admin])
        await session.commit()
        await session.refresh(student)
        await session.refresh(admin)

        # 2. Create lab
        lab = Lab(
            title="Active Directory Security VM",
            slug=f"ad-sec-{uuid.uuid4().hex[:6]}",
            description="Attacking Kerberos pre-authentication.",
            lab_type=LabType.VM.value,
            is_published=True,
            status=LabStatus.PUBLISHED.value,
            config={},
            created_by=admin.id,
        )
        session.add(lab)
        await session.commit()
        await session.refresh(lab)

    student_token = create_access_token(user_id=student.id, role=student.role.value, email=student.email)
    admin_token = create_access_token(user_id=admin.id, role=admin.role.value, email=admin.email)

    headers_student = {"Authorization": f"Bearer {student_token}"}
    headers_admin = {"Authorization": f"Bearer {admin_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # A. Student starts VM session
        res_start = await ac.post(
            f"/api/v1/labs/{lab.id}/vm-sessions",
            headers=headers_student,
            json={"profile_name": "small", "custom_timeout_minutes": 60},
        )
        assert res_start.status_code == 201, res_start.text
        data = res_start.json()
        vm_id = data["id"]
        assert data["status"] == "running"
        assert data["is_simulated"] is True
        assert data["execution_mode"] == "SIMULATION"

        # B. Student inspects VM detail
        res_detail = await ac.get(f"/api/v1/vms/{vm_id}", headers=headers_student)
        assert res_detail.status_code == 200
        assert res_detail.json()["id"] == vm_id

        # C. Student requests WebSocket terminal access ticket
        res_ticket = await ac.post(f"/api/v1/vms/{vm_id}/ticket", headers=headers_student)
        assert res_ticket.status_code == 200
        ticket_data = res_ticket.json()
        assert "ticket" in ticket_data
        assert "websocket_url" in ticket_data
        assert ticket_data["ticket"].startswith("vmt_")

        # D. Admin inspects VM list
        res_admin_vms = await ac.get("/api/v1/admin/vms", headers=headers_admin)
        assert res_admin_vms.status_code == 200
        vms_list = res_admin_vms.json()
        assert any(v["id"] == vm_id for v in vms_list)

        # E. Worker heartbeat endpoint with X-Worker-Token
        res_heartbeat = await ac.post(
            "/api/v1/admin/vms/workers/heartbeat",
            headers={"X-Worker-Token": settings.VM_WORKER_SECRET},
            json={
                "worker_id": "test-vm-worker-01",
                "hostname": "pve-node-01.cyberacademy.uz",
                "ip_address": "192.168.10.15",
                "provider_type": "simulation",
                "status": "active",
                "max_concurrent_vms": 25,
                "current_vms_count": 1,
                "total_cpu_cores": 32.0,
                "total_memory_mb": 65536.0,
                "available_memory_mb": 49152.0,
            },
        )
        assert res_heartbeat.status_code == 200
        assert res_heartbeat.json()["worker_id"] == "test-vm-worker-01"

        # F. Admin manual cleaner sweep
        res_sweep = await ac.post("/api/v1/admin/vms/cleaner/sweep", headers=headers_admin)
        assert res_sweep.status_code == 200
        assert "processed_count" in res_sweep.json()

        # G. Student terminates VM
        res_term = await ac.post(f"/api/v1/vms/{vm_id}/terminate", headers=headers_student)
        assert res_term.status_code == 200
        assert res_term.json()["status"] == "terminated"
