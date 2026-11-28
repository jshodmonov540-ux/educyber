import uuid
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.vm import VirtualMachine, VMStatus
from backend.app.vm_engine.service import VMLabEngineService
from backend.app.vm_engine.ssh_gateway.ticket_manager import VMTicketManager
from backend.app.vm_engine.ssh_gateway.terminal_session import VMTerminalSession


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


@pytest.mark.asyncio
async def test_ticket_issuance_and_replay_protection(pg_session_factory):
    """
    Verifies that SSH access tickets are single-use, short-lived,
    and replay attempts are strictly rejected.
    """
    async with pg_session_factory() as session:
        student = User(
            email=f"ticket_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Ticket Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        attacker = User(
            email=f"attacker_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Attacker Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([student, attacker])
        await session.commit()
        await session.refresh(student)
        await session.refresh(attacker)

        svc = VMLabEngineService(session)
        vm = await svc.provision_vm(user=student)

        # 1. Valid ticket creation
        raw_ticket, ticket_rec = await VMTicketManager.create_ticket(
            session=session,
            vm=vm,
            user_id=student.id,
            duration_seconds=60,
        )
        assert raw_ticket.startswith("vmt_")
        assert ticket_rec.is_used is False

        # 2. First validation: succeeds and consumes the ticket
        verified_vm = await VMTicketManager.validate_and_consume_ticket(session, raw_ticket)
        assert verified_vm.id == vm.id

        # 3. Replay attack: second validation MUST FAIL
        with pytest.raises(PermissionError, match="ishlatilgan yoki muddati o'tgan"):
            await VMTicketManager.validate_and_consume_ticket(session, raw_ticket)

        # 4. Attacker attempts to create ticket for student's VM -> PermissionError
        with pytest.raises(PermissionError, match="sizga tegishli emas"):
            await VMTicketManager.create_ticket(session, vm, attacker.id)

        # Clean up
        await svc.terminate_vm(vm.id, student)


@pytest.mark.asyncio
async def test_ticket_fails_on_stopped_vm(pg_session_factory):
    """Ticket creation must fail if VM is not in RUNNING state."""
    async with pg_session_factory() as session:
        student = User(
            email=f"stop_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Stop Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)

        svc = VMLabEngineService(session)
        vm = await svc.provision_vm(user=student)
        await svc.stop_vm(vm.id, student)

        # Attempt to get ticket for stopped VM
        with pytest.raises(ValueError, match="Faqat RUNNING holatidagi VM"):
            await VMTicketManager.create_ticket(session, vm, student.id)

        # Clean up
        await svc.terminate_vm(vm.id, student)


def test_simulated_terminal_command_handler():
    """Tests the simulated VT100 command interpreter responses."""
    dummy_vm = VirtualMachine(
        user_id=uuid.uuid4(),
        vm_name="dummy-vm",
        resource_profile="small",
        cpu_cores=1,
        memory_mb=1024,
        disk_gb=10,
        ip_address="10.200.0.12",
        is_simulated=True,
    )
    session = VMTerminalSession(websocket=None, vm=dummy_vm)

    assert session._handle_sim_cmd("whoami") == "student"
    assert "uid=1000" in session._handle_sim_cmd("id")
    assert "Linux" in session._handle_sim_cmd("uname")
    assert "brief" in session._handle_sim_cmd("ls")
    assert "eth0" in session._handle_sim_cmd("ip a")
    assert "command not found" in session._handle_sim_cmd("unknown_binary_xyz")
