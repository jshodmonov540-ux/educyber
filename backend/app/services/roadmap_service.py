import uuid
from typing import List, Optional, Tuple, Dict, Any, Set
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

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
from backend.app.repositories.roadmap_repo import RoadmapRepository
from backend.app.repositories.education_repo import EducationRepository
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
    PrerequisiteInfo,
    ReorderItem,
    TopicProgressResponse,
    EnrollmentResponse,
)


class RoadmapService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = RoadmapRepository(db)
        self.edu_repo = EducationRepository(db)

    def _verify_roadmap_ownership_or_admin(self, roadmap: Roadmap, user: User) -> None:
        if user.role == UserRole.ADMIN:
            return
        if user.role == UserRole.INSTRUCTOR and roadmap.created_by == user.id:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ushbu roadmapni boshqarish uchun sizda yetarli ruxsat yo'q (Faqat egasi yoki Admin boshqara oladi)",
        )

    # =========================================================================
    # Public & Student Catalog & Details
    # =========================================================================

    async def list_roadmaps(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        difficulty: Optional[str] = None,
        is_published: Optional[bool] = None,
        is_archived: Optional[bool] = False,
        instructor_only: bool = False,
        current_user: Optional[User] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Dict[str, Any]:
        created_by_filter: Optional[uuid.UUID] = None

        if not current_user or current_user.role == UserRole.STUDENT:
            is_published = True
            is_archived = False
        elif current_user.role == UserRole.INSTRUCTOR:
            if instructor_only or is_published is not True or is_archived is True:
                created_by_filter = current_user.id
        elif current_user.role == UserRole.ADMIN:
            if instructor_only:
                created_by_filter = current_user.id

        roadmaps, total = await self.repo.list_roadmaps(
            search=search,
            category=category,
            difficulty=difficulty,
            is_published=is_published,
            is_archived=is_archived,
            created_by=created_by_filter,
            skip=skip,
            limit=limit,
        )

        completed_topic_ids: Set[uuid.UUID] = set()
        if current_user:
            completed_topic_ids = await self.repo.get_user_completed_topic_ids(current_user.id)

        items: List[RoadmapRead] = []
        for rm in roadmaps:
            total_topics = sum(len(s.topics) for s in rm.stages)
            is_enrolled = False
            progress_pct = 0

            if current_user:
                enr = await self.repo.get_enrollment(current_user.id, rm.id)
                if enr:
                    is_enrolled = True
                    # Calculate completed topics count in this roadmap
                    all_rm_topic_ids = {
                        t.id for s in rm.stages for t in s.topics if t.is_published
                    }
                    user_completed_rm_topics = all_rm_topic_ids.intersection(completed_topic_ids)
                    if len(all_rm_topic_ids) > 0:
                        progress_pct = min(100, int((len(user_completed_rm_topics) / len(all_rm_topic_ids)) * 100))

            items.append(
                RoadmapRead(
                    id=rm.id,
                    slug=rm.slug,
                    title=rm.title,
                    description=rm.description,
                    icon=rm.icon,
                    category=rm.category,
                    difficulty=rm.difficulty,
                    estimated_hours=rm.estimated_hours,
                    required_knowledge=rm.required_knowledge,
                    learning_objectives=rm.learning_objectives or [],
                    skills_to_acquire=rm.skills_to_acquire or [],
                    created_by=rm.created_by,
                    is_published=rm.is_published,
                    is_archived=rm.is_archived,
                    version=rm.version,
                    created_at=rm.created_at,
                    updated_at=rm.updated_at,
                    stages_count=len(rm.stages),
                    topics_count=total_topics,
                    is_enrolled=is_enrolled,
                    progress_percentage=progress_pct,
                )
            )

        return {
            "items": items,
            "total": total,
            "skip": skip,
            "limit": limit,
        }

    async def get_roadmap_detail(
        self, id_or_slug: str, current_user: Optional[User] = None
    ) -> RoadmapDetailRead:
        roadmap = await self.repo.get_by_id_or_slug(id_or_slug)
        if not roadmap:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Roadmap topilmadi"
            )

        # Check visibility
        if not roadmap.is_published or roadmap.is_archived:
            if not current_user:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
            if current_user.role == UserRole.STUDENT:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
            if current_user.role == UserRole.INSTRUCTOR and roadmap.created_by != current_user.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ushbu qoralama roadmapga kirish huquqingiz yo'q")

        # Load completed topics if user logged in
        completed_topic_ids: Set[uuid.UUID] = set()
        is_enrolled = False
        if current_user:
            enr = await self.repo.get_enrollment(current_user.id, roadmap.id)
            if enr:
                is_enrolled = True
            completed_topic_ids = await self.repo.get_user_completed_topic_ids(current_user.id)

        # Build stages and topics
        stages_read: List[RoadmapStageRead] = []
        total_roadmap_topics = 0
        total_roadmap_completed = 0
        current_stage_id: Optional[uuid.UUID] = None
        current_stage_title: Optional[str] = None

        for stage in sorted(roadmap.stages, key=lambda s: s.order_index):
            stage_topics_read: List[RoadmapTopicSummaryRead] = []
            stage_completed_count = 0
            published_topics = [t for t in stage.topics if t.is_published or (current_user and current_user.role == UserRole.ADMIN)]

            for topic in sorted(published_topics, key=lambda t: t.order_index):
                total_roadmap_topics += 1
                is_topic_comp = topic.id in completed_topic_ids
                if is_topic_comp:
                    stage_completed_count += 1
                    total_roadmap_completed += 1

                # Check if unlocked: all prerequisite topics must be in completed_topic_ids
                prereq_ids = [p.prerequisite_topic_id for p in topic.prerequisites]
                is_unlocked = all(pid in completed_topic_ids for pid in prereq_ids)

                stage_topics_read.append(
                    RoadmapTopicSummaryRead(
                        id=topic.id,
                        stage_id=stage.id,
                        title=topic.title,
                        slug=topic.slug,
                        description=topic.description,
                        order_index=topic.order_index,
                        estimated_minutes=topic.estimated_minutes,
                        is_published=topic.is_published,
                        is_completed=is_topic_comp,
                        is_unlocked=is_unlocked,
                        prerequisites_count=len(topic.prerequisites),
                        resources_count=len(topic.resources),
                    )
                )

            total_stage_topics = len(stage_topics_read)
            stage_pct = (
                min(100, int((stage_completed_count / total_stage_topics) * 100))
                if total_stage_topics > 0
                else 0
            )

            # Determine current stage if not set and has incomplete topics
            if not current_stage_id and stage_completed_count < total_stage_topics:
                current_stage_id = stage.id
                current_stage_title = stage.title

            stages_read.append(
                RoadmapStageRead(
                    id=stage.id,
                    roadmap_id=roadmap.id,
                    title=stage.title,
                    description=stage.description,
                    order_index=stage.order_index,
                    topics=stage_topics_read,
                    total_topics=total_stage_topics,
                    completed_topics=stage_completed_count,
                    progress_percentage=stage_pct,
                )
            )

        roadmap_pct = (
            min(100, int((total_roadmap_completed / total_roadmap_topics) * 100))
            if total_roadmap_topics > 0
            else 0
        )

        return RoadmapDetailRead(
            id=roadmap.id,
            slug=roadmap.slug,
            title=roadmap.title,
            description=roadmap.description,
            icon=roadmap.icon,
            category=roadmap.category,
            difficulty=roadmap.difficulty,
            estimated_hours=roadmap.estimated_hours,
            required_knowledge=roadmap.required_knowledge,
            learning_objectives=roadmap.learning_objectives or [],
            skills_to_acquire=roadmap.skills_to_acquire or [],
            created_by=roadmap.created_by,
            is_published=roadmap.is_published,
            is_archived=roadmap.is_archived,
            version=roadmap.version,
            created_at=roadmap.created_at,
            updated_at=roadmap.updated_at,
            stages_count=len(stages_read),
            topics_count=total_roadmap_topics,
            is_enrolled=is_enrolled,
            progress_percentage=roadmap_pct,
            stages=stages_read,
            current_stage_id=current_stage_id or (stages_read[0].id if stages_read else None),
            current_stage_title=current_stage_title or (stages_read[0].title if stages_read else None),
        )

    # =========================================================================
    # Student Actions: Enroll, View Topic, Complete Topic
    # =========================================================================

    async def enroll_user(self, roadmap_id: uuid.UUID, current_user: User) -> EnrollmentResponse:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap or (not roadmap.is_published and current_user.role == UserRole.STUDENT):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")

        enrollment = await self.repo.enroll_user(current_user.id, roadmap.id)
        return EnrollmentResponse(
            success=True,
            roadmap_id=roadmap.id,
            enrolled=True,
            message="Roadmapga muvaffaqiyatli yozildingiz",
        )

    async def list_user_roadmaps(self, current_user: User) -> List[RoadmapRead]:
        enrollments = await self.repo.list_user_enrollments(current_user.id)
        completed_topic_ids = await self.repo.get_user_completed_topic_ids(current_user.id)

        items: List[RoadmapRead] = []
        for enr in enrollments:
            rm = enr.roadmap
            if not rm:
                continue
            total_topics = sum(len(s.topics) for s in rm.stages)
            all_rm_topic_ids = {
                t.id for s in rm.stages for t in s.topics if t.is_published
            }
            user_completed = all_rm_topic_ids.intersection(completed_topic_ids)
            progress_pct = (
                min(100, int((len(user_completed) / len(all_rm_topic_ids)) * 100))
                if len(all_rm_topic_ids) > 0
                else 0
            )

            items.append(
                RoadmapRead(
                    id=rm.id,
                    slug=rm.slug,
                    title=rm.title,
                    description=rm.description,
                    icon=rm.icon,
                    category=rm.category,
                    difficulty=rm.difficulty,
                    estimated_hours=rm.estimated_hours,
                    required_knowledge=rm.required_knowledge,
                    learning_objectives=rm.learning_objectives or [],
                    skills_to_acquire=rm.skills_to_acquire or [],
                    created_by=rm.created_by,
                    is_published=rm.is_published,
                    is_archived=rm.is_archived,
                    version=rm.version,
                    created_at=rm.created_at,
                    updated_at=rm.updated_at,
                    stages_count=len(rm.stages),
                    topics_count=total_topics,
                    is_enrolled=True,
                    progress_percentage=progress_pct,
                )
            )
        return items

    async def get_topic_detail(
        self, roadmap_id: uuid.UUID, topic_id: uuid.UUID, current_user: Optional[User] = None
    ) -> RoadmapTopicDetailRead:
        topic = await self.repo.get_topic(topic_id)
        if not topic or topic.stage.roadmap_id != roadmap_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")

        completed_topic_ids: Set[uuid.UUID] = set()
        if current_user:
            completed_topic_ids = await self.repo.get_user_completed_topic_ids(current_user.id)

        is_completed = topic.id in completed_topic_ids

        # Fetch prerequisites with titles and user completion status
        prereqs_info: List[PrerequisiteInfo] = []
        for p in topic.prerequisites:
            prereq_topic = await self.repo.get_topic(p.prerequisite_topic_id)
            prereqs_info.append(
                PrerequisiteInfo(
                    topic_id=p.topic_id,
                    prerequisite_topic_id=p.prerequisite_topic_id,
                    title=prereq_topic.title if prereq_topic else "Prerequisite Topic",
                    is_completed=p.prerequisite_topic_id in completed_topic_ids,
                )
            )

        # Check if topic is unlocked
        is_unlocked = all(p.is_completed for p in prereqs_info)

        # Format resources; for course/lesson references, verify user's access
        resources_read: List[RoadmapResourceRead] = []
        for r in topic.resources:
            resources_read.append(
                RoadmapResourceRead(
                    id=r.id,
                    topic_id=r.topic_id,
                    resource_type=r.resource_type,
                    title=r.title,
                    url=r.url,
                    content=r.content,
                    course_id=r.course_id,
                    lesson_id=r.lesson_id,
                    lab_id=r.lab_id,
                    order_index=r.order_index,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                )
            )

        return RoadmapTopicDetailRead(
            id=topic.id,
            stage_id=topic.stage_id,
            title=topic.title,
            slug=topic.slug,
            description=topic.description,
            order_index=topic.order_index,
            estimated_minutes=topic.estimated_minutes,
            is_published=topic.is_published,
            is_completed=is_completed,
            is_unlocked=is_unlocked,
            prerequisites_count=len(prereqs_info),
            resources_count=len(resources_read),
            learning_objectives=topic.learning_objectives or [],
            resources=resources_read,
            prerequisites=prereqs_info,
        )

    async def complete_topic(
        self, roadmap_id: uuid.UUID, topic_id: uuid.UUID, current_user: User
    ) -> TopicProgressResponse:
        topic = await self.repo.get_topic(topic_id)
        if not topic or topic.stage.roadmap_id != roadmap_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")

        # Ensure user is enrolled
        await self.repo.enroll_user(current_user.id, roadmap_id)

        # Validate prerequisites: topic cannot be completed if any prerequisite is uncompleted
        completed_ids = await self.repo.get_user_completed_topic_ids(current_user.id)
        prereqs = await self.repo.get_prerequisites_for_topic(topic_id)
        missing_prereqs = [p for p in prereqs if p.prerequisite_topic_id not in completed_ids]

        if missing_prereqs:
            missing_titles = [
                p.prerequisite_topic.title if p.prerequisite_topic else str(p.prerequisite_topic_id)
                for p in missing_prereqs
            ]
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ushbu mavzuni yakunlashdan avval uning quyidagi prerequisite mavzularini bajarishingiz shart: {', '.join(missing_titles)}",
            )

        # Mark topic as completed
        await self.repo.complete_topic(current_user.id, topic_id)
        completed_ids.add(topic_id)

        # Recalculate stage progress
        stage = await self.repo.get_stage(topic.stage_id)
        stage_topics = stage.topics if stage else []
        stage_total = len([t for t in stage_topics if t.is_published])
        stage_comp = len([t for t in stage_topics if t.is_published and t.id in completed_ids])
        stage_pct = min(100, int((stage_comp / stage_total) * 100)) if stage_total > 0 else 0

        # Recalculate roadmap progress
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        all_rm_topics = [
            t for s in (roadmap.stages if roadmap else []) for t in s.topics if t.is_published
        ]
        rm_total = len(all_rm_topics)
        rm_comp = len([t for t in all_rm_topics if t.id in completed_ids])
        rm_pct = min(100, int((rm_comp / rm_total) * 100)) if rm_total > 0 else 0
        is_rm_completed = (rm_comp == rm_total and rm_total > 0)

        # Update persistent progress records
        await self.repo.update_roadmap_progress(
            user_id=current_user.id,
            roadmap_id=roadmap_id,
            current_stage_id=topic.stage_id,
            progress_percentage=rm_pct,
            is_completed=is_rm_completed,
        )

        return TopicProgressResponse(
            success=True,
            topic_id=topic_id,
            roadmap_id=roadmap_id,
            stage_id=topic.stage_id,
            is_completed=True,
            stage_progress_percentage=stage_pct,
            roadmap_progress_percentage=rm_pct,
            is_roadmap_completed=is_rm_completed,
            completed_topics_count=rm_comp,
            total_topics_count=rm_total,
            message="Mavzu muvaffaqiyatli yakunlandi va progress yangilandi",
        )

    # =========================================================================
    # Admin / Instructor Authoring & Management
    # =========================================================================

    async def create_roadmap(self, payload: RoadmapCreate, current_user: User) -> Roadmap:
        # Check slug uniqueness
        existing = await self.repo.get_by_id_or_slug(payload.slug)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"'{payload.slug}' nomli slug bilan roadmap allaqachon mavjud",
            )
        return await self.repo.create_roadmap(payload, creator_id=current_user.id)

    async def update_roadmap(
        self, roadmap_id: uuid.UUID, payload: RoadmapUpdate, current_user: User
    ) -> Roadmap:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")

        self._verify_roadmap_ownership_or_admin(roadmap, current_user)

        if payload.slug and payload.slug != roadmap.slug:
            existing = await self.repo.get_by_id_or_slug(payload.slug)
            if existing and existing.id != roadmap_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"'{payload.slug}' nomli slug bilan roadmap allaqachon mavjud",
                )

        updated = await self.repo.update_roadmap(roadmap_id, payload)
        return updated or roadmap

    async def delete_roadmap(self, roadmap_id: uuid.UUID, current_user: User) -> None:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.delete_roadmap(roadmap_id)

    async def set_published_status(
        self, roadmap_id: uuid.UUID, is_published: bool, current_user: User
    ) -> Roadmap:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.update_roadmap(roadmap_id, RoadmapUpdate(is_published=is_published))

    async def set_archived_status(
        self, roadmap_id: uuid.UUID, is_archived: bool, current_user: User
    ) -> Roadmap:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.update_roadmap(roadmap_id, RoadmapUpdate(is_archived=is_archived))

    # Stage management
    async def create_stage(
        self, roadmap_id: uuid.UUID, payload: RoadmapStageCreate, current_user: User
    ) -> RoadmapStage:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.create_stage(roadmap_id, payload)

    async def update_stage(
        self, stage_id: uuid.UUID, payload: RoadmapStageUpdate, current_user: User
    ) -> RoadmapStage:
        stage = await self.repo.get_stage(stage_id)
        if not stage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bosqich (stage) topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.update_stage(stage_id, payload)

    async def delete_stage(self, stage_id: uuid.UUID, current_user: User) -> None:
        stage = await self.repo.get_stage(stage_id)
        if not stage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bosqich (stage) topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.delete_stage(stage_id)

    async def reorder_stages(
        self, roadmap_id: uuid.UUID, items: List[ReorderItem], current_user: User
    ) -> None:
        roadmap = await self.repo.get_by_id_or_slug(str(roadmap_id))
        if not roadmap:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap topilmadi")
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.reorder_stages(roadmap_id, items)

    # Topic management
    async def create_topic(
        self, stage_id: uuid.UUID, payload: RoadmapTopicCreate, current_user: User
    ) -> RoadmapTopic:
        stage = await self.repo.get_stage(stage_id)
        if not stage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bosqich (stage) topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.create_topic(stage_id, payload)

    async def update_topic(
        self, topic_id: uuid.UUID, payload: RoadmapTopicUpdate, current_user: User
    ) -> RoadmapTopic:
        topic = await self.repo.get_topic(topic_id)
        if not topic:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(topic.stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.update_topic(topic_id, payload)

    async def delete_topic(self, topic_id: uuid.UUID, current_user: User) -> None:
        topic = await self.repo.get_topic(topic_id)
        if not topic:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(topic.stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.delete_topic(topic_id)

    async def reorder_topics(
        self, stage_id: uuid.UUID, items: List[ReorderItem], current_user: User
    ) -> None:
        stage = await self.repo.get_stage(stage_id)
        if not stage:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bosqich topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.reorder_topics(stage_id, items)

    # Resource management
    async def add_resource(
        self, topic_id: uuid.UUID, payload: RoadmapResourceCreate, current_user: User
    ) -> RoadmapResource:
        topic = await self.repo.get_topic(topic_id)
        if not topic:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(topic.stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        return await self.repo.add_resource(topic_id, payload)

    async def delete_resource(
        self, topic_id: uuid.UUID, resource_id: uuid.UUID, current_user: User
    ) -> None:
        topic = await self.repo.get_topic(topic_id)
        if not topic:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(topic.stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.delete_resource(resource_id)

    # Prerequisite management & Circular dependency detection
    async def add_prerequisite(
        self, topic_id: uuid.UUID, prerequisite_topic_id: uuid.UUID, current_user: User
    ) -> RoadmapPrerequisite:
        if topic_id == prerequisite_topic_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mavzu o'z-o'ziga prerequisite bo'la olmaydi",
            )

        topic = await self.repo.get_topic(topic_id)
        if not topic:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")

        prereq_topic = await self.repo.get_topic(prerequisite_topic_id)
        if not prereq_topic:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prerequisite qilib belgilanayotgan mavzu topilmadi",
            )

        roadmap = await self.repo.get_by_id_or_slug(str(topic.stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)

        # Check if prerequisite already exists
        existing_prereqs = await self.repo.get_prerequisites_for_topic(topic_id)
        if any(p.prerequisite_topic_id == prerequisite_topic_id for p in existing_prereqs):
            return [p for p in existing_prereqs if p.prerequisite_topic_id == prerequisite_topic_id][0]

        # Circular dependency validation (Cycle detection via DFS)
        # We check if `topic_id` is reachable from `prerequisite_topic_id` in the existing prerequisite graph.
        # Edge A -> B means A requires B (B must be completed before A).
        # If prerequisite_topic_id already requires topic_id (directly or indirectly), adding topic_id -> prerequisite_topic_id
        # creates a cycle!
        graph = await self.repo.get_all_prerequisites_graph()

        visited = set()
        queue = [prerequisite_topic_id]
        while queue:
            curr = queue.pop(0)
            if curr == topic_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Aylana (circular) prerequisite bog'liqligi aniqlandi: bir-biriga bog'langan mavzular zanjiri mumkin emas.",
                )
            if curr not in visited:
                visited.add(curr)
                queue.extend(graph.get(curr, []))

        return await self.repo.add_prerequisite(topic_id, prerequisite_topic_id)

    async def remove_prerequisite(
        self, topic_id: uuid.UUID, prerequisite_topic_id: uuid.UUID, current_user: User
    ) -> None:
        topic = await self.repo.get_topic(topic_id)
        if not topic:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mavzu topilmadi")
        roadmap = await self.repo.get_by_id_or_slug(str(topic.stage.roadmap_id))
        self._verify_roadmap_ownership_or_admin(roadmap, current_user)
        await self.repo.remove_prerequisite(topic_id, prerequisite_topic_id)
