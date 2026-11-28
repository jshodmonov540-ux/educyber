import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole
from backend.app.api.deps import get_current_user, get_optional_current_user, require_role
from backend.app.services.roadmap_service import RoadmapService
from backend.app.schemas.roadmap import (
    RoadmapCreate,
    RoadmapUpdate,
    RoadmapRead,
    RoadmapDetailRead,
    RoadmapStageBase,
    RoadmapStageCreate,
    RoadmapStageUpdate,
    RoadmapStageRead,
    RoadmapTopicCreate,
    RoadmapTopicUpdate,
    RoadmapTopicSummaryRead,
    RoadmapTopicDetailRead,
    RoadmapResourceCreate,
    RoadmapResourceRead,
    PrerequisiteAddRequest,
    ReorderRequest,
    EnrollmentResponse,
    TopicProgressResponse,
)

router = APIRouter()


# ============================================================================
# Public & Student Endpoints
# ============================================================================

@router.get("", response_model=Dict[str, Any])
async def list_roadmaps(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    is_published: Optional[bool] = Query(None),
    is_archived: Optional[bool] = Query(False),
    instructor_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Browse public roadmaps with search, filters, or admin/instructor management view."""
    service = RoadmapService(db)
    return await service.list_roadmaps(
        search=search,
        category=category,
        difficulty=difficulty,
        is_published=is_published,
        is_archived=is_archived,
        instructor_only=instructor_only,
        current_user=current_user,
        skip=skip,
        limit=limit,
    )


@router.get("/user/enrolled", response_model=List[RoadmapRead])
async def list_user_roadmaps(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List roadmaps in which current authenticated student is enrolled."""
    service = RoadmapService(db)
    return await service.list_user_roadmaps(current_user=current_user)


@router.get("/{slug_or_id}", response_model=RoadmapDetailRead)
async def get_roadmap_detail(
    slug_or_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get full roadmap details, stages, topics, and personal progress markers."""
    service = RoadmapService(db)
    return await service.get_roadmap_detail(slug_or_id, current_user=current_user)


@router.post("/{roadmap_id}/enroll", response_model=EnrollmentResponse)
async def enroll_roadmap(
    roadmap_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Enroll authenticated student in a roadmap."""
    service = RoadmapService(db)
    return await service.enroll_user(roadmap_id=roadmap_id, current_user=current_user)


@router.get("/{roadmap_id}/topics/{topic_id}", response_model=RoadmapTopicDetailRead)
async def get_topic_detail(
    roadmap_id: uuid.UUID,
    topic_id: uuid.UUID,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get topic details, learning resources, and prerequisite validation."""
    service = RoadmapService(db)
    return await service.get_topic_detail(
        roadmap_id=roadmap_id, topic_id=topic_id, current_user=current_user
    )


@router.post("/{roadmap_id}/topics/{topic_id}/complete", response_model=TopicProgressResponse)
async def complete_topic(
    roadmap_id: uuid.UUID,
    topic_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark roadmap topic as completed after verifying all prerequisites."""
    service = RoadmapService(db)
    return await service.complete_topic(
        roadmap_id=roadmap_id, topic_id=topic_id, current_user=current_user
    )


# ============================================================================
# Student Dedicated Router (for /api/v1/student/roadmaps)
# ============================================================================

student_router = APIRouter()

@student_router.get("", response_model=List[RoadmapRead])
async def student_list_enrolled(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List roadmaps in which current authenticated student is enrolled."""
    service = RoadmapService(db)
    return await service.list_user_roadmaps(current_user=current_user)


@student_router.get("/{roadmap_id}", response_model=RoadmapDetailRead)
async def student_get_roadmap(
    roadmap_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get full student interactive roadmap view."""
    service = RoadmapService(db)
    return await service.get_roadmap_detail(roadmap_id, current_user=current_user)


@student_router.get("/{roadmap_id}/topics/{topic_id}", response_model=RoadmapTopicDetailRead)
async def student_get_topic(
    roadmap_id: uuid.UUID,
    topic_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed topic learning view for student."""
    service = RoadmapService(db)
    return await service.get_topic_detail(
        roadmap_id=roadmap_id, topic_id=topic_id, current_user=current_user
    )


@student_router.post("/{roadmap_id}/topics/{topic_id}/complete", response_model=TopicProgressResponse)
async def student_complete_topic(
    roadmap_id: uuid.UUID,
    topic_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark topic as completed for student."""
    service = RoadmapService(db)
    return await service.complete_topic(
        roadmap_id=roadmap_id, topic_id=topic_id, current_user=current_user
    )


@router.post("", response_model=RoadmapDetailRead, status_code=status.HTTP_201_CREATED)
async def create_roadmap(
    payload: RoadmapCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Create a new roadmap."""
    service = RoadmapService(db)
    created = await service.create_roadmap(payload, current_user=current_user)
    return await service.get_roadmap_detail(str(created.id), current_user=current_user)


@router.put("/{roadmap_id}", response_model=RoadmapDetailRead)
async def update_roadmap(
    roadmap_id: uuid.UUID,
    payload: RoadmapUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Update roadmap attributes."""
    service = RoadmapService(db)
    await service.update_roadmap(roadmap_id, payload, current_user=current_user)
    return await service.get_roadmap_detail(str(roadmap_id), current_user=current_user)


@router.delete("/{roadmap_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_roadmap(
    roadmap_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Delete a roadmap."""
    service = RoadmapService(db)
    await service.delete_roadmap(roadmap_id, current_user=current_user)


@router.post("/{roadmap_id}/publish", response_model=RoadmapDetailRead)
async def publish_roadmap(
    roadmap_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Publish a roadmap to make it publicly accessible."""
    service = RoadmapService(db)
    await service.set_published_status(roadmap_id, is_published=True, current_user=current_user)
    return await service.get_roadmap_detail(str(roadmap_id), current_user=current_user)


@router.post("/{roadmap_id}/unpublish", response_model=RoadmapDetailRead)
async def unpublish_roadmap(
    roadmap_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Unpublish roadmap to draft mode."""
    service = RoadmapService(db)
    await service.set_published_status(roadmap_id, is_published=False, current_user=current_user)
    return await service.get_roadmap_detail(str(roadmap_id), current_user=current_user)


@router.post("/{roadmap_id}/archive", response_model=RoadmapDetailRead)
async def archive_roadmap(
    roadmap_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Archive a roadmap."""
    service = RoadmapService(db)
    await service.set_archived_status(roadmap_id, is_archived=True, current_user=current_user)
    return await service.get_roadmap_detail(str(roadmap_id), current_user=current_user)


# ============================================================================
# Stage Management
# ============================================================================

@router.post("/{roadmap_id}/stages", response_model=RoadmapStageRead, status_code=status.HTTP_201_CREATED)
async def create_stage(
    roadmap_id: uuid.UUID,
    payload: RoadmapStageCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Create a new stage inside a roadmap."""
    service = RoadmapService(db)
    stage = await service.create_stage(roadmap_id, payload, current_user=current_user)
    return RoadmapStageRead(
        id=stage.id,
        roadmap_id=stage.roadmap_id,
        title=stage.title,
        description=stage.description,
        order_index=stage.order_index,
        topics=[],
    )


@router.put("/stages/{stage_id}", response_model=RoadmapStageRead)
async def update_stage(
    stage_id: uuid.UUID,
    payload: RoadmapStageUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Update a roadmap stage."""
    service = RoadmapService(db)
    stage = await service.update_stage(stage_id, payload, current_user=current_user)
    return RoadmapStageRead(
        id=stage.id,
        roadmap_id=stage.roadmap_id,
        title=stage.title,
        description=stage.description,
        order_index=stage.order_index,
        topics=[],
    )


@router.delete("/stages/{stage_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_stage(
    stage_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Delete a roadmap stage."""
    service = RoadmapService(db)
    await service.delete_stage(stage_id, current_user=current_user)


@router.post("/{roadmap_id}/stages/reorder", status_code=status.HTTP_200_OK)
async def reorder_stages(
    roadmap_id: uuid.UUID,
    payload: ReorderRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Reorder stages within a roadmap."""
    service = RoadmapService(db)
    await service.reorder_stages(roadmap_id, payload.items, current_user=current_user)
    return {"success": True, "message": "Bosqichlar tartibi yangilandi"}


# ============================================================================
# Topic Management
# ============================================================================

@router.post("/stages/{stage_id}/topics", response_model=RoadmapTopicSummaryRead, status_code=status.HTTP_201_CREATED)
async def create_topic(
    stage_id: uuid.UUID,
    payload: RoadmapTopicCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Create a new topic within a stage."""
    service = RoadmapService(db)
    topic = await service.create_topic(stage_id, payload, current_user=current_user)
    return RoadmapTopicSummaryRead(
        id=topic.id,
        stage_id=topic.stage_id,
        title=topic.title,
        slug=topic.slug,
        description=topic.description,
        order_index=topic.order_index,
        estimated_minutes=topic.estimated_minutes,
        is_published=topic.is_published,
    )


@router.put("/topics/{topic_id}", response_model=RoadmapTopicSummaryRead)
async def update_topic(
    topic_id: uuid.UUID,
    payload: RoadmapTopicUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Update topic attributes."""
    service = RoadmapService(db)
    topic = await service.update_topic(topic_id, payload, current_user=current_user)
    return RoadmapTopicSummaryRead(
        id=topic.id,
        stage_id=topic.stage_id,
        title=topic.title,
        slug=topic.slug,
        description=topic.description,
        order_index=topic.order_index,
        estimated_minutes=topic.estimated_minutes,
        is_published=topic.is_published,
    )


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(
    topic_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Delete a roadmap topic."""
    service = RoadmapService(db)
    await service.delete_topic(topic_id, current_user=current_user)


@router.post("/stages/{stage_id}/topics/reorder", status_code=status.HTTP_200_OK)
async def reorder_topics(
    stage_id: uuid.UUID,
    payload: ReorderRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Reorder topics within a stage."""
    service = RoadmapService(db)
    await service.reorder_topics(stage_id, payload.items, current_user=current_user)
    return {"success": True, "message": "Mavzular tartibi yangilandi"}


# ============================================================================
# Resource & Prerequisite Management
# ============================================================================

@router.post("/topics/{topic_id}/resources", response_model=RoadmapResourceRead, status_code=status.HTTP_201_CREATED)
async def add_resource(
    topic_id: uuid.UUID,
    payload: RoadmapResourceCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Add a learning resource (text, doc, video, pdf, code, practical, course/lesson ref)."""
    service = RoadmapService(db)
    return await service.add_resource(topic_id, payload, current_user=current_user)


@router.delete("/topics/{topic_id}/resources/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(
    topic_id: uuid.UUID,
    resource_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Delete a topic resource."""
    service = RoadmapService(db)
    await service.delete_resource(topic_id, resource_id, current_user=current_user)


@router.post("/topics/{topic_id}/prerequisites", status_code=status.HTTP_201_CREATED)
async def add_prerequisite(
    topic_id: uuid.UUID,
    payload: PrerequisiteAddRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Add a prerequisite topic with circular dependency detection."""
    service = RoadmapService(db)
    prereq = await service.add_prerequisite(topic_id, payload.prerequisite_topic_id, current_user=current_user)
    return {
        "success": True,
        "topic_id": prereq.topic_id,
        "prerequisite_topic_id": prereq.prerequisite_topic_id,
        "message": "Prerequisite muvaffaqiyatli bog'landi",
    }


@router.delete("/topics/{topic_id}/prerequisites/{prerequisite_topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_prerequisite(
    topic_id: uuid.UUID,
    prerequisite_topic_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: AsyncSession = Depends(get_db),
):
    """Remove a prerequisite relationship."""
    service = RoadmapService(db)
    await service.remove_prerequisite(topic_id, prerequisite_topic_id, current_user=current_user)
