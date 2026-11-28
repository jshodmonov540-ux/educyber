from datetime import datetime, timezone
from typing import Optional, List
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api import deps
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole
from backend.app.models.vm import VirtualMachine
from backend.app.vm_engine.service import VMLabEngineService
from backend.app.vm_engine.repository import VMRepository
from backend.app.vm_engine.cleaner import VMCleaner
from backend.app.vm_engine.ssh_gateway.ticket_manager import VMTicketManager
from backend.app.vm_engine.ssh_gateway.security import gateway_tracker
from backend.app.vm_engine.schemas import (
    VMStartRequest,
    VMActionResponse,
    VMDetailResponse,
    VMAccessTicketResponse,
    VMProfileResponse,
    VMProfileCreateRequest,
    VMWorkerHeartbeatRequest,
    VMWorkerResponse,
    VMEventResponse,
)

router = APIRouter()
admin_router = APIRouter()


async def verify_admin_or_worker_secret(
    x_worker_token: Optional[str] = Header(None, alias="X-Worker-Token"),
    current_user: Optional[User] = Depends(deps.get_optional_current_user),
) -> bool:
    """Enforces authentication for VM Worker operations: either Admin JWT or valid worker secret token."""
    if x_worker_token and x_worker_token == settings.VM_WORKER_SECRET:
        return True
    if current_user and current_user.role == UserRole.ADMIN:
        return True
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Avtorizatsiya rad etildi: VM Worker boshqaruviga faqat Admin yoki ruxsat etilgan Worker kira oladi."
    )


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _to_detail_response(vm: VirtualMachine) -> VMDetailResponse:
    now = datetime.now(timezone.utc)
    exp = ensure_utc(vm.expires_at) or now
    rem = int((exp - now).total_seconds()) if exp > now else 0
    return VMDetailResponse(
        id=vm.id,
        user_id=vm.user_id,
        lab_id=vm.lab_id,
        lab_session_id=vm.lab_session_id,
        vm_name=vm.vm_name,
        provider_type=vm.provider_type,
        provider_vm_id=vm.provider_vm_id,
        node=vm.node,
        resource_profile=vm.resource_profile,
        cpu_cores=vm.cpu_cores,
        memory_mb=vm.memory_mb,
        disk_gb=vm.disk_gb,
        status=vm.status,
        ip_address=vm.ip_address,
        ssh_port=vm.ssh_port,
        ssh_user=vm.ssh_user,
        is_ssh_ready=vm.is_ssh_ready,
        started_at=ensure_utc(vm.started_at),
        stopped_at=ensure_utc(vm.stopped_at),
        expires_at=exp,
        time_remaining_seconds=rem,
        terminated_at=ensure_utc(vm.terminated_at),
        failure_reason=vm.failure_reason,
        connection_details=vm.connection_details or {},
        is_simulated=vm.is_simulated,
        execution_mode=vm.execution_mode,
        created_at=ensure_utc(vm.created_at) or now,
    )


# ---------------------------------------------------------------------------
# Student & Lab VM Operations
# ---------------------------------------------------------------------------

@router.post("/labs/{lab_id}/vm-sessions", response_model=VMDetailResponse, status_code=status.HTTP_201_CREATED)
async def start_lab_vm_session(
    lab_id: uuid.UUID,
    req_data: Optional[VMStartRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Provisions and starts a dedicated VM for an assigned laboratory."""
    svc = VMLabEngineService(db)
    profile = req_data.profile_name if req_data else "small"
    timeout = req_data.custom_timeout_minutes if req_data and req_data.custom_timeout_minutes else 60

    try:
        vm = await svc.provision_vm(
            user=current_user,
            lab_id=lab_id,
            profile_name=profile,
            custom_timeout_minutes=timeout,
        )
        return _to_detail_response(vm)
    except (ValueError, PermissionError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@router.get("/vms/{vm_id}", response_model=VMDetailResponse)
async def get_vm_detail(
    vm_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Returns detailed status, metrics, and network info of a student's VM."""
    vm = await VMRepository.get_vm_by_id(db, vm_id)
    if not vm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Virtual Machine topilmadi.")

    if current_user.role != UserRole.ADMIN and vm.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ruxsat berilmagan.")

    return _to_detail_response(vm)


@router.post("/vms/{vm_id}/start", response_model=VMActionResponse)
async def start_vm(
    vm_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = VMLabEngineService(db)
    try:
        vm = await svc.start_vm(vm_id, current_user)
        return VMActionResponse(success=True, vm_id=vm.id, status=vm.status, message="VM ishga tushirildi.")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/vms/{vm_id}/stop", response_model=VMActionResponse)
async def stop_vm(
    vm_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = VMLabEngineService(db)
    try:
        vm = await svc.stop_vm(vm_id, current_user)
        return VMActionResponse(success=True, vm_id=vm.id, status=vm.status, message="VM to'xtatildi.")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/vms/{vm_id}/restart", response_model=VMActionResponse)
async def restart_vm(
    vm_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = VMLabEngineService(db)
    try:
        vm = await svc.restart_vm(vm_id, current_user)
        return VMActionResponse(success=True, vm_id=vm.id, status=vm.status, message="VM qayta yuklandi.")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/vms/{vm_id}/terminate", response_model=VMActionResponse)
async def terminate_vm(
    vm_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = VMLabEngineService(db)
    try:
        vm = await svc.terminate_vm(vm_id, current_user)
        return VMActionResponse(success=True, vm_id=vm.id, status=vm.status, message="VM butunlay yakunlandi.")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/vms/{vm_id}/ticket", response_model=VMAccessTicketResponse)
async def request_terminal_ticket(
    vm_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """
    Issues a secure, short-lived (120s), single-use connection ticket for browser WebSocket terminal.
    Rate-limited to prevent brute-force attempts; ticket is sent via first WS auth frame (not URL query string).
    """
    try:
        gateway_tracker.check_and_record_ticket_rate_limit(current_user.id)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(e))

    vm = await VMRepository.get_vm_by_id(db, vm_id)
    if not vm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Virtual Machine topilmadi.")

    try:
        raw_ticket, ticket_rec = await VMTicketManager.create_ticket(
            session=db,
            vm=vm,
            user_id=current_user.id,
        )
        ws_url = f"/api/v1/ws/vms/{vm.id}/terminal"
        return VMAccessTicketResponse(
            ticket=raw_ticket,
            websocket_url=ws_url,
            expires_at=ticket_rec.expires_at,
            vm_id=vm.id,
            ssh_user=vm.ssh_user,
            ip_address=vm.ip_address if not vm.is_simulated else None,
            is_simulated=vm.is_simulated,
        )
    except (ValueError, PermissionError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ---------------------------------------------------------------------------
# Administrator VM Management Endpoints (WebSocket Terminal is isolated in ssh_gateway)
# ---------------------------------------------------------------------------

@admin_router.get("/vms", response_model=List[VMDetailResponse])
async def admin_list_vms(
    status_filter: Optional[str] = Query(None, alias="status"),
    user_id: Optional[uuid.UUID] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    vms, _ = await VMRepository.list_vms_paginated(
        session=db,
        status=status_filter,
        user_id=user_id,
        skip=skip,
        limit=limit,
    )
    return [_to_detail_response(vm) for vm in vms]


@admin_router.get("/vms/workers", response_model=List[VMWorkerResponse])
async def admin_list_vm_workers(
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    workers = await VMRepository.list_workers(db)
    return [VMWorkerResponse.model_validate(w) for w in workers]


@admin_router.post("/vms/workers/heartbeat", response_model=VMWorkerResponse)
async def worker_heartbeat(
    payload: VMWorkerHeartbeatRequest,
    db: AsyncSession = Depends(get_db),
    authorized: bool = Depends(verify_admin_or_worker_secret),
):
    worker = await VMRepository.upsert_worker_heartbeat(
        session=db,
        worker_id=payload.worker_id,
        hostname=payload.hostname,
        ip_address=payload.ip_address,
        provider_type=payload.provider_type,
        status=payload.status,
        max_concurrent_vms=payload.max_concurrent_vms,
        current_vms_count=payload.current_vms_count,
        total_cpu_cores=payload.total_cpu_cores,
        total_memory_mb=payload.total_memory_mb,
        available_memory_mb=payload.available_memory_mb,
        metadata_json=payload.metadata_json,
    )
    return VMWorkerResponse.model_validate(worker)


@admin_router.post("/vms/cleaner/sweep")
async def trigger_cleaner_sweep(
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    result = await VMCleaner.sweep_expired_vms(db)
    return result


@admin_router.get("/vms/profiles", response_model=List[VMProfileResponse])
async def list_profiles(
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    profiles = await VMRepository.list_profiles(db)
    return [VMProfileResponse.model_validate(p) for p in profiles]
