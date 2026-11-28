from typing import Optional, List
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api import deps
from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole
from backend.app.advanced_labs.service import AdvancedLabService
from backend.app.advanced_labs.security import RateLimiterUnavailableError
from backend.app.advanced_labs.schemas import (
    AdvancedLabSummaryResponse,
    AdvancedLabDetailResponse,
    AdvancedLabStartResponse,
    FlagSubmitRequest,
    FlagSubmitResponse,
    HintUnlockResponse,
    AdvancedLabResultResponse,
    AdvancedLabCreateRequest,
    AdvancedLabStatusPatchRequest,
    AdvancedLabUpdateRequest,
    StageCreateInput,
    StageUpdateRequest,
    StageReorderRequest,
    TaskCreateInput,
    TaskUpdateRequest,
    HintCreateInput,
    HintUpdateRequest,
)

router = APIRouter()
admin_router = APIRouter()


# ---------------------------------------------------------------------------
# Student & Catalog Endpoints
# ---------------------------------------------------------------------------

@router.get("", response_model=List[AdvancedLabSummaryResponse])
async def list_advanced_labs(
    category: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_optional_current_user),
):
    svc = AdvancedLabService(db)
    return await svc.list_labs(
        user=current_user,
        category=category,
        difficulty=difficulty,
        search=search,
        include_inactive=False,
    )


@router.get("/{slug_or_id}", response_model=AdvancedLabDetailResponse)
async def get_advanced_lab_detail(
    slug_or_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_optional_current_user),
):
    svc = AdvancedLabService(db)
    try:
        return await svc.get_lab_detail(slug_or_id, user=current_user, admin_preview=False)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{lab_id}/start", response_model=AdvancedLabStartResponse)
async def start_advanced_lab(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = AdvancedLabService(db)
    try:
        return await svc.start_or_resume_lab(lab_id, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@router.post("/{lab_id}/tasks/{task_id}/submit", response_model=FlagSubmitResponse)
async def submit_advanced_lab_flag(
    lab_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: FlagSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = AdvancedLabService(db)
    try:
        return await svc.submit_flag(lab_id, task_id, payload.flag, current_user)
    except RateLimiterUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except PermissionError as e:
        code = status.HTTP_429_TOO_MANY_REQUESTS if "rate limit" in str(e).lower() else status.HTTP_403_FORBIDDEN
        raise HTTPException(status_code=code, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{lab_id}/hints/{hint_id}/unlock", response_model=HintUnlockResponse)
async def unlock_advanced_lab_hint(
    lab_id: uuid.UUID,
    hint_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = AdvancedLabService(db)
    try:
        return await svc.unlock_hint(lab_id, hint_id, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{lab_id}/result", response_model=AdvancedLabResultResponse)
async def get_advanced_lab_result(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = AdvancedLabService(db)
    try:
        return await svc.get_lab_result(lab_id, current_user)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ---------------------------------------------------------------------------
# Admin & Instructor Management Endpoints
# ---------------------------------------------------------------------------

@admin_router.get("/advanced-labs", response_model=List[AdvancedLabSummaryResponse])
async def admin_list_advanced_labs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    return await svc.list_labs(user=current_user, include_inactive=True)


@admin_router.post("/advanced-labs", response_model=AdvancedLabDetailResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_advanced_lab(
    payload: AdvancedLabCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        lab = await svc.create_lab(payload, current_user)
        return await svc.get_lab_detail(str(lab.id), user=current_user, admin_preview=True)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.patch("/advanced-labs/{lab_id}/status")
async def admin_toggle_advanced_lab_status(
    lab_id: uuid.UUID,
    payload: AdvancedLabStatusPatchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        lab = await svc.set_lab_active_status(lab_id, payload.is_active)
        return {"id": str(lab.id), "is_active": lab.is_active}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@admin_router.get("/advanced-labs/{lab_id}/preview", response_model=AdvancedLabDetailResponse)
async def admin_preview_advanced_lab(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@admin_router.put("/advanced-labs/{lab_id}", response_model=AdvancedLabDetailResponse)
async def admin_update_advanced_lab(
    lab_id: uuid.UUID,
    payload: AdvancedLabUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.update_lab(lab_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.post("/advanced-labs/{lab_id}/stages", response_model=AdvancedLabDetailResponse, status_code=status.HTTP_201_CREATED)
async def admin_add_stage(
    lab_id: uuid.UUID,
    payload: StageCreateInput,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.add_stage(lab_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.put("/advanced-labs/{lab_id}/stages/reorder", response_model=AdvancedLabDetailResponse)
async def admin_reorder_stages(
    lab_id: uuid.UUID,
    payload: StageReorderRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.reorder_stages(lab_id, payload.stage_ids, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.put("/advanced-labs/{lab_id}/stages/{stage_id}", response_model=AdvancedLabDetailResponse)
async def admin_update_stage(
    lab_id: uuid.UUID,
    stage_id: uuid.UUID,
    payload: StageUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.update_stage(lab_id, stage_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.post("/advanced-labs/{lab_id}/stages/{stage_id}/tasks", response_model=AdvancedLabDetailResponse, status_code=status.HTTP_201_CREATED)
async def admin_add_task(
    lab_id: uuid.UUID,
    stage_id: uuid.UUID,
    payload: TaskCreateInput,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.add_task(lab_id, stage_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.put("/advanced-labs/{lab_id}/tasks/{task_id}", response_model=AdvancedLabDetailResponse)
async def admin_update_task(
    lab_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: TaskUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.update_task(lab_id, task_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.post("/advanced-labs/{lab_id}/tasks/{task_id}/hints", response_model=AdvancedLabDetailResponse, status_code=status.HTTP_201_CREATED)
async def admin_add_hint(
    lab_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: HintCreateInput,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.add_hint(lab_id, task_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.put("/advanced-labs/{lab_id}/hints/{hint_id}", response_model=AdvancedLabDetailResponse)
async def admin_update_hint(
    lab_id: uuid.UUID,
    hint_id: uuid.UUID,
    payload: HintUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    svc = AdvancedLabService(db)
    try:
        await svc.update_hint(lab_id, hint_id, payload, current_user)
        return await svc.get_lab_detail(str(lab_id), user=current_user, admin_preview=True)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
