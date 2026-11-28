import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, update, delete
from sqlalchemy.orm import selectinload

from backend.app.models.user import User, UserRole
from backend.app.models.roadmap import (
    Roadmap,
    RoadmapStage,
    RoadmapTopic,
    RoadmapResource,
    RoadmapPrerequisite,
    UserRoadmapEnrollment,
    TopicCompletion,
    UserRoadmapProgress,
)
from backend.app.models.course import Course, Lesson
from backend.app.models.activity import UserActivity
from backend.app.schemas.roadmap import (
    RoadmapCreate,
    RoadmapUpdate,
    RoadmapStageBase,
    RoadmapStageCreate,
    RoadmapStageUpdate,
    RoadmapTopicCreate,
    RoadmapTopicUpdate,
    RoadmapResourceCreate,
    ReorderItem,
)


class RoadmapRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # =========================================================================
    # Roadmap CRUD & Queries
    # =========================================================================

    async def list_roadmaps(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        difficulty: Optional[str] = None,
        is_published: Optional[bool] = None,
        is_archived: Optional[bool] = False,
        created_by: Optional[uuid.UUID] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[Roadmap], int]:
        query = select(Roadmap)

        if is_archived is not None:
            query = query.where(Roadmap.is_archived == is_archived)
        if is_published is not None:
            query = query.where(Roadmap.is_published == is_published)
        if category:
            query = query.where(Roadmap.category.ilike(f"%{category}%"))
        if difficulty:
            query = query.where(Roadmap.difficulty == difficulty)
        if created_by:
            query = query.where(Roadmap.created_by == created_by)
        if search:
            query = query.where(
                or_(
                    Roadmap.title.ilike(f"%{search}%"),
                    Roadmap.description.ilike(f"%{search}%"),
                )
            )

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        # Fetch roadmaps with stages & topics loaded
        query = (
            query.options(
                selectinload(Roadmap.stages).selectinload(RoadmapStage.topics)
            )
            .order_by(Roadmap.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        res = await self.db.execute(query)
        roadmaps = list(res.scalars().all())
        return roadmaps, total

    async def get_by_id_or_slug(self, id_or_slug: str) -> Optional[Roadmap]:
        query = select(Roadmap).options(
            selectinload(Roadmap.stages)
            .selectinload(RoadmapStage.topics)
            .selectinload(RoadmapTopic.resources),
            selectinload(Roadmap.stages)
            .selectinload(RoadmapStage.topics)
            .selectinload(RoadmapTopic.prerequisites),
        )
        try:
            val_uuid = uuid.UUID(id_or_slug)
            query = query.where(Roadmap.id == val_uuid)
        except ValueError:
            query = query.where(Roadmap.slug == id_or_slug)

        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    async def create_roadmap(self, payload: RoadmapCreate, creator_id: uuid.UUID) -> Roadmap:
        roadmap = Roadmap(
            title=payload.title,
            slug=payload.slug,
            description=payload.description,
            icon=payload.icon or "Shield",
            category=payload.category,
            difficulty=payload.difficulty,
            estimated_hours=payload.estimated_hours,
            required_knowledge=payload.required_knowledge,
            learning_objectives=payload.learning_objectives,
            skills_to_acquire=payload.skills_to_acquire,
            created_by=creator_id,
            is_published=payload.is_published,
            is_archived=False,
            version=1,
        )
        self.db.add(roadmap)
        await self.db.commit()
        await self.db.refresh(roadmap)
        return roadmap

    async def update_roadmap(self, roadmap_id: uuid.UUID, payload: RoadmapUpdate) -> Optional[Roadmap]:
        roadmap = await self.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            return None

        update_data = payload.model_dump(exclude_unset=True)
        for key, val in update_data.items():
            setattr(roadmap, key, val)

        await self.db.commit()
        await self.db.refresh(roadmap)
        return roadmap

    async def delete_roadmap(self, roadmap_id: uuid.UUID) -> bool:
        roadmap = await self.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            return False
        await self.db.delete(roadmap)
        await self.db.commit()
        return True

    # =========================================================================
    # Stage CRUD
    # =========================================================================

    async def get_stage(self, stage_id: uuid.UUID) -> Optional[RoadmapStage]:
        query = select(RoadmapStage).options(
            selectinload(RoadmapStage.topics)
        ).where(RoadmapStage.id == stage_id)
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    async def create_stage(self, roadmap_id: uuid.UUID, payload: RoadmapStageBase) -> RoadmapStage:
        # Determine next order index if 0
        if payload.order_index == 0:
            count_res = await self.db.execute(
                select(func.count(RoadmapStage.id)).where(RoadmapStage.roadmap_id == roadmap_id)
            )
            order_idx = count_res.scalar_one()
        else:
            order_idx = payload.order_index

        stage = RoadmapStage(
            roadmap_id=roadmap_id,
            title=payload.title,
            description=payload.description,
            order_index=order_idx,
        )
        self.db.add(stage)
        await self.db.commit()
        await self.db.refresh(stage)
        return stage

    async def update_stage(self, stage_id: uuid.UUID, payload: RoadmapStageUpdate) -> Optional[RoadmapStage]:
        stage = await self.get_stage(stage_id)
        if not stage:
            return None
        update_data = payload.model_dump(exclude_unset=True)
        for key, val in update_data.items():
            setattr(stage, key, val)
        await self.db.commit()
        await self.db.refresh(stage)
        return stage

    async def delete_stage(self, stage_id: uuid.UUID) -> bool:
        stage = await self.get_stage(stage_id)
        if not stage:
            return False
        await self.db.delete(stage)
        await self.db.commit()
        return True

    async def reorder_stages(self, roadmap_id: uuid.UUID, items: List[ReorderItem]) -> None:
        for item in items:
            await self.db.execute(
                update(RoadmapStage)
                .where(and_(RoadmapStage.id == item.id, RoadmapStage.roadmap_id == roadmap_id))
                .values(order_index=item.order_index)
            )
        await self.db.commit()

    # =========================================================================
    # Topic CRUD
    # =========================================================================

    async def get_topic(self, topic_id: uuid.UUID) -> Optional[RoadmapTopic]:
        query = (
            select(RoadmapTopic)
            .options(
                selectinload(RoadmapTopic.resources),
                selectinload(RoadmapTopic.prerequisites),
                selectinload(RoadmapTopic.stage).selectinload(RoadmapStage.roadmap),
            )
            .where(RoadmapTopic.id == topic_id)
        )
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    async def create_topic(self, stage_id: uuid.UUID, payload: RoadmapTopicCreate) -> RoadmapTopic:
        if payload.order_index == 0:
            count_res = await self.db.execute(
                select(func.count(RoadmapTopic.id)).where(RoadmapTopic.stage_id == stage_id)
            )
            order_idx = count_res.scalar_one()
        else:
            order_idx = payload.order_index

        topic = RoadmapTopic(
            stage_id=stage_id,
            title=payload.title,
            slug=payload.slug,
            description=payload.description,
            learning_objectives=payload.learning_objectives,
            order_index=order_idx,
            estimated_minutes=payload.estimated_minutes,
            is_published=payload.is_published,
        )
        self.db.add(topic)
        await self.db.commit()
        await self.db.refresh(topic)
        return topic

    async def update_topic(self, topic_id: uuid.UUID, payload: RoadmapTopicUpdate) -> Optional[RoadmapTopic]:
        topic = await self.get_topic(topic_id)
        if not topic:
            return None
        update_data = payload.model_dump(exclude_unset=True)
        for key, val in update_data.items():
            setattr(topic, key, val)
        await self.db.commit()
        await self.db.refresh(topic)
        return topic

    async def delete_topic(self, topic_id: uuid.UUID) -> bool:
        topic = await self.get_topic(topic_id)
        if not topic:
            return False
        await self.db.delete(topic)
        await self.db.commit()
        return True

    async def reorder_topics(self, stage_id: uuid.UUID, items: List[ReorderItem]) -> None:
        for item in items:
            await self.db.execute(
                update(RoadmapTopic)
                .where(and_(RoadmapTopic.id == item.id, RoadmapTopic.stage_id == stage_id))
                .values(order_index=item.order_index)
            )
        await self.db.commit()

    # =========================================================================
    # Resources
    # =========================================================================

    async def add_resource(self, topic_id: uuid.UUID, payload: RoadmapResourceCreate) -> RoadmapResource:
        resource = RoadmapResource(
            topic_id=topic_id,
            resource_type=payload.resource_type,
            title=payload.title,
            url=payload.url,
            content=payload.content,
            course_id=payload.course_id,
            lesson_id=payload.lesson_id,
            lab_id=payload.lab_id,
            order_index=payload.order_index,
        )
        self.db.add(resource)
        await self.db.commit()
        await self.db.refresh(resource)
        return resource

    async def delete_resource(self, resource_id: uuid.UUID) -> bool:
        query = select(RoadmapResource).where(RoadmapResource.id == resource_id)
        res = await self.db.execute(query)
        res_obj = res.scalar_one_or_none()
        if not res_obj:
            return False
        await self.db.delete(res_obj)
        await self.db.commit()
        return True

    # =========================================================================
    # Prerequisites & Cycle Prevention
    # =========================================================================

    async def add_prerequisite(self, topic_id: uuid.UUID, prerequisite_topic_id: uuid.UUID) -> RoadmapPrerequisite:
        prereq = RoadmapPrerequisite(
            topic_id=topic_id,
            prerequisite_topic_id=prerequisite_topic_id,
        )
        self.db.add(prereq)
        await self.db.commit()
        await self.db.refresh(prereq)
        return prereq

    async def remove_prerequisite(self, topic_id: uuid.UUID, prerequisite_topic_id: uuid.UUID) -> bool:
        query = select(RoadmapPrerequisite).where(
            and_(
                RoadmapPrerequisite.topic_id == topic_id,
                RoadmapPrerequisite.prerequisite_topic_id == prerequisite_topic_id,
            )
        )
        res = await self.db.execute(query)
        item = res.scalar_one_or_none()
        if not item:
            return False
        await self.db.delete(item)
        await self.db.commit()
        return True

    async def get_prerequisites_for_topic(self, topic_id: uuid.UUID) -> List[RoadmapPrerequisite]:
        query = (
            select(RoadmapPrerequisite)
            .options(selectinload(RoadmapPrerequisite.prerequisite_topic))
            .where(RoadmapPrerequisite.topic_id == topic_id)
        )
        res = await self.db.execute(query)
        return list(res.scalars().all())

    async def get_all_prerequisites_graph(self) -> Dict[uuid.UUID, List[uuid.UUID]]:
        """Returns adjacency list {topic_id: [prerequisite_topic_ids]}."""
        query = select(RoadmapPrerequisite)
        res = await self.db.execute(query)
        rows = res.scalars().all()
        graph: Dict[uuid.UUID, List[uuid.UUID]] = {}
        for r in rows:
            graph.setdefault(r.topic_id, []).append(r.prerequisite_topic_id)
        return graph

    # =========================================================================
    # Enrollment & Completion & Progress
    # =========================================================================

    async def get_enrollment(self, user_id: uuid.UUID, roadmap_id: uuid.UUID) -> Optional[UserRoadmapEnrollment]:
        query = select(UserRoadmapEnrollment).where(
            and_(
                UserRoadmapEnrollment.user_id == user_id,
                UserRoadmapEnrollment.roadmap_id == roadmap_id,
            )
        )
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    async def enroll_user(self, user_id: uuid.UUID, roadmap_id: uuid.UUID) -> UserRoadmapEnrollment:
        existing = await self.get_enrollment(user_id, roadmap_id)
        if existing:
            return existing

        enrollment = UserRoadmapEnrollment(
            user_id=user_id,
            roadmap_id=roadmap_id,
            enrolled_at=datetime.now(timezone.utc),
            is_completed=False,
        )
        self.db.add(enrollment)

        # Also initialize or ensure UserRoadmapProgress exists for Phase 3 backward compatibility
        progress_query = select(UserRoadmapProgress).where(
            and_(
                UserRoadmapProgress.user_id == user_id,
                UserRoadmapProgress.roadmap_id == roadmap_id,
            )
        )
        p_res = await self.db.execute(progress_query)
        if not p_res.scalar_one_or_none():
            # Get first stage
            first_stage_query = (
                select(RoadmapStage.id)
                .where(RoadmapStage.roadmap_id == roadmap_id)
                .order_by(RoadmapStage.order_index)
                .limit(1)
            )
            fs_res = await self.db.execute(first_stage_query)
            first_stage_id = fs_res.scalar_one_or_none()

            prog = UserRoadmapProgress(
                user_id=user_id,
                roadmap_id=roadmap_id,
                current_stage_id=first_stage_id,
                progress_percentage=0,
            )
            self.db.add(prog)

        await self.db.commit()
        await self.db.refresh(enrollment)
        return enrollment

    async def list_user_enrollments(self, user_id: uuid.UUID) -> List[UserRoadmapEnrollment]:
        query = (
            select(UserRoadmapEnrollment)
            .options(
                selectinload(UserRoadmapEnrollment.roadmap)
                .selectinload(Roadmap.stages)
                .selectinload(RoadmapStage.topics)
            )
            .where(UserRoadmapEnrollment.user_id == user_id)
            .order_by(UserRoadmapEnrollment.enrolled_at.desc())
        )
        res = await self.db.execute(query)
        return list(res.scalars().all())

    async def get_user_completed_topic_ids(self, user_id: uuid.UUID) -> Set[uuid.UUID]:
        query = select(TopicCompletion.topic_id).where(TopicCompletion.user_id == user_id)
        res = await self.db.execute(query)
        return set(res.scalars().all())

    async def is_topic_completed(self, user_id: uuid.UUID, topic_id: uuid.UUID) -> bool:
        query = select(TopicCompletion).where(
            and_(
                TopicCompletion.user_id == user_id,
                TopicCompletion.topic_id == topic_id,
            )
        )
        res = await self.db.execute(query)
        return res.scalar_one_or_none() is not None

    async def complete_topic(self, user_id: uuid.UUID, topic_id: uuid.UUID) -> TopicCompletion:
        query = select(TopicCompletion).where(
            and_(
                TopicCompletion.user_id == user_id,
                TopicCompletion.topic_id == topic_id,
            )
        )
        res = await self.db.execute(query)
        existing = res.scalar_one_or_none()
        if existing:
            return existing

        completion = TopicCompletion(
            user_id=user_id,
            topic_id=topic_id,
            completed_at=datetime.now(timezone.utc),
        )
        self.db.add(completion)
        await self.db.commit()
        await self.db.refresh(completion)
        return completion

    async def update_roadmap_progress(
        self,
        user_id: uuid.UUID,
        roadmap_id: uuid.UUID,
        current_stage_id: Optional[uuid.UUID],
        progress_percentage: int,
        is_completed: bool,
    ) -> None:
        # Update UserRoadmapProgress
        query = select(UserRoadmapProgress).where(
            and_(
                UserRoadmapProgress.user_id == user_id,
                UserRoadmapProgress.roadmap_id == roadmap_id,
            )
        )
        res = await self.db.execute(query)
        prog = res.scalar_one_or_none()
        if prog:
            prog.progress_percentage = progress_percentage
            if current_stage_id:
                prog.current_stage_id = current_stage_id
        else:
            prog = UserRoadmapProgress(
                user_id=user_id,
                roadmap_id=roadmap_id,
                current_stage_id=current_stage_id,
                progress_percentage=progress_percentage,
            )
            self.db.add(prog)

        # Update UserRoadmapEnrollment
        enr_query = select(UserRoadmapEnrollment).where(
            and_(
                UserRoadmapEnrollment.user_id == user_id,
                UserRoadmapEnrollment.roadmap_id == roadmap_id,
            )
        )
        enr_res = await self.db.execute(enr_query)
        enr = enr_res.scalar_one_or_none()
        if enr:
            enr.is_completed = is_completed
            if is_completed and not enr.completed_at:
                enr.completed_at = datetime.now(timezone.utc)

        await self.db.commit()
