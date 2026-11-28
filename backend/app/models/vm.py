import enum
from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import String, Text, Integer, Float, Boolean, DateTime, ForeignKey, JSON, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import TimeStampedUUIDModel


class VMStatus(str, enum.Enum):
    PENDING = "pending"
    PROVISIONING = "provisioning"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    RESTARTING = "restarting"
    FAILED = "failed"
    EXPIRED = "expired"
    TERMINATING = "terminating"
    TERMINATED = "terminated"


class VMProviderType(str, enum.Enum):
    PROXMOX = "proxmox"
    KVM = "kvm"
    SIMULATION = "simulation"


class VMExecutionMode(str, enum.Enum):
    REAL_VM = "REAL_VM"
    SIMULATION = "SIMULATION"
    VM_UNAVAILABLE = "VM_UNAVAILABLE"


class VMResourceProfile(TimeStampedUUIDModel):
    __tablename__ = "vm_resource_profiles"

    name: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    cpu_cores: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    memory_mb: Mapped[int] = mapped_column(Integer, default=1024, nullable=False)
    disk_gb: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_vms_per_student: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    vms: Mapped[list["VirtualMachine"]] = relationship("VirtualMachine", back_populates="profile")


class VirtualMachine(TimeStampedUUIDModel):
    __tablename__ = "virtual_machines"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    lab_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("lab_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    lab_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("labs.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    resource_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("vm_resource_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    vm_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    provider_type: Mapped[str] = mapped_column(
        String(50),
        default=VMProviderType.SIMULATION.value,
        nullable=False,
        index=True
    )
    provider_vm_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    node: Mapped[str] = mapped_column(String(100), default="pve", nullable=False)
    resource_profile: Mapped[str] = mapped_column(String(50), default="small", nullable=False)
    cpu_cores: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    memory_mb: Mapped[int] = mapped_column(Integer, default=1024, nullable=False)
    disk_gb: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    status: Mapped[str] = mapped_column(
        String(50),
        default=VMStatus.PENDING.value,
        nullable=False,
        index=True
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ssh_port: Mapped[int] = mapped_column(Integer, default=22, nullable=False)
    ssh_user: Mapped[str] = mapped_column(String(64), default="student", nullable=False)
    is_ssh_ready: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    terminated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    connection_details: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    execution_mode: Mapped[str] = mapped_column(
        String(50),
        default=VMExecutionMode.SIMULATION.value,
        nullable=False
    )

    # Relationships
    user: Mapped["backend.app.models.user.User"] = relationship("User", foreign_keys=[user_id])  # noqa: F821
    lab_session: Mapped[Optional["backend.app.models.lab.LabSession"]] = relationship("LabSession", foreign_keys=[lab_session_id])  # noqa: F821
    profile: Mapped[Optional["VMResourceProfile"]] = relationship("VMResourceProfile", back_populates="vms")
    tickets: Mapped[list["VMAccessTicket"]] = relationship(
        "VMAccessTicket",
        back_populates="vm",
        cascade="all, delete-orphan",
        order_by="desc(VMAccessTicket.created_at)"
    )
    events: Mapped[list["VMEvent"]] = relationship(
        "VMEvent",
        back_populates="vm",
        cascade="all, delete-orphan",
        order_by="desc(VMEvent.created_at)"
    )


class VMWorker(TimeStampedUUIDModel):
    __tablename__ = "vm_workers"

    worker_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(50), default="simulation", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", index=True, nullable=False)
    max_concurrent_vms: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    current_vms_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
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


class VMAccessTicket(TimeStampedUUIDModel):
    __tablename__ = "vm_access_tickets"

    vm_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("virtual_machines.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    ticket_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)

    vm: Mapped["VirtualMachine"] = relationship("VirtualMachine", back_populates="tickets")
    user: Mapped["backend.app.models.user.User"] = relationship("User", foreign_keys=[user_id])  # noqa: F821


class VMEvent(TimeStampedUUIDModel):
    __tablename__ = "vm_events"

    vm_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("virtual_machines.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    to_status: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)

    vm: Mapped["VirtualMachine"] = relationship("VirtualMachine", back_populates="events")
