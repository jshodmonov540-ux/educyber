import asyncio
import json
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.main import app
from backend.app.vm_engine.ssh_gateway.app import ssh_gateway_app
from backend.app.vm_engine.ssh_gateway.terminal_session import VMTerminalSession
from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.lab import Lab, LabType, LabStatus
from backend.app.models.vm import VMStatus
from backend.app.vm_engine.service import VMLabEngineService
from backend.app.vm_engine.repository import VMRepository
from backend.app.vm_engine.cleaner import VMCleaner
from backend.app.vm_engine.providers.proxmox import ProxmoxVMProvider
from backend.app.vm_engine.providers.factory import get_vm_provider
from backend.app.vm_engine.schemas import VMProvisionJobPayload
from backend.app.vm_engine.ssh_gateway.ticket_manager import VMTicketManager
from backend.app.vm_engine.ssh_gateway.security import (
    validate_ssh_destination,
    validate_websocket_origin,
    gateway_tracker,
)


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


# ---------------------------------------------------------------------------
# 1. SSH Gateway SSRF & Destination Validation Tests
# ---------------------------------------------------------------------------

def test_ssh_gateway_blocks_ssrf_and_internal_ports():
    """
    Verifies strict SSH Destination Allowlist:
    - Rejects IPv4/IPv6 loopback, IPv4-mapped IPv6, link-local, public IPs,
      private networks outside ALLOWED_VM_SUBNETS, and hostnames (DNS rebinding).
    - Allows only explicit VM subnets and allowed SSH ports.
    """
    # Loopback (IPv4, IPv6, IPv4-mapped IPv6)
    with pytest.raises(PermissionError, match="Loopback"):
        validate_ssh_destination("127.0.0.1", 22)
    with pytest.raises(PermissionError, match="Loopback"):
        validate_ssh_destination("::1", 22)
    with pytest.raises(PermissionError, match="Loopback"):
        validate_ssh_destination("::ffff:127.0.0.1", 22)

    # Cloud metadata / link-local (IPv4 & IPv6)
    with pytest.raises(PermissionError, match="Metadata"):
        validate_ssh_destination("169.254.169.254", 22)
    with pytest.raises(PermissionError, match="Metadata"):
        validate_ssh_destination("fe80::1", 22)

    # DNS / Hostnames (prevent DNS rebinding)
    for host in ["localhost", "postgres", "evil.example.com", "10.200.0.15%eth0"]:
        with pytest.raises(PermissionError):
            validate_ssh_destination(host, 22)

    # Private networks OUTSIDE allowed VM subnets (10.200.0.0/16, 10.201.0.0/16)
    for unauthorized_ip in ["192.168.1.10", "172.16.0.5", "10.0.0.1", "8.8.8.8", "2001:4860:4860::8888"]:
        with pytest.raises(PermissionError, match="allowlist"):
            validate_ssh_destination(unauthorized_ip, 22)

    # Internal infrastructure & non-SSH ports on an allowed IP
    for forbidden_port in [5432, 6379, 8000, 8006, 2375, 2376, 8080]:
        with pytest.raises(PermissionError, match="allowlist|ro'yxatida emas"):
            validate_ssh_destination("10.200.0.15", forbidden_port)

    # Valid lab VM private IPs inside ALLOWED_VM_SUBNETS and port 22
    validate_ssh_destination("10.200.0.15", 22)
    validate_ssh_destination("10.201.5.20", 22)


def test_proxmox_provider_ssrf_and_tls_defaults():
    """Verifies Proxmox provider validates host against SSRF and defaults to TLS verification."""
    assert settings.PROXMOX_VERIFY_SSL is True

    with pytest.raises(ValueError, match="not permitted"):
        ProxmoxVMProvider(host="169.254.169.254")

    with pytest.raises(ValueError, match="forbidden characters"):
        ProxmoxVMProvider(host="pve.local/../../etc")

    with pytest.raises(ValueError, match="forbidden characters"):
        ProxmoxVMProvider(host="user@evil.com")


def test_worker_job_payload_has_no_shell_command_fields():
    """Verifies VM worker job payload schema strictly validates fields and accepts no shell commands."""
    valid = VMProvisionJobPayload(
        vm_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        vm_name="pca-vm-test",
        profile_name="small",
        cpu_cores=1,
        memory_mb=1024,
        disk_gb=10,
        provider_type="proxmox",
    )
    assert not hasattr(valid, "command")
    assert not hasattr(valid, "shell_cmd")


# ---------------------------------------------------------------------------
# 2. WebSocket Origin, Auth, Replay, Cross-VM & Concurrency Tests
# ---------------------------------------------------------------------------

def test_websocket_origin_validation():
    """Verifies WebSocket Origin validation blocks untrusted origins (CSWSH protection)."""
    assert validate_websocket_origin("http://localhost:3000") is True
    assert validate_websocket_origin("http://127.0.0.1:3000") is True
    assert validate_websocket_origin("https://evil-attacker.com") is False

    with patch.object(settings, "APP_ENV", "production"):
        assert validate_websocket_origin(None) is False
        assert validate_websocket_origin("http://test") is False


@pytest.mark.asyncio
async def test_concurrent_ticket_consumption_race_condition(pg_session_factory):
    """
    Simulates 5 simultaneous WebSocket connections attempting to replay the same single-use ticket.
    Atomic UPDATE ... RETURNING must allow EXACTLY 1 to succeed and reject the other 4.
    """
    async with pg_session_factory() as session:
        student = User(
            email=f"race_tkt_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Race Ticket Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

        svc = VMLabEngineService(session)
        vm = await svc.provision_vm(user=student)
        raw_ticket, _ = await VMTicketManager.create_ticket(session, vm, student.id)

    async def _try_consume():
        async with pg_session_factory() as s:
            try:
                await VMTicketManager.validate_and_consume_ticket(s, raw_ticket)
                return True
            except PermissionError:
                return False

    results = await asyncio.gather(*[_try_consume() for _ in range(5)])
    assert results.count(True) == 1
    assert results.count(False) == 4

    async with pg_session_factory() as session:
        await VMLabEngineService(session).terminate_vm(vm.id, student)


def test_websocket_terminal_end_to_end_security(pg_session_factory):
    """
    Tests actual FastAPI WebSocket terminal endpoint:
    - Rejects untrusted Origin
    - Rejects ticket in URL query string
    - Connects with valid first-message auth ticket & runs simulated command
    - Rejects ticket replay & cross-VM ticket reuse
    - Allows clean reconnection with a fresh ticket
    """
    async def _setup():
        async with pg_session_factory() as session:
            student = User(
                email=f"ws_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
                full_name="WS Student",
                hashed_password=hash_password("Pass2026!"),
                role=UserRole.STUDENT,
            )
            session.add(student)
            await session.commit()
            await session.refresh(student)
            from datetime import datetime, timezone, timedelta
            from sqlalchemy import select
            from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
            pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
            if pro_plan:
                session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
                await session.commit()

            svc = VMLabEngineService(session)
            vm1 = await svc.provision_vm(user=student)
            vm2 = await svc.provision_vm(user=student)

            t1, _ = await VMTicketManager.create_ticket(session, vm1, student.id)
            t2, _ = await VMTicketManager.create_ticket(session, vm1, student.id)
            t_reconnect, _ = await VMTicketManager.create_ticket(session, vm1, student.id)
            return student, vm1, vm2, t1, t2, t_reconnect

    student, vm1, vm2, t1, t2, t_reconnect = asyncio.run(_setup())

    with TestClient(ssh_gateway_app) as client:
        # 0. Gateway health check
        health_res = client.get("/healthz")
        assert health_res.status_code == 200
        assert health_res.json()["service"] == "ssh_gateway"

        # 1. Untrusted Origin must be rejected
        with pytest.raises(Exception):
            with client.websocket_connect(
                f"/api/v1/ws/vms/{vm1.id}/terminal",
                headers={"origin": "https://evil.example.com"},
            ):
                pass

        # 2. Query string ticket must be rejected (no secrets in URL)
        with pytest.raises(Exception):
            with client.websocket_connect(
                f"/api/v1/ws/vms/{vm1.id}/terminal?ticket={t1}",
                headers={"origin": "http://localhost:3000"},
            ):
                pass

        # 3. Valid connection with first-message auth
        with client.websocket_connect(
            f"/api/v1/ws/vms/{vm1.id}/terminal",
            headers={"origin": "http://localhost:3000"},
        ) as ws:
            ws.send_text(json.dumps({"type": "auth", "ticket": t1}))
            banner = ws.receive_text()
            assert "SIMULATED" in banner
            prompt = ws.receive_text()
            assert "student@" in prompt

            # Send resize frame & command
            ws.send_text(json.dumps({"type": "resize", "cols": 100, "rows": 30}))
            ws.send_text("whoami\r")
            # Read echoed characters and output
            collected = ""
            for _ in range(15):
                chunk = ws.receive_text()
                collected += chunk
                if "student" in collected and "student@cyberacademy-vm" in collected:
                    break
            assert "student" in collected

        # 4. Ticket replay (t1 already used) must fail
        with client.websocket_connect(
            f"/api/v1/ws/vms/{vm1.id}/terminal",
            headers={"origin": "http://localhost:3000"},
        ) as ws:
            ws.send_text(json.dumps({"type": "auth", "ticket": t1}))
            err_msg = ws.receive_text()
            assert "AUTH ERROR" in err_msg

        # 5. Cross-VM ticket reuse (t2 was issued for vm1, used on vm2) must fail
        with client.websocket_connect(
            f"/api/v1/ws/vms/{vm2.id}/terminal",
            headers={"origin": "http://localhost:3000"},
        ) as ws:
            ws.send_text(json.dumps({"type": "auth", "ticket": t2}))
            err_msg = ws.receive_text()
            assert "mismatch" in err_msg.lower()

        # 6. Reconnect with fresh ticket t_reconnect succeeds
        with client.websocket_connect(
            f"/api/v1/ws/vms/{vm1.id}/terminal",
            headers={"origin": "http://localhost:3000"},
        ) as ws:
            ws.send_text(json.dumps({"type": "auth", "ticket": t_reconnect}))
            banner = ws.receive_text()
            assert "VIRTUAL LAB TERMINAL" in banner

    async def _cleanup():
        async with pg_session_factory() as session:
            svc = VMLabEngineService(session)
            await svc.terminate_vm(vm1.id, student)
            await svc.terminate_vm(vm2.id, student)

    asyncio.run(_cleanup())


def test_ws_concurrent_connection_limit():
    """Verifies gateway_tracker limits both pre-auth and active WebSocket connections per VM and IP."""
    vm_id = uuid.uuid4()
    gateway_tracker.acquire_preauth_slot("198.51.100.1", vm_id, "p1")
    gateway_tracker.acquire_preauth_slot("198.51.100.2", vm_id, "p2")
    # 3rd simultaneous unauthenticated attempt to the same VM must be rejected BEFORE accept
    with pytest.raises(PermissionError, match="maksimal ulanishlar limiti"):
        gateway_tracker.acquire_preauth_slot("198.51.100.3", vm_id, "p3")

    gateway_tracker.promote_to_active_ws("198.51.100.1", vm_id, "p1")
    gateway_tracker.release_preauth_slot("198.51.100.2", vm_id, "p2")
    gateway_tracker.release_ws_slot(vm_id, "p1")

    # Per-IP pre-auth flood protection across multiple VMs
    ip = "198.51.100.99"
    created_vms = [uuid.uuid4() for _ in range(settings.MAX_PREAUTH_WS_PER_IP + 1)]
    for i in range(settings.MAX_PREAUTH_WS_PER_IP):
        gateway_tracker.acquire_preauth_slot(ip, created_vms[i], f"flood-{i}")
    with pytest.raises(PermissionError, match="tasdiqlanmagan WebSocket"):
        gateway_tracker.acquire_preauth_slot(ip, created_vms[-1], "flood-overflow")
    for i in range(settings.MAX_PREAUTH_WS_PER_IP):
        gateway_tracker.release_preauth_slot(ip, created_vms[i], f"flood-{i}")


def test_ws_unauthenticated_commands_and_oversized_auth_rejected(pg_session_factory):
    """Verifies unauthenticated WebSocket clients cannot send terminal I/O or oversized auth frames."""
    vm_id = uuid.uuid4()
    with TestClient(ssh_gateway_app) as client:
        # 1. Sending terminal command instead of {"type": "auth"} closes immediately
        with client.websocket_connect(
            f"/api/v1/ws/vms/{vm_id}/terminal",
            headers={"origin": "http://localhost:3000"},
        ) as ws:
            ws.send_text("whoami\r")
            msg = ws.receive_text()
            assert "AUTH ERROR" in msg

        # 2. Oversized auth payload (>512 bytes) is rejected immediately
        with client.websocket_connect(
            f"/api/v1/ws/vms/{vm_id}/terminal",
            headers={"origin": "http://localhost:3000"},
        ) as ws:
            ws.send_text("A" * 600)
            msg = ws.receive_text()
            assert "AUTH ERROR" in msg


@pytest.mark.asyncio
async def test_global_concurrent_quota_enforcement_across_users(pg_session_factory):
    """
    Launches 4 simultaneous provisioning requests from 4 DIFFERENT students
    when MAX_GLOBAL_CONCURRENT_VMS is 2. Global advisory lock must strictly enforce 2.
    """
    students = []
    async with pg_session_factory() as session:
        for i in range(4):
            s = User(
                email=f"gquota_{i}_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
                full_name=f"Global Quota {i}",
                hashed_password=hash_password("Pass2026!"),
                role=UserRole.STUDENT,
            )
            session.add(s)
            students.append(s)
        await session.commit()
        for s in students:
            await session.refresh(s)

    async def _provision_for(student: User):
        async with pg_session_factory() as s:
            svc = VMLabEngineService(s)
            try:
                vm = await svc.provision_vm(user=student, profile_name="small")
                return ("ok", vm.id, student)
            except RuntimeError as e:
                return ("rejected", str(e), student)

    async with pg_session_factory() as s:
        baseline_active = await VMRepository.count_global_active_vms(s)

    with patch.object(settings, "MAX_GLOBAL_CONCURRENT_VMS", baseline_active + 2):
        results = await asyncio.gather(*[_provision_for(st) for st in students])

    succeeded = [r for r in results if r[0] == "ok"]
    rejected = [r for r in results if r[0] == "rejected"]
    assert len(succeeded) == 2
    assert len(rejected) == 2

    async with pg_session_factory() as session:
        svc = VMLabEngineService(session)
        for _, vm_id, st in succeeded:
            await svc.terminate_vm(vm_id, st)


# ---------------------------------------------------------------------------
# 3. Quota Race Conditions, Failed Provisioning Rollback & Reconciliation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_concurrent_quota_enforcement_prevents_bypass(pg_session_factory):
    """
    Launches 4 simultaneous provisioning requests for the same student.
    Advisory locks must strictly enforce MAX_VMS_PER_STUDENT (2):
    at most 2 succeed and at least 2 are rejected with quota error.
    """
    async with pg_session_factory() as session:
        student = User(
            email=f"quota_race_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Quota Race Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

    async def _provision_one():
        async with pg_session_factory() as s:
            svc = VMLabEngineService(s)
            try:
                vm = await svc.provision_vm(user=student, profile_name="small")
                return ("ok", vm.id)
            except ValueError as e:
                return ("rejected", str(e))

    results = await asyncio.gather(*[_provision_one() for _ in range(4)])
    succeeded = [r for r in results if r[0] == "ok"]
    rejected = [r for r in results if r[0] == "rejected"]

    assert len(succeeded) == settings.MAX_VMS_PER_STUDENT
    assert len(rejected) == 4 - settings.MAX_VMS_PER_STUDENT

    # Cleanup
    async with pg_session_factory() as session:
        svc = VMLabEngineService(session)
        for _, vm_id in succeeded:
            await svc.terminate_vm(vm_id, student)


@pytest.mark.asyncio
async def test_failed_provisioning_destroys_orphan_vm(pg_session_factory):
    """
    If provider.create_vm() succeeds but provider.start_vm() fails,
    the service must call provider.destroy_vm() so no orphan VM remains.
    """
    async with pg_session_factory() as session:
        student = User(
            email=f"orphan_test_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Orphan Test",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

        provider = get_vm_provider()
        svc = VMLabEngineService(session)

        with patch.object(provider, "start_vm", new=AsyncMock(side_effect=RuntimeError("Simulated boot failure"))):
            with pytest.raises(RuntimeError, match="Simulated boot failure"):
                await svc.provision_vm(user=student, profile_name="small")

        # Verify no active VM remains for this student
        active_count = await VMRepository.count_active_vms_by_user(session, student.id)
        assert active_count == 0


@pytest.mark.asyncio
async def test_state_reconciliation_detects_missing_provider_vm(pg_session_factory):
    """Verifies VMCleaner.reconcile_vm_states() marks missing hypervisor VMs as FAILED."""
    async with pg_session_factory() as session:
        student = User(
            email=f"reconcile_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Reconcile Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            session.add(Subscription(user_id=student.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

        svc = VMLabEngineService(session)
        vm = await svc.provision_vm(user=student, profile_name="small")

        # Simulate hypervisor losing the VM outside DB knowledge
        provider = get_vm_provider()
        await provider.destroy_vm(vm.provider_vm_id)

        rec = await VMCleaner.reconcile_vm_states(session)
        assert rec["reconciled_count"] >= 1

        updated = await VMRepository.get_vm_by_id(session, vm.id)
        assert updated.status == VMStatus.FAILED.value
        assert "disappeared" in (updated.failure_reason or "").lower()


# ---------------------------------------------------------------------------
# 4. SSH Gateway Isolation & Secret Separation Tests
# ---------------------------------------------------------------------------

def test_fastapi_does_not_expose_ws_terminal_and_cannot_read_ssh_key():
    """
    Verifies architectural separation:
    - Main FastAPI app has NO /ws/vms/{vm_id}/terminal WebSocket route.
    - Main FastAPI app (SERVICE_ROLE='api') is strictly blocked from reading SSH private keys.
    """
    ws_paths = [getattr(r, "path", "") for r in app.routes]
    assert not any("/ws/vms/" in p for p in ws_paths)

    from backend.app.models.vm import VirtualMachine
    dummy_real_vm = VirtualMachine(
        user_id=uuid.uuid4(),
        vm_name="isolation-test-vm",
        resource_profile="small",
        cpu_cores=1,
        memory_mb=1024,
        disk_gb=10,
        ip_address="10.200.0.50",
        ssh_port=22,
        is_simulated=False,
    )
    term_sess = VMTerminalSession(websocket=None, vm=dummy_real_vm)

    with patch.object(settings, "SERVICE_ROLE", "api"):
        with patch.object(settings, "SSH_GATEWAY_PRIVATE_KEY_PATH", "/run/secrets/vm_ssh_key"):
            with pytest.raises(PermissionError, match="ssh_gateway"):
                asyncio.run(term_sess._run_real_ssh_terminal())


def test_ssh_gateway_reads_restricted_key_only_with_gateway_role(tmp_path):
    """
    Verifies that with SERVICE_ROLE='ssh_gateway', the gateway can load a valid RSA key
    stored with restricted permissions, while never exposing it to FastAPI.
    """
    import paramiko

    key_file = tmp_path / "vm_ssh_key"
    rsa_key = paramiko.RSAKey.generate(2048)
    rsa_key.write_private_key_file(str(key_file))

    from backend.app.models.vm import VirtualMachine
    dummy_real_vm = VirtualMachine(
        user_id=uuid.uuid4(),
        vm_name="gateway-key-test",
        resource_profile="small",
        cpu_cores=1,
        memory_mb=1024,
        disk_gb=10,
        ip_address="10.200.0.51",
        ssh_port=22,
        is_simulated=False,
    )

    mock_ws = AsyncMock()
    term_sess = VMTerminalSession(websocket=mock_ws, vm=dummy_real_vm)

    with patch.object(settings, "SERVICE_ROLE", "ssh_gateway"):
        with patch.object(settings, "SSH_GATEWAY_PRIVATE_KEY_PATH", str(key_file)):
            with patch("paramiko.SSHClient.connect", side_effect=OSError("No real VM in dev")) as mock_conn:
                asyncio.run(term_sess._run_real_ssh_terminal())
                assert mock_conn.called
                kwargs = mock_conn.call_args.kwargs
                assert kwargs["hostname"] == "10.200.0.51"
                assert kwargs["port"] == 22
                assert kwargs["pkey"] is not None
