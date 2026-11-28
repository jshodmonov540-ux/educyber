import enum
from sqlalchemy import String, Text, Integer, Boolean, ForeignKey, Uuid, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
import uuid
from backend.app.models.base import TimeStampedUUIDModel


class CourseDifficulty(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class CourseAccessType(str, enum.Enum):
    FREE = "free"
    PAID = "paid"
    PREMIUM = "premium"
    MIXED = "mixed"


class LessonType(str, enum.Enum):
    VIDEO = "video"
    TEXT = "text"
    PDF = "pdf"
    CODE = "code"
    PRACTICAL = "practical"
    QUIZ = "quiz"
    LAB = "lab"


class Course(TimeStampedUUIDModel):
    __tablename__ = "courses"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cover_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    category: Mapped[str] = mapped_column(String(100), default="Cybersecurity", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(50), default=CourseDifficulty.BEGINNER.value, nullable=False)
    estimated_hours: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    access_type: Mapped[str] = mapped_column(String(50), default=CourseAccessType.FREE.value, nullable=False)
    price: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    free_preview_lessons_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    learning_objectives: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    modules: Mapped[list["Module"]] = relationship(
        "Module",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="Module.order_index"
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        "Enrollment",
        back_populates="course",
        cascade="all, delete-orphan"
    )
    offline_groups: Mapped[list["OfflineGroup"]] = relationship(
        "OfflineGroup",
        back_populates="course",
        cascade="all, delete-orphan"
    )


class Module(TimeStampedUUIDModel):
    __tablename__ = "modules"

    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    course: Mapped["Course"] = relationship("Course", back_populates="modules")
    lessons: Mapped[list["Lesson"]] = relationship(
        "Lesson",
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="Lesson.order_index"
    )


class Lesson(TimeStampedUUIDModel):
    __tablename__ = "lessons"

    module_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("modules.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    lesson_type: Mapped[str] = mapped_column(String(50), default=LessonType.VIDEO.value, nullable=False)
    content_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_attachment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lab_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    module: Mapped["Module"] = relationship("Module", back_populates="lessons")
