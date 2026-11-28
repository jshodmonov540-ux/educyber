import enum
from datetime import datetime, timezone
import uuid
from typing import Optional
from sqlalchemy import String, Text, Integer, Float, Boolean, DateTime, ForeignKey, JSON, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import TimeStampedUUIDModel


class LabType(str, enum.Enum):
    FILE_BASED = "file_based"
    DOCKER = "docker"
    VM = "vm"
    WEB = "web"
    NETWORK = "network"
    CTF = "ctf"


class LabDifficulty(str, enum.Enum):
    BEGINNER = "beginner"
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    INSANE = "insane"


class LabStatus(str, enum.Enum):
    DRAFT = "draft"
    VALIDATED = "validated"
    PUBLISHED = "published"
    UNPUBLISHED = "unpublished"
    ARCHIVED = "archived"


class LabSessionStatus(str, enum.Enum):
    PENDING = "pending"
    PROVISIONING = "provisioning"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    FAILED = "failed"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class Lab(TimeStampedUUIDModel):
    __tablename__ = "labs"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lab_type: Mapped[str] = mapped_column(String(50), default=LabType.FILE_BASED.value, nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(50), default=LabDifficulty.EASY.value, nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False, index=True)
    estimated_time_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default=LabStatus.DRAFT.value, nullable=False, index=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    # Relationships
    sessions: Mapped[list["LabSession"]] = relationship(
        "LabSession",
        back_populates="lab",
        cascade="all, delete-orphan"
    )
    versions: Mapped[list["LabVersion"]] = relationship(
        "LabVersion",
        back_populates="lab",
        cascade="all, delete-orphan",
        order_by="desc(LabVersion.version)"
    )
    audit_logs: Mapped[list["LabAuditLog"]] = relationship(
        "LabAuditLog",
        back_populates="lab",
        cascade="all, delete-orphan",
        order_by="desc(LabAuditLog.created_at)"
    )
    author: Mapped[Optional["backend.app.models.user.User"]] = relationship(  # noqa: F821
        "User",
        foreign_keys=[created_by]
    )


class LabTemplate(TimeStampedUUIDModel):
    __tablename__ = "lab_templates"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lab_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(50), default=LabDifficulty.EASY.value, nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False, index=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    author: Mapped[Optional["backend.app.models.user.User"]] = relationship(  # noqa: F821
        "User",
        foreign_keys=[created_by]
    )


class LabVersion(TimeStampedUUIDModel):
    __tablename__ = "lab_versions"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("labs.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    changelog: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    lab: Mapped["Lab"] = relationship("Lab", back_populates="versions")
    author: Mapped[Optional["backend.app.models.user.User"]] = relationship(  # noqa: F821
        "User",
        foreign_keys=[created_by]
    )


class LabAuditLog(TimeStampedUUIDModel):
    __tablename__ = "lab_audit_logs"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("labs.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    details: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)

    lab: Mapped["Lab"] = relationship("Lab", back_populates="audit_logs")
    user: Mapped[Optional["backend.app.models.user.User"]] = relationship(  # noqa: F821
        "User",
        foreign_keys=[user_id]
    )


class LabSession(TimeStampedUUIDModel):
    __tablename__ = "lab_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    lab_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("labs.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    lab_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50),
        default=LabSessionStatus.PENDING.value,
        index=True,
        nullable=False
    )
    container_or_vm_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    docker_container_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    docker_network_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    connection_details: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    configuration_snapshot: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    access_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    access_url: Mapped[str | None] = mapped_column(String(255), nullable=True)

    cpu_usage_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    memory_usage_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    storage_usage_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    lab: Mapped["Lab"] = relationship("Lab", back_populates="sessions")
    events: Mapped[list["LabSessionEvent"]] = relationship(
        "LabSessionEvent",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="desc(LabSessionEvent.created_at)"
    )


class LabSessionEvent(TimeStampedUUIDModel):
    __tablename__ = "lab_session_events"

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("lab_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    to_status: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)

    session: Mapped["LabSession"] = relationship("LabSession", back_populates="events")


class LabWorker(TimeStampedUUIDModel):
    __tablename__ = "lab_workers"

    worker_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", index=True, nullable=False)
    docker_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    daemon_connected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    max_concurrent_sessions: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    current_sessions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_cpu_cores: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_memory_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    available_memory_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    metadata_json: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
