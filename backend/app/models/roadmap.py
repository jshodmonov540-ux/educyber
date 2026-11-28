import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Text,
    Integer,
    Boolean,
    ForeignKey,
    UniqueConstraint,
    Uuid,
    JSON,
    DateTime,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import TimeStampedUUIDModel


class Roadmap(TimeStampedUUIDModel):
    __tablename__ = "roadmaps"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    icon: Mapped[str | None] = mapped_column(String(100), default="Shield", nullable=True)
    category: Mapped[str] = mapped_column(String(100), default="SOC Analyst", index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(50), default="beginner", nullable=False)
    estimated_hours: Mapped[int] = mapped_column(Integer, default=40, nullable=False)
    required_knowledge: Mapped[str | None] = mapped_column(Text, nullable=True)
    learning_objectives: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    skills_to_acquire: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    stages: Mapped[list["RoadmapStage"]] = relationship(
        "RoadmapStage",
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="RoadmapStage.order_index",
    )
    enrollments: Mapped[list["UserRoadmapEnrollment"]] = relationship(
        "UserRoadmapEnrollment",
        back_populates="roadmap",
        cascade="all, delete-orphan",
    )


class RoadmapStage(TimeStampedUUIDModel):
    __tablename__ = "roadmap_stages"

    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmaps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    roadmap: Mapped["Roadmap"] = relationship("Roadmap", back_populates="stages")
    topics: Mapped[list["RoadmapTopic"]] = relationship(
        "RoadmapTopic",
        back_populates="stage",
        cascade="all, delete-orphan",
        order_by="RoadmapTopic.order_index",
    )


class RoadmapTopic(TimeStampedUUIDModel):
    __tablename__ = "roadmap_topics"
    __table_args__ = (
        UniqueConstraint("stage_id", "slug", name="uq_stage_topic_slug"),
    )

    stage_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmap_stages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    learning_objectives: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    stage: Mapped["RoadmapStage"] = relationship("RoadmapStage", back_populates="topics")
    resources: Mapped[list["RoadmapResource"]] = relationship(
        "RoadmapResource",
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="RoadmapResource.order_index",
    )
    prerequisites: Mapped[list["RoadmapPrerequisite"]] = relationship(
        "RoadmapPrerequisite",
        foreign_keys="[RoadmapPrerequisite.topic_id]",
        back_populates="topic",
        cascade="all, delete-orphan",
    )


class RoadmapResource(TimeStampedUUIDModel):
    __tablename__ = "roadmap_resources"

    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmap_topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Resource types: text, doc_link, video, pdf, code, practical, course_ref, lesson_ref, lab_ref
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True, index=True
    )
    lab_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("labs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    topic: Mapped["RoadmapTopic"] = relationship("RoadmapTopic", back_populates="resources")


class RoadmapPrerequisite(TimeStampedUUIDModel):
    __tablename__ = "roadmap_prerequisites"
    __table_args__ = (
        UniqueConstraint("topic_id", "prerequisite_topic_id", name="uq_topic_prerequisite"),
    )

    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmap_topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prerequisite_topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmap_topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    topic: Mapped["RoadmapTopic"] = relationship(
        "RoadmapTopic", foreign_keys=[topic_id], back_populates="prerequisites"
    )
    prerequisite_topic: Mapped["RoadmapTopic"] = relationship(
        "RoadmapTopic", foreign_keys=[prerequisite_topic_id]
    )


class UserRoadmapEnrollment(TimeStampedUUIDModel):
    __tablename__ = "user_roadmap_enrollments"
    __table_args__ = (
        UniqueConstraint("user_id", "roadmap_id", name="uq_user_roadmap_enrollment"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmaps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    roadmap: Mapped["Roadmap"] = relationship("Roadmap", back_populates="enrollments")


class TopicCompletion(TimeStampedUUIDModel):
    __tablename__ = "topic_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "topic_id", name="uq_user_topic_completion"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmap_topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class UserRoadmapProgress(TimeStampedUUIDModel):
    """Preserved for backward-compatibility with Phase 3 Dashboards."""
    __tablename__ = "user_roadmap_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "roadmap_id", name="uq_user_roadmap_progress"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("roadmaps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    current_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("roadmap_stages.id", ondelete="SET NULL"),
        nullable=True,
    )
    progress_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
