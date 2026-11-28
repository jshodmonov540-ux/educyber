import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.lab import Lab, LabStatus, LabType, LabSession, LabSessionStatus
from backend.app.lab_engine.token_manager import SessionTokenManager
from backend.app.lab_engine.service import DockerLabEngineService
from backend.app.lab_engine.cleaner import DockerCleaner
from backend.app.schemas.lab_config import compute_flag_hmac
from fastapi import HTTPException


async def create_user(db: AsyncSession, email: str, role: UserRole, full_name: str) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password("DockerLabEngine123!"),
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
        "password": "DockerLabEngine123!"
    })
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


async def create_published_docker_lab(db: AsyncSession, admin: User, slug_suffix: str = "1") -> Lab:
    flag_val = f"FLAG{{docker_secure_token_{slug_suffix}}}"
    flag_hash = compute_flag_hmac(flag_val)

    config = {
        "slug": f"docker-sqli-lab-{slug_suffix}",
        "title": f"Docker SQL Injection Lab {slug_suffix}",
        "lab_type": "docker",
        "difficulty": "medium",
        "category": "web_security",
        "estimated_time_minutes": 60,
        "points": 100,
        "docker_config": {
            "type": "docker",
            "image": "alpine:latest",
            "exposed_ports": [80],
            "environment_variables": {"PORT": "80"},
            "cpu_limit": 1.0,
            "memory_limit_mb": 512,
            "pids_limit": 100,
            "read_only_rootfs": False,
        },
        "tasks": [
            {
                "id": "task-sqli-1",
                "title": "Bypass Admin Login",
                "description": "Exploit SQLi to extract flag",
                "points": 50,
                "flags": [
                    {
                        "id": "flag-sqli-1",
                        "flag_hash": flag_hash,
                        "is_case_sensitive": True,
                        "normalize_whitespace": True,
                    }
                ],
            }
        ],
    }

    lab = Lab(
        slug=f"docker-sqli-lab-{slug_suffix}",
        title=f"Docker SQL Injection Lab {slug_suffix}",
        description="Exploit real Docker container vulnerability",
        lab_type=LabType.DOCKER.value,
        difficulty="medium",
        category="web_security",
        estimated_time_minutes=60,
        points=100,
        is_published=True,
        status=LabStatus.PUBLISHED.value,
        is_archived=False,
        version=1,
        config=config,
        created_by=admin.id,
    )
    db.add(lab)
    await db.commit()
    await db.refresh(lab)
    return lab


# -------------------------------------------------------------
# Unit Tests: Token Manager & State Machine
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_session_token_manager():
    sid = str(uuid.uuid4())
    uid = str(uuid.uuid4())
    token = SessionTokenManager.generate_token(sid, uid, expires_delta_seconds=300)
    assert token and len(token.split(".")) == 3

    payload = SessionTokenManager.verify_token(token)
    assert payload is not None
    assert payload["sub"] == sid
    assert payload["uid"] == uid

    # Tampered token
    tampered = token[:-5] + "XXXXX"
    assert SessionTokenManager.verify_token(tampered) is None

    # Expired token
    expired_token = SessionTokenManager.generate_token(sid, uid, expires_delta_seconds=-10)
    assert SessionTokenManager.verify_token(expired_token) is None


@pytest.mark.asyncio
async def test_state_machine_transitions():
    # Valid transitions
    DockerLabEngineService._validate_transition("pending", "provisioning")
    DockerLabEngineService._validate_transition("provisioning", "starting")
    DockerLabEngineService._validate_transition("starting", "running")
    DockerLabEngineService._validate_transition("running", "stopping")
    DockerLabEngineService._validate_transition("stopping", "stopped")
    DockerLabEngineService._validate_transition("stopped", "starting")
    DockerLabEngineService._validate_transition("running", "terminated")

    # Invalid transitions must raise HTTPException with 400
    with pytest.raises(HTTPException) as exc:
        DockerLabEngineService._validate_transition("terminated", "running")
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException) as exc:
        DockerLabEngineService._validate_transition("pending", "running")
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException) as exc:
        DockerLabEngineService._validate_transition("stopped", "stopping")
    assert exc.value.status_code == 400


# -------------------------------------------------------------
# Integration Tests: Lab Session Lifecycle
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_full_docker_session_lifecycle(client: TestClient, db_session: AsyncSession):
    admin = await create_user(db_session, "docker_admin1@edu.uz", UserRole.ADMIN, "Docker Admin")
    student1 = await create_user(db_session, "docker_student1@edu.uz", UserRole.STUDENT, "Student One")
    student2 = await create_user(db_session, "docker_student2@edu.uz", UserRole.STUDENT, "Student Two")

    lab1 = await create_published_docker_lab(db_session, admin, slug_suffix="life1")
    lab2 = await create_published_docker_lab(db_session, admin, slug_suffix="life2")

    s1_token = get_token(client, "docker_student1@edu.uz")
    s2_token = get_token(client, "docker_student2@edu.uz")
    headers_s1 = {"Authorization": f"Bearer {s1_token}"}
    headers_s2 = {"Authorization": f"Bearer {s2_token}"}

    # 1. Student 1 starts session
    res = client.post(f"/api/v1/labs/{lab1.id}/sessions", json={"custom_timeout_minutes": 45}, headers=headers_s1)
    assert res.status_code == 201, res.text
    s_data = res.json()
    assert s_data["status"] == "running"
    assert s_data["port"] is not None
    assert s_data["access_token"] is not None
    assert s_data["access_url"] is not None
    session_id = s_data["id"]

    # 2. Verify active session endpoint
    res_active = client.get(f"/api/v1/labs/{lab1.id}/sessions/active", headers=headers_s1)
    assert res_active.status_code == 200
    assert res_active.json()["id"] == session_id

    # 3. Idempotent start: calling start again for same lab returns existing active session
    res_idempotent = client.post(f"/api/v1/labs/{lab1.id}/sessions", json={}, headers=headers_s1)
    assert res_idempotent.status_code == 201
    assert res_idempotent.json()["id"] == session_id

    # 4. Student concurrent limit: Student 1 tries to start a second lab while lab 1 is RUNNING -> 409 Conflict
    res_conflict = client.post(f"/api/v1/labs/{lab2.id}/sessions", json={}, headers=headers_s1)
    assert res_conflict.status_code == 409
    err_msg = res_conflict.json().get("error", {}).get("message") or res_conflict.json().get("detail", "")
    assert "allaqachon faol" in err_msg

    # 5. Student Isolation: Student 2 tries to access Student 1's session -> 403 Forbidden
    res_forbidden_get = client.get(f"/api/v1/lab-sessions/{session_id}", headers=headers_s2)
    assert res_forbidden_get.status_code == 403

    res_forbidden_stop = client.post(f"/api/v1/lab-sessions/{session_id}/stop", headers=headers_s2)
    assert res_forbidden_stop.status_code == 403

    # 6. Stop session: RUNNING -> STOPPED
    res_stop = client.post(f"/api/v1/lab-sessions/{session_id}/stop", headers=headers_s1)
    assert res_stop.status_code == 200
    assert res_stop.json()["status"] == "stopped"

    # Cannot stop again while stopped
    res_stop_again = client.post(f"/api/v1/lab-sessions/{session_id}/stop", headers=headers_s1)
    assert res_stop_again.status_code == 400

    # 7. Restart session: STOPPED -> RUNNING
    res_restart = client.post(f"/api/v1/lab-sessions/{session_id}/restart", headers=headers_s1)
    assert res_restart.status_code == 200
    assert res_restart.json()["status"] == "running"

    # 8. Extend session
    res_extend = client.post(f"/api/v1/lab-sessions/{session_id}/extend", json={"minutes": 30}, headers=headers_s1)
    assert res_extend.status_code == 200

    # 9. Access token endpoint
    res_access = client.get(f"/api/v1/lab-sessions/{session_id}/access", headers=headers_s1)
    assert res_access.status_code == 200
    assert "access_token" in res_access.json()

    # 10. Flag verification
    # Wrong flag
    res_flag_wrong = client.post(
        f"/api/v1/lab-sessions/{session_id}/verify-flag",
        json={"task_id": "task-sqli-1", "flag": "FLAG{wrong_flag}"},
        headers=headers_s1
    )
    assert res_flag_wrong.status_code == 200
    assert res_flag_wrong.json()["correct"] is False
    assert res_flag_wrong.json()["points_awarded"] == 0

    # Correct flag
    res_flag_correct = client.post(
        f"/api/v1/lab-sessions/{session_id}/verify-flag",
        json={"task_id": "task-sqli-1", "flag": "FLAG{docker_secure_token_life1}"},
        headers=headers_s1
    )
    assert res_flag_correct.status_code == 200
    assert res_flag_correct.json()["correct"] is True
    assert res_flag_correct.json()["points_awarded"] == 50

    # 11. Lifecycle Events audit log
    res_events = client.get(f"/api/v1/lab-sessions/{session_id}/events", headers=headers_s1)
    assert res_events.status_code == 200
    events = res_events.json()
    assert len(events) >= 4
    event_types = [e["event_type"] for e in events]
    assert "SESSION_RUNNING" in event_types
    assert "FLAG_SUBMITTED" in event_types

    # 12. Terminate session
    res_term = client.post(f"/api/v1/lab-sessions/{session_id}/terminate", headers=headers_s1)
    assert res_term.status_code == 200
    assert res_term.json()["status"] == "terminated"

    # Terminate is idempotent
    res_term_again = client.post(f"/api/v1/lab-sessions/{session_id}/terminate", headers=headers_s1)
    assert res_term_again.status_code == 200
    assert res_term_again.json()["status"] == "terminated"


@pytest.mark.asyncio
async def test_unpublished_lab_session_rejection(client: TestClient, db_session: AsyncSession):
    admin = await create_user(db_session, "unpub_admin@edu.uz", UserRole.ADMIN, "Unpub Admin")
    student = await create_user(db_session, "unpub_student@edu.uz", UserRole.STUDENT, "Unpub Student")

    # Draft lab
    lab = Lab(
        slug="draft-lab-01",
        title="Draft Docker Lab",
        description="Draft",
        lab_type=LabType.DOCKER.value,
        difficulty="easy",
        category="web_security",
        is_published=False,
        status=LabStatus.DRAFT.value,
        config={},
        created_by=admin.id,
    )
    db_session.add(lab)
    await db_session.commit()

    token = get_token(client, "unpub_student@edu.uz")
    res = client.post(f"/api/v1/labs/{lab.id}/sessions", json={}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 400
    err_msg = res.json().get("error", {}).get("message") or res.json().get("detail", "")
    assert "chop etilmagan" in err_msg


@pytest.mark.asyncio
async def test_admin_monitoring_and_cleaner(client: TestClient, db_session: AsyncSession):
    admin = await create_user(db_session, "admin_monitor@edu.uz", UserRole.ADMIN, "Admin Monitor")
    student = await create_user(db_session, "student_mon@edu.uz", UserRole.STUDENT, "Student Monitor")
    lab = await create_published_docker_lab(db_session, admin, slug_suffix="mon1")

    admin_token = get_token(client, "admin_monitor@edu.uz")
    student_token = get_token(client, "student_mon@edu.uz")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # 1. Health check
    res_health = client.get("/api/v1/admin/lab-engine/health", headers=admin_headers)
    assert res_health.status_code == 200
    h_data = res_health.json()
    assert "simulation_mode" in h_data
    assert "status" in h_data

    # Student cannot access admin health check
    res_h_stud = client.get("/api/v1/admin/lab-engine/health", headers=student_headers)
    assert res_h_stud.status_code == 403

    # 2. Worker heartbeat
    res_hb = client.post(
        "/api/v1/admin/lab-workers/heartbeat",
        json={
            "worker_id": "worker-node-alpha",
            "hostname": "alpha.cloud.cyberacademy.uz",
            "ip_address": "10.0.1.5",
            "status": "active",
            "docker_version": "27.0.3",
            "daemon_connected": True,
            "max_concurrent_sessions": 25,
            "current_sessions_count": 3,
            "total_cpu_cores": 16.0,
            "total_memory_mb": 32768.0,
            "available_memory_mb": 24500.0,
        },
        headers=admin_headers
    )
    assert res_hb.status_code == 200
    assert res_hb.json()["worker_id"] == "worker-node-alpha"

    # 3. List workers
    res_workers = client.get("/api/v1/admin/lab-workers", headers=admin_headers)
    assert res_workers.status_code == 200
    w_list = res_workers.json()
    assert any(w["worker_id"] == "worker-node-alpha" for w in w_list)

    # 4. Student starts session, admin lists all sessions
    res_s = client.post(f"/api/v1/labs/{lab.id}/sessions", json={}, headers=student_headers)
    assert res_s.status_code == 201
    s_id = res_s.json()["id"]

    res_all_s = client.get("/api/v1/admin/lab-sessions", headers=admin_headers)
    assert res_all_s.status_code == 200
    assert any(s["id"] == s_id for s in res_all_s.json())

    # 5. Admin force-terminates session
    res_admin_term = client.post(f"/api/v1/admin/lab-sessions/{s_id}/terminate", headers=admin_headers)
    assert res_admin_term.status_code == 200
    assert res_admin_term.json()["status"] == "terminated"

    # 6. Cleaner sweep expired sessions
    # Create manually an expired session
    exp_session = LabSession(
        user_id=student.id,
        lab_id=lab.id,
        lab_version=1,
        status=LabSessionStatus.RUNNING.value,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    db_session.add(exp_session)
    await db_session.commit()

    res_sweep = client.post("/api/v1/admin/lab-sessions/sweep-expired", headers=admin_headers)
    assert res_sweep.status_code == 200
    assert res_sweep.json()["swept_count"] >= 1


@pytest.mark.asyncio
async def test_worker_authentication_and_job_validation(client: TestClient, db_session: AsyncSession):
    student = await create_user(db_session, "worker_intruder@edu.uz", UserRole.STUDENT, "Intruder Student")
    student_token = get_token(client, "worker_intruder@edu.uz")
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # 1. Student cannot access worker heartbeat endpoint (403 Forbidden)
    res_student_hb = client.post(
        "/api/v1/admin/lab-workers/heartbeat",
        json={
            "worker_id": "rogue-worker",
            "hostname": "rogue.host",
            "ip_address": "1.2.3.4",
            "daemon_connected": True,
            "max_concurrent_sessions": 10,
            "current_sessions_count": 0,
        },
        headers=student_headers
    )
    assert res_student_hb.status_code == 403

    # 2. Worker shared secret header allows internal worker dispatch without student JWT
    valid_worker_headers = {"X-Worker-Token": "internal-docker-worker-secret-pca-2026"}
    res_worker_hb = client.post(
        "/api/v1/admin/lab-workers/heartbeat",
        json={
            "worker_id": "isolated-worker-01",
            "hostname": "worker01.internal",
            "ip_address": "10.0.2.15",
            "status": "active",
            "daemon_connected": True,
            "max_concurrent_sessions": 20,
            "current_sessions_count": 0,
        },
        headers=valid_worker_headers
    )
    assert res_worker_hb.status_code == 200
    assert res_worker_hb.json()["worker_id"] == "isolated-worker-01"

    # 3. Invalid worker token is strictly rejected (403 Forbidden)
    bad_worker_headers = {"X-Worker-Token": "wrong-secret-token-123"}
    res_bad_worker = client.post(
        "/api/v1/admin/lab-workers/heartbeat",
        json={
            "worker_id": "isolated-worker-01",
            "hostname": "worker01.internal",
            "ip_address": "10.0.2.15",
            "status": "active",
            "daemon_connected": True,
            "max_concurrent_sessions": 20,
            "current_sessions_count": 0,
        },
        headers=bad_worker_headers
    )
    assert res_bad_worker.status_code == 403

    # 4. Worker job endpoint accepts ONLY validated schema
    dummy_session_id = str(uuid.uuid4())
    res_job_invalid = client.post(
        "/api/v1/admin/lab-workers/jobs/provision",
        json={
            "session_id": dummy_session_id,
            "image": "alpine:latest",
            "cpu_limit": 999.0,  # exceeds max 4.0 limit in schema
        },
        headers=valid_worker_headers
    )
    assert res_job_invalid.status_code == 422  # Pydantic validation error

