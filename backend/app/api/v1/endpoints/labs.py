import json
import uuid
from typing import Optional, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api import deps
from backend.app.core.database import get_db
from backend.app.models.lab import Lab, LabStatus, LabTemplate, LabVersion, LabAuditLog
from backend.app.models.user import User, UserRole
from backend.app.repositories.lab_repo import LabRepository
from backend.app.schemas.lab import (
    LabSummary,
    LabDetail,
    LabCreateRequest,
    LabUpdateRequest,
    LabValidateRequest,
    LabValidateResponse,
    LabImportRequest,
    LabExportResponse,
    LabTemplateSummary,
    LabTemplateDetail,
    LabTemplateCreateRequest,
    LabCreateFromTemplateRequest,
    LabVersionSummary,
    LabVersionDetail,
    LabAuditLogSummary,
)
from backend.app.services.lab_service import LabService

router = APIRouter()


# -------------------------------------------------------------
# Public & Student Catalog Endpoints
# -------------------------------------------------------------
@router.get("", response_model=list[LabSummary])
async def list_published_labs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    lab_type: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Returns published, non-archived labs for students and public catalog."""
    labs = await LabRepository.list_labs(
        db,
        skip=skip,
        limit=limit,
        lab_type=lab_type,
        difficulty=difficulty,
        category=category,
        search=search,
        status=LabStatus.PUBLISHED.value,
        is_published=True,
        is_archived=False
    )
    return labs


@router.get("/detail/{slug_or_id}", response_model=LabDetail)
async def get_lab_detail(
    slug_or_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_optional_current_user)
):
    """
    Returns lab detail by slug or UUID.
    Hides drafts from unauthorized students/guests (returns 404).
    Masks plaintext flags for students and guests.
    """
    lab: Optional[Lab] = None
    try:
        lab_uuid = uuid.UUID(slug_or_id)
        lab = await LabRepository.get_by_id(db, lab_uuid)
    except ValueError:
        lab = await LabRepository.get_by_slug(db, slug_or_id)

    if not lab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

    is_admin = current_user and current_user.role == UserRole.ADMIN
    is_owner = current_user and current_user.role == UserRole.INSTRUCTOR and lab.created_by == current_user.id
    can_manage = is_admin or is_owner

    if not lab.is_published or lab.is_archived:
        if not can_manage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

    safe_config = LabService.mask_secrets(lab.config, reveal_flags=can_manage)

    return LabDetail(
        id=lab.id,
        title=lab.title,
        slug=lab.slug,
        description=lab.description,
        lab_type=lab.lab_type,
        difficulty=lab.difficulty,
        category=lab.category,
        estimated_time_minutes=lab.estimated_time_minutes,
        points=lab.points,
        is_published=lab.is_published,
        status=lab.status,
        is_archived=lab.is_archived,
        version=lab.version,
        created_by=lab.created_by,
        created_at=lab.created_at,
        updated_at=lab.updated_at,
        config=safe_config,
        can_edit=bool(can_manage)
    )


# -------------------------------------------------------------
# Admin & Instructor Authoring Endpoints
# -------------------------------------------------------------
@router.get("/manage/all", response_model=list[LabSummary])
async def list_managed_labs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    lab_type: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    is_archived: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    instructor_only: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Lists labs for management. Instructors only see their own labs."""
    created_by_filter = current_user.id if (current_user.role == UserRole.INSTRUCTOR or instructor_only) else None
    labs = await LabRepository.list_labs(
        db,
        skip=skip,
        limit=limit,
        lab_type=lab_type,
        difficulty=difficulty,
        category=category,
        status=status,
        is_archived=is_archived,
        search=search,
        created_by=created_by_filter
    )
    return labs


@router.post("", response_model=LabDetail, status_code=status.HTTP_201_CREATED)
async def create_lab(
    request_data: LabCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Creates a new laboratory from canonical config."""
    client_ip = request.client.host if request.client else None
    lab = await LabService.create_lab(db, request_data.config, current_user, ip_address=client_ip)
    return LabDetail(
        id=lab.id,
        title=lab.title,
        slug=lab.slug,
        description=lab.description,
        lab_type=lab.lab_type,
        difficulty=lab.difficulty,
        category=lab.category,
        estimated_time_minutes=lab.estimated_time_minutes,
        points=lab.points,
        is_published=lab.is_published,
        status=lab.status,
        is_archived=lab.is_archived,
        version=lab.version,
        created_by=lab.created_by,
        created_at=lab.created_at,
        updated_at=lab.updated_at,
        config=lab.config,
        can_edit=True
    )


@router.put("/{lab_id}", response_model=LabDetail)
async def update_lab(
    lab_id: uuid.UUID,
    request_data: LabUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Updates an existing laboratory."""
    client_ip = request.client.host if request.client else None
    lab = await LabService.update_lab(
        db,
        lab_id,
        request_data.config,
        current_user,
        changelog=request_data.changelog,
        ip_address=client_ip
    )
    return LabDetail(
        id=lab.id,
        title=lab.title,
        slug=lab.slug,
        description=lab.description,
        lab_type=lab.lab_type,
        difficulty=lab.difficulty,
        category=lab.category,
        estimated_time_minutes=lab.estimated_time_minutes,
        points=lab.points,
        is_published=lab.is_published,
        status=lab.status,
        is_archived=lab.is_archived,
        version=lab.version,
        created_by=lab.created_by,
        created_at=lab.created_at,
        updated_at=lab.updated_at,
        config=lab.config,
        can_edit=True
    )


@router.post("/{lab_id}/publish", response_model=LabSummary)
async def publish_lab(
    lab_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    client_ip = request.client.host if request.client else None
    return await LabService.publish_lab(db, lab_id, current_user, ip_address=client_ip)


@router.post("/{lab_id}/unpublish", response_model=LabSummary)
async def unpublish_lab(
    lab_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    client_ip = request.client.host if request.client else None
    return await LabService.unpublish_lab(db, lab_id, current_user, ip_address=client_ip)


@router.post("/{lab_id}/archive", response_model=LabSummary)
async def archive_lab(
    lab_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    client_ip = request.client.host if request.client else None
    return await LabService.archive_lab(db, lab_id, current_user, ip_address=client_ip)


@router.delete("/{lab_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lab(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    lab = await LabRepository.get_by_id(db, lab_id)
    if not lab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

    LabService._verify_lab_ownership_or_admin(lab, current_user)
    if lab.is_published:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="E'lon qilingan laboratoriyani o'chirib bo'lmaydi. Avval uni arxivlang yoki nashrdan oling"
        )
    if await LabRepository.has_sessions(db, lab_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ushbu laboratoriyada o'quvchilar sessiyalari mavjud bo'lgani sababli uni o'chirib bo'lmaydi. Uni arxivlang"
        )

    await LabRepository.delete_lab(db, lab)
    return None


# -------------------------------------------------------------
# Validation & Import/Export
# -------------------------------------------------------------
@router.post("/validate", response_model=LabValidateResponse)
async def validate_lab_configuration(
    request_data: LabValidateRequest,
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Validates raw YAML/JSON or dictionary config against Canonical Schema."""
    raw_dict = request_data.config
    if request_data.raw_content:
        try:
            if request_data.format == "yaml":
                raw_dict = LabService.parse_yaml_safely(request_data.raw_content)
            else:
                raw_dict = json.loads(request_data.raw_content)
        except Exception as e:
            return LabValidateResponse(is_valid=False, errors=[str(e)])

    if not raw_dict or not isinstance(raw_dict, dict):
        return LabValidateResponse(is_valid=False, errors=["Bo'sh yoki noto'g'ri konfiguratsiya"])

    is_valid, validated_obj, errors = LabService.validate_canonical_config(raw_dict)
    canonical = validated_obj.model_dump() if validated_obj else None
    return LabValidateResponse(is_valid=is_valid, errors=errors, canonical_config=canonical)


@router.post("/import", response_model=LabValidateResponse)
async def import_lab_configuration(
    request_data: LabImportRequest,
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Imports raw YAML/JSON, safely parses it, and validates it."""
    try:
        if request_data.format == "yaml":
            raw_dict = LabService.parse_yaml_safely(request_data.content)
        else:
            raw_dict = json.loads(request_data.content)
    except Exception as e:
        return LabValidateResponse(is_valid=False, errors=[str(e)])

    is_valid, validated_obj, errors = LabService.validate_canonical_config(raw_dict)
    return LabValidateResponse(
        is_valid=is_valid,
        errors=errors,
        canonical_config=validated_obj.model_dump() if validated_obj else None
    )


@router.get("/{lab_id}/export", response_model=LabExportResponse)
async def export_lab_configuration(
    lab_id: uuid.UUID,
    format: Literal["yaml", "json"] = Query("yaml"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    """Exports lab configuration in YAML or JSON."""
    lab = await LabRepository.get_by_id(db, lab_id)
    if not lab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

    LabService._verify_lab_ownership_or_admin(lab, current_user)
    if format == "yaml":
        content = LabService.dump_yaml_clean(lab.config)
    else:
        content = json.dumps(lab.config, indent=2, ensure_ascii=False)

    return LabExportResponse(format=format, content=content)


# -------------------------------------------------------------
# Versions & Audit Logs
# -------------------------------------------------------------
@router.get("/{lab_id}/versions", response_model=list[LabVersionSummary])
async def list_lab_versions(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    lab = await LabRepository.get_by_id(db, lab_id)
    if not lab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")
    LabService._verify_lab_ownership_or_admin(lab, current_user)
    return await LabRepository.list_versions(db, lab_id)


@router.get("/{lab_id}/versions/{version_num}", response_model=LabVersionDetail)
async def get_lab_version(
    lab_id: uuid.UUID,
    version_num: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    lab = await LabRepository.get_by_id(db, lab_id)
    if not lab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")
    LabService._verify_lab_ownership_or_admin(lab, current_user)
    ver = await LabRepository.get_version(db, lab_id, version_num)
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Versiya topilmadi")
    is_admin = current_user.role == UserRole.ADMIN
    is_owner = current_user.role == UserRole.INSTRUCTOR and lab.created_by == current_user.id
    can_manage = is_admin or is_owner
    safe_config = LabService.mask_secrets(ver.config, reveal_flags=can_manage, mask_hash=not can_manage)
    return LabVersionDetail(
        id=ver.id,
        lab_id=ver.lab_id,
        version=ver.version,
        title=ver.title,
        config=safe_config,
        changelog=ver.changelog,
        created_by=ver.created_by,
        created_at=ver.created_at,
    )


@router.get("/{lab_id}/audit-logs", response_model=list[LabAuditLogSummary])
async def list_lab_audit_logs(
    lab_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    lab = await LabRepository.get_by_id(db, lab_id)
    if not lab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")
    LabService._verify_lab_ownership_or_admin(lab, current_user)
    return await LabRepository.list_audit_logs(db, lab_id)


# -------------------------------------------------------------
# Templates
# -------------------------------------------------------------
@router.get("/templates/all", response_model=list[LabTemplateSummary])
async def list_templates(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    lab_type: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    # Ensure system templates are seeded
    await LabService.seed_system_templates(db)
    return await LabRepository.list_templates(
        db, skip=skip, limit=limit, lab_type=lab_type, category=category, search=search
    )


@router.get("/templates/{template_id}", response_model=LabTemplateDetail)
async def get_template_detail(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    template = await LabRepository.get_template_by_id(db, template_id)
    if not template:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shablon topilmadi")
    return template


@router.post("/templates", response_model=LabTemplateDetail, status_code=status.HTTP_201_CREATED)
async def create_custom_template(
    request_data: LabTemplateCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    # Validate canonical config
    is_valid, validated_obj, errors = LabService.validate_canonical_config(request_data.config)
    if not is_valid or not validated_obj:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Shablon konfiguratsiyasida xatolik: {'; '.join(errors)}"
        )

    existing = await LabRepository.get_template_by_slug(db, request_data.slug)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Bunday slug bilan shablon mavjud")

    template = LabTemplate(
        title=request_data.title,
        slug=request_data.slug,
        description=request_data.description,
        lab_type=request_data.lab_type,
        difficulty=request_data.difficulty,
        category=request_data.category,
        config=validated_obj.model_dump(),
        is_system=bool(request_data.is_system and current_user.role == UserRole.ADMIN),
        created_by=current_user.id
    )
    return await LabRepository.create_template(db, template)


@router.post("/templates/{template_id}/instantiate", response_model=LabDetail, status_code=status.HTTP_201_CREATED)
async def instantiate_lab_from_template(
    template_id: uuid.UUID,
    request_data: LabCreateFromTemplateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.require_role(UserRole.ADMIN, UserRole.INSTRUCTOR))
):
    client_ip = request.client.host if request.client else None
    lab = await LabService.create_lab_from_template(
        db,
        template_id,
        new_title=request_data.title,
        new_slug=request_data.slug,
        user=current_user,
        ip_address=client_ip
    )
    return LabDetail(
        id=lab.id,
        title=lab.title,
        slug=lab.slug,
        description=lab.description,
        lab_type=lab.lab_type,
        difficulty=lab.difficulty,
        category=lab.category,
        estimated_time_minutes=lab.estimated_time_minutes,
        points=lab.points,
        is_published=lab.is_published,
        status=lab.status,
        is_archived=lab.is_archived,
        version=lab.version,
        created_by=lab.created_by,
        created_at=lab.created_at,
        updated_at=lab.updated_at,
        config=lab.config,
        can_edit=True
    )
