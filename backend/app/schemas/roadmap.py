import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


# ============================================================================
# Reordering Schemas
# ============================================================================

class ReorderItem(BaseModel):
    id: uuid.UUID
    order_index: int = Field(..., ge=0)


class ReorderRequest(BaseModel):
    items: List[ReorderItem]


# ============================================================================
# Resource Schemas
# ============================================================================

class RoadmapResourceBase(BaseModel):
    resource_type: str = Field(..., description="text, doc_link, video, pdf, code, practical, course_ref, lesson_ref, lab_ref")
    title: str = Field(..., min_length=2, max_length=255)
    url: Optional[str] = Field(None, max_length=500)
    content: Optional[str] = None
    course_id: Optional[uuid.UUID] = None
    lesson_id: Optional[uuid.UUID] = None
    lab_id: Optional[uuid.UUID] = None
    order_index: int = Field(0, ge=0)


class RoadmapResourceCreate(RoadmapResourceBase):
    pass


class RoadmapResourceRead(RoadmapResourceBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    topic_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# ============================================================================
# Prerequisite Schemas
# ============================================================================

class PrerequisiteInfo(BaseModel):
    topic_id: uuid.UUID
    prerequisite_topic_id: uuid.UUID
    title: str
    is_completed: bool = False


class PrerequisiteAddRequest(BaseModel):
    prerequisite_topic_id: uuid.UUID


# ============================================================================
# Topic Schemas
# ============================================================================

class RoadmapTopicBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=120)
    description: str
    learning_objectives: Optional[List[str]] = None
    estimated_minutes: int = Field(30, ge=1)
    is_published: bool = True
    order_index: int = Field(0, ge=0)


class RoadmapTopicCreate(RoadmapTopicBase):
    pass


class RoadmapTopicUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    slug: Optional[str] = Field(None, min_length=2, max_length=120)
    description: Optional[str] = None
    learning_objectives: Optional[List[str]] = None
    estimated_minutes: Optional[int] = Field(None, ge=1)
    is_published: Optional[bool] = None
    order_index: Optional[int] = Field(None, ge=0)


class RoadmapTopicSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    stage_id: uuid.UUID
    title: str
    slug: str
    description: str
    order_index: int
    estimated_minutes: int
    is_published: bool
    is_completed: bool = False
    is_unlocked: bool = True
    prerequisites_count: int = 0
    resources_count: int = 0


class RoadmapTopicDetailRead(RoadmapTopicSummaryRead):
    learning_objectives: Optional[List[str]] = None
    resources: List[RoadmapResourceRead] = []
    prerequisites: List[PrerequisiteInfo] = []


# ============================================================================
# Stage Schemas
# ============================================================================

class RoadmapStageBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    order_index: int = Field(0, ge=0)


class RoadmapStageCreate(RoadmapStageBase):
    pass


class RoadmapStageUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    order_index: Optional[int] = Field(None, ge=0)


class RoadmapStageRead(RoadmapStageBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    roadmap_id: uuid.UUID
    topics: List[RoadmapTopicSummaryRead] = []
    total_topics: int = 0
    completed_topics: int = 0
    progress_percentage: int = 0


# ============================================================================
# Roadmap Schemas
# ============================================================================

class RoadmapBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    slug: str = Field(..., min_length=3, max_length=120)
    description: str
    icon: Optional[str] = Field("Shield", max_length=100)
    category: str = Field("SOC Analyst", max_length=100)
    difficulty: str = Field("beginner", max_length=50)
    estimated_hours: int = Field(40, ge=1)
    required_knowledge: Optional[str] = None
    learning_objectives: Optional[List[str]] = None
    skills_to_acquire: Optional[List[str]] = None
    is_published: bool = False


class RoadmapCreate(RoadmapBase):
    pass


class RoadmapUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=255)
    slug: Optional[str] = Field(None, min_length=3, max_length=120)
    description: Optional[str] = None
    icon: Optional[str] = Field(None, max_length=100)
    category: Optional[str] = Field(None, max_length=100)
    difficulty: Optional[str] = Field(None, max_length=50)
    estimated_hours: Optional[int] = Field(None, ge=1)
    required_knowledge: Optional[str] = None
    learning_objectives: Optional[List[str]] = None
    skills_to_acquire: Optional[List[str]] = None
    is_published: Optional[bool] = None
    is_archived: Optional[bool] = None


class RoadmapRead(RoadmapBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_by: Optional[uuid.UUID] = None
    is_archived: bool = False
    version: int = 1
    created_at: datetime
    updated_at: datetime
    stages_count: int = 0
    topics_count: int = 0
    is_enrolled: bool = False
    progress_percentage: int = 0


class RoadmapDetailRead(RoadmapRead):
    stages: List[RoadmapStageRead] = []
    current_stage_id: Optional[uuid.UUID] = None
    current_stage_title: Optional[str] = None


# ============================================================================
# Enrollment & Completion Schemas
# ============================================================================

class EnrollmentResponse(BaseModel):
    success: bool
    roadmap_id: uuid.UUID
    enrolled: bool
    message: str


class TopicProgressResponse(BaseModel):
    success: bool
    topic_id: uuid.UUID
    roadmap_id: uuid.UUID
    stage_id: uuid.UUID
    is_completed: bool
    stage_progress_percentage: int
    roadmap_progress_percentage: int
    is_roadmap_completed: bool
    completed_topics_count: int
    total_topics_count: int
    message: str
