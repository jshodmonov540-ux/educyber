from datetime import datetime, timezone
from typing import Optional, Any
import uuid
from pydantic import BaseModel, Field, ConfigDict


class LabEngineSessionStatus(str):
    PENDING = "pending"
    PROVISIONING = "provisioning"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    FAILED = "failed"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class DockerExecutionMode(str):
    REAL_DOCKER = "REAL_DOCKER"
    SIMULATION = "SIMULATION"
    DOCKER_UNAVAILABLE = "DOCKER_UNAVAILABLE"


class SessionStartRequest(BaseModel):
    lab_id: Optional[uuid.UUID] = None
    custom_timeout_minutes: Optional[int] = Field(None, ge=10, le=240)


class SessionExtendRequest(BaseModel):
    minutes: int = Field(30, ge=5, le=120, description="Qo'shimcha vaqt (daqiqalarda)")


class SessionFlagVerifyRequest(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=100)
    flag: str = Field(..., min_length=1, max_length=500)


class SessionFlagVerifyResponse(BaseModel):
    correct: bool
    points_awarded: int = 0
    message: str
    task_id: str


class SessionDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lab_id: uuid.UUID
    user_id: uuid.UUID
    lab_title: str = ""
    lab_slug: str = ""
    lab_version: int = 1
    status: str
    worker_id: Optional[str] = None
    ip_address: Optional[str] = None
    port: Optional[int] = None
    connection_details: dict = Field(default_factory=dict)
    access_token: Optional[str] = None
    access_url: Optional[str] = None
    expires_at: datetime
    time_remaining_seconds: int = 0
    cpu_usage_percent: Optional[float] = None
    memory_usage_mb: Optional[float] = None
    storage_usage_mb: Optional[float] = None
    execution_mode: str = "REAL_DOCKER"
    is_simulated: bool = False
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    created_at: datetime


class SessionEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    from_status: Optional[str] = None
    to_status: str
    event_type: str
    message: Optional[str] = None
    metadata_json: dict = Field(default_factory=dict)
    created_at: datetime


class SessionAccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_at: datetime
    access_url: str
    session_id: uuid.UUID


class LabWorkerHeartbeatRequest(BaseModel):
    worker_id: str = Field(..., min_length=2, max_length=100)
    hostname: str = Field(..., min_length=1, max_length=255)
    ip_address: str = Field(..., min_length=3, max_length=64)
    status: str = Field("active", max_length=50)
    docker_version: Optional[str] = None
    daemon_connected: bool = True
    max_concurrent_sessions: int = Field(10, ge=1, le=200)
    current_sessions_count: int = Field(0, ge=0)
    total_cpu_cores: Optional[float] = None
    total_memory_mb: Optional[float] = None
    available_memory_mb: Optional[float] = None
    metadata_json: Optional[dict] = Field(default_factory=dict)


class LabWorkerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: str
    hostname: str
    ip_address: str
    status: str
    docker_version: Optional[str] = None
    daemon_connected: bool
    max_concurrent_sessions: int
    current_sessions_count: int
    total_cpu_cores: Optional[float] = None
    total_memory_mb: Optional[float] = None
    available_memory_mb: Optional[float] = None
    last_heartbeat_at: datetime
    is_healthy: bool = True


class LabEngineHealthResponse(BaseModel):
    status: str
    daemon_connected: bool
    docker_version: Optional[str] = None
    active_workers_count: int
    active_sessions_count: int
    total_capacity: int
    used_capacity: int
    execution_mode: str = "REAL_DOCKER"
    simulation_mode: bool
    is_simulated: bool = False
    message: str


class WorkerProvisionJobPayload(BaseModel):
    """Strictly typed payload for internal worker container provisioning jobs."""
    session_id: uuid.UUID
    image: str = Field(..., max_length=255)
    cpu_limit: float = Field(1.0, ge=0.1, le=4.0)
    memory_mb: int = Field(512, ge=128, le=4096)
    pids_limit: int = Field(100, ge=20, le=500)
    read_only_rootfs: bool = False
    container_port: int = Field(80, ge=1, le=65535)
    environment: dict[str, str] = Field(default_factory=dict)


class WorkerTeardownJobPayload(BaseModel):
    """Strictly typed payload for internal worker container termination jobs."""
    session_id: uuid.UUID
    docker_container_id: Optional[str] = None
    docker_network_id: Optional[str] = None
    port: Optional[int] = None

