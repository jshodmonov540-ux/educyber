from datetime import datetime, timezone
from typing import Optional, List
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api import deps
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.lab import LabSession, LabWorker
from backend.app.models.user import User, UserRole
from backend.app.lab_engine.service import DockerLabEngineService
from backend.app.lab_engine.repository import LabEngineRepository
from backend.app.lab_engine.cleaner import DockerCleaner
from backend.app.lab_engine.docker_client import docker_client_wrapper
from backend.app.lab_engine.schemas import (
    SessionStartRequest,
    SessionExtendRequest,
    SessionFlagVerifyRequest,
    SessionFlagVerifyResponse,
    SessionDetailResponse,
    SessionEventResponse,
    SessionAccessTokenResponse,
    LabWorkerHeartbeatRequest,
    LabWorkerResponse,
    LabEngineHealthResponse,
    WorkerProvisionJobPayload,
    WorkerTeardownJobPayload,
)

router = APIRouter()
admin_router = APIRouter()


async def verify_admin_or_worker_secret(
    x_worker_token: Optional[str] = Header(None, alias="X-Worker-Token"),
    current_user: Optional[User] = Depends(deps.get_optional_current_user),
) -> bool:
    """Enforces authentication for internal worker operations: either Admin JWT or valid worker secret token."""
    if x_worker_token and x_worker_token == settings.DOCKER_WORKER_SECRET:
        return True
    if current_user and current_user.role == UserRole.ADMIN:
        return True
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Avtorizatsiya rad etildi: Worker boshqaruviga faqat Admin yoki ruxsat etilgan Worker servisi kira oladi."
    )


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _to_detail_response(s: LabSession) -> SessionDetailResponse:
    now = datetime.now(timezone.utc)
    exp = ensure_utc(s.expires_at) or now
    rem = int((exp - now).total_seconds()) if exp > now else 0
    conn = s.connection_details or {}
    is_sim = conn.get("is_simulated", False) or bool(s.docker_container_id and str(s.docker_container_id).startswith("sim-fake-c-"))
    exec_mode = conn.get("execution_mode") or ("SIMULATION" if is_sim else ("REAL_DOCKER" if docker_client_wrapper.is_daemon_connected else "DOCKER_UNAVAILABLE"))
    return SessionDetailResponse(
        id=s.id,
        lab_id=s.lab_id,
        user_id=s.user_id,
        lab_title=s.lab.title if s.lab else "",
        lab_slug=s.lab.slug if s.lab else "",
        lab_version=s.lab_version,
        status=s.status,
        worker_id=s.worker_id,
        ip_address=s.ip_address,
        port=s.port,
        connection_details=conn,
        access_token=s.access_token,
        access_url=s.access_url,
        expires_at=exp,
        time_remaining_seconds=rem,
        cpu_usage_percent=s.cpu_usage_percent,
        memory_usage_mb=s.memory_usage_mb,
        storage_usage_mb=s.storage_usage_mb,
        execution_mode=exec_mode,
        is_simulated=is_sim,
        started_at=ensure_utc(s.started_at),
        stopped_at=ensure_utc(s.stopped_at),
        failure_reason=s.failure_reason,
        created_at=ensure_utc(s.created_at) or now,
    )


# -------------------------------------------------------------
# Student & General Session Endpoints
# -------------------------------------------------------------
@router.post("/labs/{lab_id}/sessions", response_model=SessionDetailResponse, status_code=status.HTTP_201_CREATED)
async def start_lab_session(
    lab_id: uuid.UUID,
    req_data: Optional[SessionStartRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Starts or provisions a Docker lab session for the student."""
    custom_timeout = req_data.custom_timeout_minutes if req_data else None
    session = await DockerLabEngineService.start_session(
        db,
        user=current_user,
        lab_id=lab_id,
        custom_timeout_minutes=custom_timeout
    )
    return _to_detail_response(session)


@router.get("/labs/{lab_id}/sessions/active", response_model=Optional[SessionDetailResponse])
async def get_active_lab_session(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Retrieves current student's active running/provisioning session for a lab."""
    session = await LabEngineRepository.get_active_session_for_user_and_lab(db, current_user.id, lab_id)
    if not session:
        return None
    return _to_detail_response(session)


@router.get("/lab-sessions", response_model=List[SessionDetailResponse])
async def list_student_sessions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Lists sessions initiated by the current student."""
    sessions = await LabEngineRepository.list_user_sessions(db, current_user.id, skip=skip, limit=limit)
    return [_to_detail_response(s) for s in sessions]


@router.get("/lab-sessions/{session_id}", response_model=SessionDetailResponse)
async def get_session_details(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Gets details, real-time stats and connection information for a lab session."""
    session = await DockerLabEngineService.get_session(db, current_user, session_id)
    return _to_detail_response(session)


@router.post("/lab-sessions/{session_id}/stop", response_model=SessionDetailResponse)
async def stop_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Pauses/stops a running lab session container."""
    session = await DockerLabEngineService.stop_session(db, current_user, session_id)
    return _to_detail_response(session)


@router.post("/lab-sessions/{session_id}/restart", response_model=SessionDetailResponse)
async def restart_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Restarts a stopped lab session container."""
    session = await DockerLabEngineService.restart_session(db, current_user, session_id)
    return _to_detail_response(session)


@router.post("/lab-sessions/{session_id}/terminate", response_model=SessionDetailResponse)
async def terminate_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Terminates and destroys container and network resources for a lab session."""
    session = await DockerLabEngineService.terminate_session(db, current_user, session_id)
    return _to_detail_response(session)


@router.post("/lab-sessions/{session_id}/extend", response_model=SessionDetailResponse)
async def extend_session(
    session_id: uuid.UUID,
    req_data: SessionExtendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Extends the duration of an active lab session."""
    session = await DockerLabEngineService.extend_session(db, current_user, session_id, minutes=req_data.minutes)
    return _to_detail_response(session)


@router.get("/lab-sessions/{session_id}/access", response_model=SessionAccessTokenResponse)
async def get_session_access_token(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Generates a secure, short-lived HMAC access token for the lab workspace."""
    return await DockerLabEngineService.get_session_access(db, current_user, session_id)


@router.post("/lab-sessions/{session_id}/verify-flag", response_model=SessionFlagVerifyResponse)
async def verify_task_flag(
    session_id: uuid.UUID,
    req_data: SessionFlagVerifyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Submits and verifies a flag for a specific task within an active lab session."""
    return await DockerLabEngineService.verify_flag(
        db,
        user=current_user,
        session_id=session_id,
        task_id=req_data.task_id,
        flag_input=req_data.flag
    )


@router.get("/lab-sessions/{session_id}/events", response_model=List[SessionEventResponse])
async def get_session_event_logs(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user)
):
    """Returns lifecycle audit events for the given session."""
    await DockerLabEngineService.get_session(db, current_user, session_id)  # Isolation check
    events = await LabEngineRepository.get_session_events(db, session_id)
    return [SessionEventResponse.model_validate(e) for e in events]


# -------------------------------------------------------------
# Admin / Worker Management Endpoints
# -------------------------------------------------------------
@admin_router.get("/lab-engine/health", response_model=LabEngineHealthResponse)
async def get_engine_health(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Returns overall Docker Lab Engine health, daemon status, and capacity."""
    return await DockerLabEngineService.get_health(db)


@admin_router.get("/lab-workers", response_model=List[LabWorkerResponse])
async def list_lab_workers(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Lists registered lab workers and their current capacity and health."""
    workers = await LabEngineRepository.list_workers(db)
    now = datetime.now(timezone.utc)
    res = []
    for w in workers:
        last_hb = ensure_utc(w.last_heartbeat_at) or now
        is_healthy = (now - last_hb).total_seconds() < 120 and w.status == "active"
        res.append(
            LabWorkerResponse(
                id=w.id,
                worker_id=w.worker_id,
                hostname=w.hostname,
                ip_address=w.ip_address,
                status=w.status,
                docker_version=w.docker_version,
                daemon_connected=w.daemon_connected,
                max_concurrent_sessions=w.max_concurrent_sessions,
                current_sessions_count=w.current_sessions_count,
                total_cpu_cores=w.total_cpu_cores,
                total_memory_mb=w.total_memory_mb,
                available_memory_mb=w.available_memory_mb,
                last_heartbeat_at=w.last_heartbeat_at,
                is_healthy=is_healthy,
            )
        )
    return res


@admin_router.post("/lab-workers/heartbeat", response_model=LabWorkerResponse)
async def worker_heartbeat(
    req_data: LabWorkerHeartbeatRequest,
    db: AsyncSession = Depends(get_db),
    _authorized: bool = Depends(verify_admin_or_worker_secret),
):
    """Receives periodic worker status and capacity heartbeat."""
    worker = await LabEngineRepository.get_or_create_worker(
        db,
        worker_id=req_data.worker_id,
        hostname=req_data.hostname,
        ip_address=req_data.ip_address,
        max_concurrent=req_data.max_concurrent_sessions,
        daemon_connected=req_data.daemon_connected,
        docker_version=req_data.docker_version,
    )
    worker.status = req_data.status
    worker.current_sessions_count = req_data.current_sessions_count
    worker.total_cpu_cores = req_data.total_cpu_cores
    worker.total_memory_mb = req_data.total_memory_mb
    worker.available_memory_mb = req_data.available_memory_mb
    worker.daemon_connected = req_data.daemon_connected
    worker.last_heartbeat_at = datetime.now(timezone.utc)
    if req_data.metadata_json:
        worker.metadata_json = req_data.metadata_json

    await db.commit()
    await db.refresh(worker)

    return LabWorkerResponse(
        id=worker.id,
        worker_id=worker.worker_id,
        hostname=worker.hostname,
        ip_address=worker.ip_address,
        status=worker.status,
        docker_version=worker.docker_version,
        daemon_connected=worker.daemon_connected,
        max_concurrent_sessions=worker.max_concurrent_sessions,
        current_sessions_count=worker.current_sessions_count,
        total_cpu_cores=worker.total_cpu_cores,
        total_memory_mb=worker.total_memory_mb,
        available_memory_mb=worker.available_memory_mb,
        last_heartbeat_at=worker.last_heartbeat_at,
        is_healthy=True,
    )


@admin_router.post("/lab-workers/jobs/provision", response_model=dict)
async def worker_accept_provision_job(
    payload: WorkerProvisionJobPayload,
    _auth: bool = Depends(verify_admin_or_worker_secret),
):
    """
    Dedicated worker endpoint: accepts ONLY validated internal provisioning jobs.
    Does NOT accept or execute arbitrary shell strings or unvalidated user input.
    """
    res = docker_client_wrapper.provision_and_start_container(
        session_id=str(payload.session_id),
        image=payload.image,
        network_name=f"pca-net-{str(payload.session_id)[:8]}",
        cpu_limit=payload.cpu_limit,
        memory_mb=payload.memory_mb,
        pids_limit=payload.pids_limit,
        read_only_rootfs=payload.read_only_rootfs,
        container_port=payload.container_port,
        environment=payload.environment,
    )
    return res


@admin_router.post("/lab-workers/jobs/teardown", response_model=dict)
async def worker_accept_teardown_job(
    payload: WorkerTeardownJobPayload,
    _auth: bool = Depends(verify_admin_or_worker_secret),
):
    """
    Dedicated worker endpoint: accepts ONLY validated internal teardown jobs.
    """
    if payload.docker_container_id:
        docker_client_wrapper.terminate_container(payload.docker_container_id, host_port=payload.port)
    if payload.docker_network_id:
        docker_client_wrapper.remove_network(payload.docker_network_id)
    return {"status": "terminated", "session_id": str(payload.session_id)}



@admin_router.get("/lab-sessions", response_model=List[SessionDetailResponse])
async def list_all_sessions_admin(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = Query(None),
    user_id: Optional[uuid.UUID] = Query(None),
    lab_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Admin endpoint to monitor all lab sessions across the entire platform."""
    sessions = await LabEngineRepository.list_all_sessions(
        db,
        skip=skip,
        limit=limit,
        status=status,
        user_id=user_id,
        lab_id=lab_id
    )
    return [_to_detail_response(s) for s in sessions]


@admin_router.post("/lab-sessions/{session_id}/terminate", response_model=SessionDetailResponse)
async def admin_terminate_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN))
):
    """Admin force-terminates any running session."""
    session = await DockerLabEngineService.terminate_session(db, current_user, session_id)
    return _to_detail_response(session)


@admin_router.post("/lab-sessions/sweep-expired", response_model=dict)
async def sweep_expired_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN))
):
    """Triggers cleanup sweep for expired sessions."""
    swept = await DockerCleaner.sweep_expired_sessions(db)
    return {"message": f"{swept} ta muddati o'tgan sessiya tozalandi", "swept_count": swept}
