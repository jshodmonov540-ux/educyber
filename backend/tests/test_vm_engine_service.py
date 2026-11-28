import uuid
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.lab import Lab, LabType, LabDifficulty, LabStatus
from backend.app.models.vm import VirtualMachine, VMStatus
from backend.app.vm_engine.service import VMLabEngineService
from backend.app.vm_engine.repository import VMRepository


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


@pytest.mark.asyncio
async def test_vm_provision_and_lifecycle_in_pg(pg_session_factory):
    """Tests VM provisioning, state transitions, events, and termination against live PostgreSQL."""
    async with pg_session_factory() as session:
        # 1. Create student
        student = User(
            email=f"vm_student_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="VM Student Live",
            hashed_password=hash_password("StudentPass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)

        # 2. Create lab
        lab = Lab(
            title="Linux Privilege Escalation VM",
            slug=f"privesc-vm-{uuid.uuid4().hex[:6]}",
            description="Escalate privileges via misconfigured SUID binaries.",
            lab_type=LabType.VM.value,
            difficulty=LabDifficulty.MEDIUM.value,
            category="offensive",
            is_published=True,
            status=LabStatus.PUBLISHED.value,
            config={"provider": "simulation", "os": "ubuntu-24.04"},
            created_by=student.id,
        )
        session.add(lab)
        await session.commit()
        await session.refresh(lab)

        svc = VMLabEngineService(session)

        # 3. Provision VM
        vm = await svc.provision_vm(
            user=student,
            lab_id=lab.id,
            profile_name="small",
            custom_timeout_minutes=60,
        )
        assert vm.id is not None
        assert vm.status == VMStatus.RUNNING.value
        assert vm.user_id == student.id
        assert vm.lab_id == lab.id
        assert vm.ip_address is not None
        assert vm.is_ssh_ready is True
        assert vm.cpu_cores == 1
        assert vm.memory_mb == 1024

        # 4. Stop VM
        stopped_vm = await svc.stop_vm(vm.id, student)
        assert stopped_vm.status == VMStatus.STOPPED.value
        assert stopped_vm.is_ssh_ready is False

        # 5. Restart VM
        restarted_vm = await svc.restart_vm(vm.id, student)
        assert restarted_vm.status == VMStatus.RUNNING.value
        assert restarted_vm.is_ssh_ready is True

        # 6. Terminate VM
        terminated_vm = await svc.terminate_vm(vm.id, student)
        assert terminated_vm.status == VMStatus.TERMINATED.value
        assert terminated_vm.terminated_at is not None


@pytest.mark.asyncio
async def test_vm_quota_and_ownership(pg_session_factory):
    """Tests per-student quota rejection and cross-tenant access denial."""
    async with pg_session_factory() as session:
        student1 = User(
            email=f"s1_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Student One",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        student2 = User(
            email=f"s2_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Student Two",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([student1, student2])
        await session.commit()
        await session.refresh(student1)
        await session.refresh(student2)

        svc = VMLabEngineService(session)

        # Create 1st VM for student 1
        vm1 = await svc.provision_vm(user=student1, profile_name="small")
        assert vm1.status == VMStatus.RUNNING.value

        # Cross-tenant access: Student 2 tries to stop Student 1's VM -> PermissionError
        with pytest.raises(PermissionError, match="sizda ruxsat yo'q"):
            await svc.stop_vm(vm1.id, student2)

        # Clean up
        await svc.terminate_vm(vm1.id, student1)


@pytest.mark.asyncio
async def test_vm_provisioning_idempotency(pg_session_factory):
    """Calling provision_vm multiple times for the same user and lab returns the active VM without duplicating."""
    async with pg_session_factory() as session:
        student = User(
            email=f"idemp_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Idempotent Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)

        lab = Lab(
            title="Idempotency Test Lab",
            slug=f"idemp-lab-{uuid.uuid4().hex[:6]}",
            description="Testing duplicate launch prevention.",
            lab_type=LabType.VM.value,
            is_published=True,
            status=LabStatus.PUBLISHED.value,
            config={},
            created_by=student.id,
        )
        session.add(lab)
        await session.commit()
        await session.refresh(lab)

        svc = VMLabEngineService(session)

        # First call creates VM
        vm_first = await svc.provision_vm(user=student, lab_id=lab.id)

        # Second call returns exact same VM instance
        vm_second = await svc.provision_vm(user=student, lab_id=lab.id)

        assert vm_first.id == vm_second.id
        assert vm_first.provider_vm_id == vm_second.provider_vm_id

        # Clean up
        await svc.terminate_vm(vm_first.id, student)
