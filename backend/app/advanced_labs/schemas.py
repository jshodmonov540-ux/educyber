from datetime import datetime
from typing import Optional, List, Dict, Any
import uuid
from pydantic import BaseModel, Field, ConfigDict


# ---------------------------------------------------------------------------
# Student-Facing Schemas (Never expose expected flags or flag_hash)
# ---------------------------------------------------------------------------

class AdvancedLabHintView(BaseModel):
    id: uuid.UUID
    order_index: int
    point_penalty: int
    requires_previous_hint: bool
    is_unlocked: bool = False
    is_available: bool = True
    content: Optional[str] = None  # Only populated when unlocked!


class AdvancedLabTaskView(BaseModel):
    id: uuid.UUID
    order_index: int
    title: str
    description: str
    points: int
    flag_format_hint: str
    is_required: bool
    is_completed: bool = False
    attempts_used: int = 0
    max_attempts: int = 10
    hints: List[AdvancedLabHintView] = Field(default_factory=list)


class AdvancedLabStageView(BaseModel):
    id: uuid.UUID
    order_index: int
    title: str
    description: str
    stage_completion_bonus: int
    requires_previous_stage: bool
    is_unlocked: bool = False
    is_completed: bool = False
    tasks: List[AdvancedLabTaskView] = Field(default_factory=list)


class AdvancedLabSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    description: str
    category: str
    difficulty: str
    estimated_minutes: int
    environment_type: str
    max_score: int
    is_active: bool
    user_status: Optional[str] = None
    user_score: int = 0


class AdvancedLabDetailResponse(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    scenario: str
    category: str
    difficulty: str
    estimated_minutes: int
    learning_objectives: List[str] = Field(default_factory=list)
    prerequisites: List[str] = Field(default_factory=list)
    environment_type: str
    linked_lab_id: Optional[uuid.UUID] = None
    max_score: int
    completion_bonus: int
    max_flag_attempts_per_task: int
    incorrect_attempt_penalty: int
    is_active: bool
    progress_id: Optional[uuid.UUID] = None
    user_status: str = "not_started"
    user_score: int = 0
    current_stage_order: int = 1
    lab_session_id: Optional[uuid.UUID] = None
    vm_id: Optional[uuid.UUID] = None
    stages: List[AdvancedLabStageView] = Field(default_factory=list)


class AdvancedLabStartResponse(BaseModel):
    progress_id: uuid.UUID
    lab_id: uuid.UUID
    environment_type: str
    execution_status: str  # "READY", "RUNNING", "SIMULATION", "UNAVAILABLE"
    is_simulated: bool = False
    lab_session_id: Optional[uuid.UUID] = None
    vm_id: Optional[uuid.UUID] = None
    message: str


class FlagSubmitRequest(BaseModel):
    flag: str = Field(..., min_length=1, max_length=500)


class FlagSubmitResponse(BaseModel):
    correct: bool
    already_solved: bool = False
    points_delta: int = 0
    bonus_awarded: int = 0
    new_score: int = 0
    stage_completed: bool = False
    lab_completed: bool = False
    message: str


class HintUnlockResponse(BaseModel):
    hint_id: uuid.UUID
    content: str
    penalty_applied: int = 0
    already_unlocked: bool = False
    new_score: int = 0


class AdvancedLabResultResponse(BaseModel):
    lab_id: uuid.UUID
    lab_title: str
    category: str
    status: str
    score: int
    max_score: int
    completed_tasks_count: int
    total_tasks_count: int
    hints_used_count: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Admin / Instructor Schemas
# ---------------------------------------------------------------------------

class HintCreateInput(BaseModel):
    order_index: int = Field(..., ge=1)
    content: str = Field(..., min_length=2)
    point_penalty: int = Field(10, ge=0, le=500)
    requires_previous_hint: bool = True


class TaskCreateInput(BaseModel):
    order_index: int = Field(..., ge=1)
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=2)
    points: int = Field(100, ge=0, le=2000)
    flag: str = Field(..., min_length=1, max_length=500)
    case_insensitive: bool = False
    flag_format_hint: str = Field("PCA{...}", max_length=64)
    is_required: bool = True
    hints: List[HintCreateInput] = Field(default_factory=list)


class StageCreateInput(BaseModel):
    order_index: int = Field(..., ge=1)
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=2)
    stage_completion_bonus: int = Field(20, ge=0, le=1000)
    requires_previous_stage: bool = True
    tasks: List[TaskCreateInput] = Field(..., min_length=1)


class AdvancedLabCreateRequest(BaseModel):
    slug: str = Field(..., min_length=3, max_length=120)
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5)
    scenario: str = Field(..., min_length=5)
    category: str
    difficulty: str = "medium"
    estimated_minutes: int = Field(60, ge=5, le=480)
    learning_objectives: List[str] = Field(default_factory=list)
    prerequisites: List[str] = Field(default_factory=list)
    environment_type: str = "docker"
    linked_lab_id: Optional[uuid.UUID] = None
    max_score: int = Field(500, ge=10, le=10000)
    completion_bonus: int = Field(50, ge=0, le=2000)
    max_flag_attempts_per_task: int = Field(10, ge=1, le=100)
    incorrect_attempt_penalty: int = Field(0, ge=0, le=100)
    is_active: bool = True
    stages: List[StageCreateInput] = Field(..., min_length=1)


class AdvancedLabStatusPatchRequest(BaseModel):
    is_active: bool


class AdvancedLabUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=255)
    description: Optional[str] = Field(None, min_length=5)
    scenario: Optional[str] = Field(None, min_length=5)
    category: Optional[str] = None
    difficulty: Optional[str] = None
    estimated_minutes: Optional[int] = Field(None, ge=5, le=480)
    learning_objectives: Optional[List[str]] = None
    prerequisites: Optional[List[str]] = None
    environment_type: Optional[str] = None
    linked_lab_id: Optional[uuid.UUID] = None
    max_score: Optional[int] = Field(None, ge=10, le=10000)
    completion_bonus: Optional[int] = Field(None, ge=0, le=2000)
    max_flag_attempts_per_task: Optional[int] = Field(None, ge=1, le=100)
    incorrect_attempt_penalty: Optional[int] = Field(None, ge=0, le=100)
    is_active: Optional[bool] = None


class StageUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, min_length=2)
    stage_completion_bonus: Optional[int] = Field(None, ge=0, le=1000)
    requires_previous_stage: Optional[bool] = None


class StageReorderRequest(BaseModel):
    stage_ids: List[uuid.UUID] = Field(..., min_length=1)


class TaskUpdateRequest(BaseModel):
    order_index: Optional[int] = Field(None, ge=1)
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, min_length=2)
    points: Optional[int] = Field(None, ge=0, le=2000)
    flag: Optional[str] = Field(None, min_length=1, max_length=500)
    case_insensitive: Optional[bool] = None
    flag_format_hint: Optional[str] = Field(None, max_length=64)
    is_required: Optional[bool] = None


class HintUpdateRequest(BaseModel):
    order_index: Optional[int] = Field(None, ge=1)
    content: Optional[str] = Field(None, min_length=2)
    point_penalty: Optional[int] = Field(None, ge=0, le=500)
    requires_previous_hint: Optional[bool] = None
