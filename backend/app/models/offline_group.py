from datetime import datetime, timezone
import uuid
from sqlalchemy import String, Text, Boolean, DateTime, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import TimeStampedUUIDModel


class OfflineGroup(TimeStampedUUIDModel):
    __tablename__ = "offline_groups"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    instructor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    schedule_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    course = relationship("Course", back_populates="offline_groups")
    instructor = relationship("User", foreign_keys=[instructor_id])
    students: Mapped[list["OfflineStudent"]] = relationship(
        "OfflineStudent",
        back_populates="group",
        cascade="all, delete-orphan"
    )


class OfflineStudent(TimeStampedUUIDModel):
    __tablename__ = "offline_students"
    __table_args__ = (
        UniqueConstraint("group_id", "user_id", name="uq_group_user_offline"),
    )

    group_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("offline_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    group: Mapped["OfflineGroup"] = relationship("OfflineGroup", back_populates="students")
    user = relationship("User", foreign_keys=[user_id])
