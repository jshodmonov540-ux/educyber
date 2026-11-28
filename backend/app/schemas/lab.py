from datetime import datetime
import uuid
from typing import Optional, Literal, Any
from pydantic import BaseModel, Field
from backend.app.schemas.lab_config import CanonicalLabConfig


class LabSummary(BaseModel):
    id: uuid.UUID
    title: str
    slug: str
    description: str
    lab_type: str
    difficulty: str
    category: str
    estimated_time_minutes: int
    points: int
    is_published: bool
    status: str
    is_archived: bool
    version: int
    created_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LabDetail(LabSummary):
    config: dict[str, Any]
    can_edit: bool = False


class LabCreateRequest(BaseModel):
    config: dict[str, Any]


class LabUpdateRequest(BaseModel):
    config: dict[str, Any]
    changelog: Optional[str] = None


class LabValidateRequest(BaseModel):
    raw_content: Optional[str] = None
    format: Literal["yaml", "json"] = "yaml"
    config: Optional[dict[str, Any]] = None


class LabValidateResponse(BaseModel):
    is_valid: bool
    errors: list[str] = Field(default_factory=list)
    canonical_config: Optional[dict[str, Any]] = None


class LabImportRequest(BaseModel):
    content: str
    format: Literal["yaml", "json"] = "yaml"


class LabExportResponse(BaseModel):
    format: str
    content: str


# -------------------------------------------------------------
# Template Schemas
# -------------------------------------------------------------
class LabTemplateSummary(BaseModel):
    id: uuid.UUID
    title: str
    slug: str
    description: str
    lab_type: str
    difficulty: str
    category: str
    is_system: bool
    created_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LabTemplateDetail(LabTemplateSummary):
    config: dict[str, Any]


class LabTemplateCreateRequest(BaseModel):
    title: str
    slug: str
    description: str
    lab_type: str
    difficulty: str = "easy"
    category: str = "general"
    config: dict[str, Any]
    is_system: bool = False


class LabCreateFromTemplateRequest(BaseModel):
    title: str
    slug: str


# -------------------------------------------------------------
# Version & Audit Log Schemas
# -------------------------------------------------------------
class LabVersionSummary(BaseModel):
    id: uuid.UUID
    lab_id: uuid.UUID
    version: int
    title: str
    changelog: Optional[str]
    created_by: Optional[uuid.UUID]
    created_at: datetime

    model_config = {"from_attributes": True}


class LabVersionDetail(LabVersionSummary):
    config: dict[str, Any]


class LabAuditLogSummary(BaseModel):
    id: uuid.UUID
    lab_id: uuid.UUID
    user_id: Optional[uuid.UUID]
    action: str
    details: Optional[dict[str, Any]]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
