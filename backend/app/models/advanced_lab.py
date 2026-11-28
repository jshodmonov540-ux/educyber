import enum
from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import (
    String,
    Text,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Uuid,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import TimeStampedUUIDModel


class AdvancedLabCategory(str, enum.Enum):
    NETWORK_SECURITY = "network_security"
    WEB_SECURITY = "web_security"
    LINUX_SECURITY = "linux_security"
    DIGITAL_FORENSICS = "digital_forensics"
    OSINT = "osint"
    ACTIVE_DIRECTORY = "active_directory"


class AdvancedLabEnvType(str, enum.Enum):
    DOCKER = "docker"
    VM = "vm"
    FILE_BASED = "file_based"
    UNAVAILABLE = "unavailable"


class AdvancedLab(TimeStampedUUIDModel):
    __tablename__ = "advanced_labs"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    scenario: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(50), default="medium", nullable=False, index=True)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    learning_objectives: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    prerequisites: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    environment_type: Mapped[str] = mapped_column(
        String(50), default=AdvancedLabEnvType.DOCKER.value, nullable=False
    )
    linked_lab_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("labs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    max_score: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    completion_bonus: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    max_flag_attempts_per_task: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    incorrect_attempt_penalty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    stages: Mapped[list["AdvancedLabStage"]] = relationship(
        "AdvancedLabStage",
        back_populates="lab",
        cascade="all, delete-orphan",
        order_by="AdvancedLabStage.order_index",
    )


class AdvancedLabStage(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_stages"
    __table_args__ = (
        UniqueConstraint("lab_id", "order_index", name="uq_adv_lab_stage_order"),
    )

    lab_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_labs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    stage_completion_bonus: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    requires_previous_stage: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    lab: Mapped["AdvancedLab"] = relationship("AdvancedLab", back_populates="stages")
    tasks: Mapped[list["AdvancedLabTask"]] = relationship(
        "AdvancedLabTask",
        back_populates="stage",
        cascade="all, delete-orphan",
        order_by="AdvancedLabTask.order_index",
    )


class AdvancedLabTask(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_tasks"

    stage_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_stages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    flag_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    case_insensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    flag_format_hint: Mapped[str] = mapped_column(String(64), default="PCA{...}", nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    stage: Mapped["AdvancedLabStage"] = relationship("AdvancedLabStage", back_populates="tasks")
    hints: Mapped[list["AdvancedLabHint"]] = relationship(
        "AdvancedLabHint",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="AdvancedLabHint.order_index",
    )


class AdvancedLabHint(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_hints"

    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    point_penalty: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    requires_previous_hint: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    task: Mapped["AdvancedLabTask"] = relationship("AdvancedLabTask", back_populates="hints")


class AdvancedLabProgress(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "lab_id", name="uq_adv_lab_user_progress"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lab_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_labs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lab_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("lab_sessions.id", ondelete="SET NULL"), nullable=True
    )
    vm_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("virtual_machines.id", ondelete="SET NULL"), nullable=True
    )
    current_stage_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="in_progress", nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdvancedLabAttempt(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_attempts"

    progress_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_progress.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitted_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AdvancedLabHintUnlock(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_hint_unlocks"
    __table_args__ = (
        UniqueConstraint("user_id", "hint_id", name="uq_adv_lab_user_hint"),
    )

    progress_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_progress.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hint_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_hints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    penalty_applied: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AdvancedLabTaskCompletion(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_task_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "task_id", name="uq_adv_lab_user_task_completion"),
    )

    progress_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_progress.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    points_awarded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AdvancedLabStageCompletion(TimeStampedUUIDModel):
    __tablename__ = "advanced_lab_stage_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "stage_id", name="uq_adv_lab_user_stage_completion"),
    )

    progress_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_progress.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("advanced_lab_stages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bonus_awarded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
