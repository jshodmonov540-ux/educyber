from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
import uuid
from pydantic import BaseModel, Field, ConfigDict


class VMStartRequest(BaseModel):
    lab_id: Optional[uuid.UUID] = None
    profile_name: str = Field("small", description="Resource profile: small, medium, large")
    custom_timeout_minutes: Optional[int] = Field(60, ge=10, le=240, description="Session timeout in minutes")


class VMActionResponse(BaseModel):
    success: bool
    vm_id: uuid.UUID
    status: str
    message: str


class VMDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    lab_id: Optional[uuid.UUID] = None
    lab_session_id: Optional[uuid.UUID] = None
    vm_name: str
    provider_type: str
    provider_vm_id: Optional[str] = None
    node: str = "pve"
    resource_profile: str
    cpu_cores: int
    memory_mb: int
    disk_gb: int
    status: str
    ip_address: Optional[str] = None
    ssh_port: int = 22
    ssh_user: str = "student"
    is_ssh_ready: bool = False
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    expires_at: datetime
    time_remaining_seconds: int = 0
    terminated_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    connection_details: Dict[str, Any] = Field(default_factory=dict)
    is_simulated: bool = False
    execution_mode: str = "SIMULATION"
    created_at: datetime


class VMAccessTicketResponse(BaseModel):
    ticket: str
    websocket_url: str
    expires_at: datetime
    vm_id: uuid.UUID
    ssh_user: str
    ip_address: Optional[str] = None
    is_simulated: bool = False


class VMProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    cpu_cores: int
    memory_mb: int
    disk_gb: int
    max_vms_per_student: int
    is_active: bool


class VMProfileCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=50)
    description: str = Field(..., min_length=5, max_length=255)
    cpu_cores: int = Field(1, ge=1, le=8)
    memory_mb: int = Field(1024, ge=512, le=16384)
    disk_gb: int = Field(10, ge=5, le=100)
    max_vms_per_student: int = Field(2, ge=1, le=5)
    is_active: bool = True


class VMEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vm_id: uuid.UUID
    from_status: Optional[str] = None
    to_status: str
    event_type: str
    message: Optional[str] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class VMWorkerHeartbeatRequest(BaseModel):
    worker_id: str = Field(..., min_length=2, max_length=100)
    hostname: str = Field(..., min_length=1, max_length=255)
    ip_address: str = Field(..., min_length=3, max_length=64)
    provider_type: str = Field("simulation", max_length=50)
    status: str = Field("active", max_length=50)
    max_concurrent_vms: int = Field(10, ge=1, le=100)
    current_vms_count: int = Field(0, ge=0)
    total_cpu_cores: Optional[float] = None
    total_memory_mb: Optional[float] = None
    available_memory_mb: Optional[float] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class VMWorkerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: str
    hostname: str
    ip_address: str
    provider_type: str
    status: str
    max_concurrent_vms: int
    current_vms_count: int
    total_cpu_cores: Optional[float] = None
    total_memory_mb: Optional[float] = None
    available_memory_mb: Optional[float] = None
    last_heartbeat_at: datetime
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


# Worker Internal Job Schemas
class VMProvisionJobPayload(BaseModel):
    vm_id: uuid.UUID
    user_id: uuid.UUID
    vm_name: str
    profile_name: str
    cpu_cores: int
    memory_mb: int
    disk_gb: int
    provider_type: str
    node: str = "pve"
    template_id: Optional[str] = None
    ssh_user: str = "student"


class VMTeardownJobPayload(BaseModel):
    vm_id: uuid.UUID
    provider_vm_id: Optional[str] = None
    provider_type: str
    node: str = "pve"
    force: bool = True
