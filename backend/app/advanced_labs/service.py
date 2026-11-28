from datetime import datetime, timezone
from typing import Optional, List, Dict, Set
import uuid
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.user import User, UserRole
from backend.app.models.advanced_lab import (
    AdvancedLab,
    AdvancedLabStage,
    AdvancedLabTask,
    AdvancedLabHint,
    AdvancedLabProgress,
    AdvancedLabAttempt,
    AdvancedLabHintUnlock,
    AdvancedLabTaskCompletion,
    AdvancedLabStageCompletion,
    AdvancedLabCategory,
    AdvancedLabEnvType,
)
from backend.app.advanced_labs.security import hash_flag, verify_flag_hmac, flag_rate_limiter
from backend.app.advanced_labs.schemas import (
    AdvancedLabSummaryResponse,
    AdvancedLabDetailResponse,
    AdvancedLabStageView,
    AdvancedLabTaskView,
    AdvancedLabHintView,
    AdvancedLabStartResponse,
    FlagSubmitResponse,
    HintUnlockResponse,
    AdvancedLabResultResponse,
    AdvancedLabCreateRequest,
    AdvancedLabUpdateRequest,
    StageCreateInput,
    StageUpdateRequest,
    TaskCreateInput,
    TaskUpdateRequest,
    HintCreateInput,
    HintUpdateRequest,
)


class AdvancedLabService:
    """Core domain service for Phase 9 Multi-Stage Advanced Labs."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_labs(
        self,
        user: Optional[User] = None,
        category: Optional[str] = None,
        difficulty: Optional[str] = None,
        search: Optional[str] = None,
        include_inactive: bool = False,
    ) -> List[AdvancedLabSummaryResponse]:
        stmt = select(AdvancedLab)
        if not include_inactive:
            stmt = stmt.where(AdvancedLab.is_active == True)  # noqa: E712
        if category:
            stmt = stmt.where(AdvancedLab.category == category)
        if difficulty:
            stmt = stmt.where(AdvancedLab.difficulty == difficulty)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                (AdvancedLab.title.ilike(pattern)) | (AdvancedLab.description.ilike(pattern))
            )
        stmt = stmt.order_by(AdvancedLab.created_at.desc())

        res = await self.db.execute(stmt)
        labs = list(res.scalars().all())

        progress_map: Dict[uuid.UUID, AdvancedLabProgress] = {}
        if user and labs:
            p_res = await self.db.execute(
                select(AdvancedLabProgress).where(
                    AdvancedLabProgress.user_id == user.id,
                    AdvancedLabProgress.lab_id.in_([l.id for l in labs]),
                )
            )
            for p in p_res.scalars().all():
                progress_map[p.lab_id] = p

        out: List[AdvancedLabSummaryResponse] = []
        for lab in labs:
            prog = progress_map.get(lab.id)
            out.append(
                AdvancedLabSummaryResponse(
                    id=lab.id,
                    slug=lab.slug,
                    title=lab.title,
                    description=lab.description,
                    category=lab.category,
                    difficulty=lab.difficulty,
                    estimated_minutes=lab.estimated_minutes,
                    environment_type=lab.environment_type,
                    max_score=lab.max_score,
                    is_active=lab.is_active,
                    user_status=prog.status if prog else None,
                    user_score=prog.score if prog else 0,
                )
            )
        return out

    async def _load_lab_tree(self, slug_or_id: str) -> Optional[AdvancedLab]:
        stmt = (
            select(AdvancedLab)
            .options(
                selectinload(AdvancedLab.stages)
                .selectinload(AdvancedLabStage.tasks)
                .selectinload(AdvancedLabTask.hints)
            )
        )
        try:
            lab_uuid = uuid.UUID(slug_or_id)
            stmt = stmt.where(AdvancedLab.id == lab_uuid)
        except ValueError:
            stmt = stmt.where(AdvancedLab.slug == slug_or_id)

        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_lab_detail(
        self,
        slug_or_id: str,
        user: Optional[User] = None,
        admin_preview: bool = False,
    ) -> AdvancedLabDetailResponse:
        lab = await self._load_lab_tree(slug_or_id)
        if not lab:
            raise ValueError("Kengaytirilgan laboratoriya topilmadi.")
        if not lab.is_active and not admin_preview:
            raise ValueError("Kengaytirilgan laboratoriya faol emas.")

        prog: Optional[AdvancedLabProgress] = None
        completed_task_ids: Set[uuid.UUID] = set()
        unlocked_hint_ids: Set[uuid.UUID] = set()
        attempts_by_task: Dict[uuid.UUID, int] = {}

        if user:
            p_res = await self.db.execute(
                select(AdvancedLabProgress).where(
                    AdvancedLabProgress.user_id == user.id,
                    AdvancedLabProgress.lab_id == lab.id,
                )
            )
            prog = p_res.scalar_one_or_none()

            if prog:
                tc_res = await self.db.execute(
                    select(AdvancedLabTaskCompletion.task_id).where(
                        AdvancedLabTaskCompletion.progress_id == prog.id
                    )
                )
                completed_task_ids = set(tc_res.scalars().all())

                hu_res = await self.db.execute(
                    select(AdvancedLabHintUnlock.hint_id).where(
                        AdvancedLabHintUnlock.progress_id == prog.id
                    )
                )
                unlocked_hint_ids = set(hu_res.scalars().all())

                att_res = await self.db.execute(
                    select(AdvancedLabAttempt.task_id, func.count(AdvancedLabAttempt.id))
                    .where(AdvancedLabAttempt.progress_id == prog.id)
                    .group_by(AdvancedLabAttempt.task_id)
                )
                attempts_by_task = {row[0]: row[1] for row in att_res.all()}

        stages_view: List[AdvancedLabStageView] = []
        prev_stage_completed = True

        for stage in sorted(lab.stages, key=lambda s: s.order_index):
            stage_unlocked = admin_preview or (not stage.requires_previous_stage) or prev_stage_completed
            required_tasks = [t for t in stage.tasks if t.is_required]
            stage_completed = all(t.id in completed_task_ids for t in required_tasks) if required_tasks else True

            tasks_view: List[AdvancedLabTaskView] = []
            for task in sorted(stage.tasks, key=lambda t: t.order_index):
                hints_view: List[AdvancedLabHintView] = []
                prev_hint_unlocked = True
                for hint in sorted(task.hints, key=lambda h: h.order_index):
                    is_hint_unlocked = admin_preview or (hint.id in unlocked_hint_ids)
                    is_hint_avail = stage_unlocked and ((not hint.requires_previous_hint) or prev_hint_unlocked)
                    hints_view.append(
                        AdvancedLabHintView(
                            id=hint.id,
                            order_index=hint.order_index,
                            point_penalty=hint.point_penalty,
                            requires_previous_hint=hint.requires_previous_hint,
                            is_unlocked=is_hint_unlocked,
                            is_available=is_hint_avail,
                            content=hint.content if is_hint_unlocked else None,
                        )
                    )
                    prev_hint_unlocked = is_hint_unlocked

                tasks_view.append(
                    AdvancedLabTaskView(
                        id=task.id,
                        order_index=task.order_index,
                        title=task.title,
                        description=task.description if stage_unlocked else "Oldingi bosqichni yakunlaganingizdan so'ng ochiladi.",
                        points=task.points,
                        flag_format_hint=task.flag_format_hint,
                        is_required=task.is_required,
                        is_completed=task.id in completed_task_ids,
                        attempts_used=attempts_by_task.get(task.id, 0),
                        max_attempts=lab.max_flag_attempts_per_task,
                        hints=hints_view if stage_unlocked else [],
                    )
                )

            stages_view.append(
                AdvancedLabStageView(
                    id=stage.id,
                    order_index=stage.order_index,
                    title=stage.title,
                    description=stage.description,
                    stage_completion_bonus=stage.stage_completion_bonus,
                    requires_previous_stage=stage.requires_previous_stage,
                    is_unlocked=stage_unlocked,
                    is_completed=stage_completed,
                    tasks=tasks_view,
                )
            )
            prev_stage_completed = stage_completed

        return AdvancedLabDetailResponse(
            id=lab.id,
            slug=lab.slug,
            title=lab.title,
            description=lab.description,
            scenario=lab.scenario,
            category=lab.category,
            difficulty=lab.difficulty,
            estimated_minutes=lab.estimated_minutes,
            learning_objectives=lab.learning_objectives or [],
            prerequisites=lab.prerequisites or [],
            environment_type=lab.environment_type,
            linked_lab_id=lab.linked_lab_id,
            max_score=lab.max_score,
            completion_bonus=lab.completion_bonus,
            max_flag_attempts_per_task=lab.max_flag_attempts_per_task,
            incorrect_attempt_penalty=lab.incorrect_attempt_penalty,
            is_active=lab.is_active,
            progress_id=prog.id if prog else None,
            user_status=prog.status if prog else "not_started",
            user_score=prog.score if prog else 0,
            current_stage_order=prog.current_stage_order if prog else 1,
            lab_session_id=prog.lab_session_id if prog else None,
            vm_id=prog.vm_id if prog else None,
            stages=stages_view,
        )

    async def _get_or_create_progress(self, lab: AdvancedLab, user: User) -> AdvancedLabProgress:
        """
        Atomically inserts progress record with PostgreSQL ON CONFLICT DO NOTHING,
        then fetches the existing record. Eliminates first-time concurrent creation IntegrityErrors.
        """
        dialect = self.db.bind.dialect.name if self.db.bind else ""
        if dialect == "postgresql":
            stmt = (
                pg_insert(AdvancedLabProgress)
                .values(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    lab_id=lab.id,
                    current_stage_order=1,
                    score=0,
                    status="in_progress",
                )
                .on_conflict_do_nothing(index_elements=["user_id", "lab_id"])
            )
            await self.db.execute(stmt)
            await self.db.commit()

        res = await self.db.execute(
            select(AdvancedLabProgress).where(
                AdvancedLabProgress.user_id == user.id,
                AdvancedLabProgress.lab_id == lab.id,
            )
        )
        prog = res.scalar_one_or_none()
        if not prog:
            prog = AdvancedLabProgress(
                user_id=user.id,
                lab_id=lab.id,
                current_stage_order=1,
                score=0,
                status="in_progress",
            )
            self.db.add(prog)
            await self.db.commit()
            await self.db.refresh(prog)
        return prog

    async def start_or_resume_lab(self, lab_id: uuid.UUID, user: User) -> AdvancedLabStartResponse:
        from backend.app.monetization.entitlements import EntitlementService
        await EntitlementService(self.db).check_advanced_labs_access(user)

        lab = await self._load_lab_tree(str(lab_id))
        if not lab or not lab.is_active:
            raise ValueError("Kengaytirilgan laboratoriya topilmadi yoki faol emas.")

        prog = await self._get_or_create_progress(lab, user)

        if lab.environment_type == AdvancedLabEnvType.UNAVAILABLE.value:
            return AdvancedLabStartResponse(
                progress_id=prog.id,
                lab_id=lab.id,
                environment_type=lab.environment_type,
                execution_status="UNAVAILABLE",
                is_simulated=False,
                message="Ushbu laboratoriya toifasi uchun talab qilinadigan tashqi infratuzilma (masalan, Windows AD Domain Controller) hozircha ulanmagan.",
            )

        if lab.environment_type == AdvancedLabEnvType.FILE_BASED.value:
            return AdvancedLabStartResponse(
                progress_id=prog.id,
                lab_id=lab.id,
                environment_type=lab.environment_type,
                execution_status="READY",
                is_simulated=False,
                message="Statik / Forensik / OSINT ma'lumotlar to'plami tahlil uchun tayyor.",
            )

        if lab.environment_type == AdvancedLabEnvType.DOCKER.value:
            if not lab.linked_lab_id:
                return AdvancedLabStartResponse(
                    progress_id=prog.id,
                    lab_id=lab.id,
                    environment_type=lab.environment_type,
                    execution_status="UNAVAILABLE",
                    is_simulated=False,
                    message="Docker laboratoriya konfiguratsiyasi bog'lanmagan.",
                )
            from backend.app.lab_engine.service import DockerLabEngineService
            docker_svc = DockerLabEngineService(self.db)
            sess = await docker_svc.start_session(user=user, lab_id=lab.linked_lab_id)
            prog.lab_session_id = sess.id
            await self.db.commit()
            conn = sess.connection_details or {}
            is_sim = bool(conn.get("is_simulated", False))
            return AdvancedLabStartResponse(
                progress_id=prog.id,
                lab_id=lab.id,
                environment_type=lab.environment_type,
                execution_status="SIMULATION" if is_sim else "RUNNING",
                is_simulated=is_sim,
                lab_session_id=sess.id,
                message="Docker laboratoriya muhiti ishga tushirildi.",
            )

        if lab.environment_type == AdvancedLabEnvType.VM.value:
            if not lab.linked_lab_id:
                return AdvancedLabStartResponse(
                    progress_id=prog.id,
                    lab_id=lab.id,
                    environment_type=lab.environment_type,
                    execution_status="UNAVAILABLE",
                    is_simulated=False,
                    message="VM laboratoriya shabloni bog'lanmagan.",
                )
            from backend.app.vm_engine.service import VMLabEngineService
            vm_svc = VMLabEngineService(self.db)
            vm = await vm_svc.provision_vm(user=user, lab_id=lab.linked_lab_id)
            prog.vm_id = vm.id
            await self.db.commit()
            return AdvancedLabStartResponse(
                progress_id=prog.id,
                lab_id=lab.id,
                environment_type=lab.environment_type,
                execution_status="SIMULATION" if vm.is_simulated else "RUNNING",
                is_simulated=vm.is_simulated,
                vm_id=vm.id,
                message="Virtual mashina (VM) laboratoriya muhiti ishga tushirildi.",
            )

        return AdvancedLabStartResponse(
            progress_id=prog.id,
            lab_id=lab.id,
            environment_type=lab.environment_type,
            execution_status="UNAVAILABLE",
            is_simulated=False,
            message="Noma'lum muhit turi.",
        )

    async def submit_flag(
        self,
        lab_id: uuid.UUID,
        task_id: uuid.UUID,
        raw_flag: str,
        user: User,
    ) -> FlagSubmitResponse:
        # 1. Shared atomic Redis rate-limit check (fail-closed)
        await flag_rate_limiter.check_and_record(user.id, task_id)

        lab = await self._load_lab_tree(str(lab_id))
        if not lab or not lab.is_active:
            raise ValueError("Laboratoriya topilmadi yoki faol emas.")

        # Locate task & stage
        target_stage: Optional[AdvancedLabStage] = None
        target_task: Optional[AdvancedLabTask] = None
        for st in lab.stages:
            for t in st.tasks:
                if t.id == task_id:
                    target_stage = st
                    target_task = t
                    break

        if not target_stage or not target_task:
            raise ValueError("Topshiriq ushbu laboratoriyada topilmadi.")

        # 2. Ensure progress exists & lock row for transaction-safe scoring
        await self._get_or_create_progress(lab, user)
        prog_res = await self.db.execute(
            select(AdvancedLabProgress)
            .where(
                AdvancedLabProgress.user_id == user.id,
                AdvancedLabProgress.lab_id == lab.id,
            )
            .with_for_update()
        )
        prog = prog_res.scalar_one()

        # 3. Check already solved (idempotent, no duplicate scoring!)
        existing_comp = await self.db.execute(
            select(AdvancedLabTaskCompletion).where(
                AdvancedLabTaskCompletion.user_id == user.id,
                AdvancedLabTaskCompletion.task_id == task_id,
            )
        )
        if existing_comp.scalar_one_or_none():
            return FlagSubmitResponse(
                correct=True,
                already_solved=True,
                points_delta=0,
                new_score=prog.score,
                message="Bu topshiriq allaqachon bajarilgan (qayta ball berilmaydi).",
            )

        # 4. Enforce stage progression on backend
        tc_res = await self.db.execute(
            select(AdvancedLabTaskCompletion.task_id).where(
                AdvancedLabTaskCompletion.progress_id == prog.id
            )
        )
        completed_task_ids = set(tc_res.scalars().all())

        sorted_stages = sorted(lab.stages, key=lambda s: s.order_index)
        for st in sorted_stages:
            if st.order_index < target_stage.order_index and target_stage.requires_previous_stage:
                req_ids = [t.id for t in st.tasks if t.is_required]
                if not all(rid in completed_task_ids for rid in req_ids):
                    raise PermissionError(
                        f"Avval {st.order_index}-bosqich ({st.title}) topshiriqlarini yakunlashingiz shart."
                    )

        # 5. Enforce max attempts
        att_count_res = await self.db.execute(
            select(func.count(AdvancedLabAttempt.id)).where(
                AdvancedLabAttempt.progress_id == prog.id,
                AdvancedLabAttempt.task_id == task_id,
            )
        )
        att_count = att_count_res.scalar() or 0
        if att_count >= lab.max_flag_attempts_per_task:
            raise PermissionError(
                f"Ushbu topshiriq uchun maksimal urinishlar soni ({lab.max_flag_attempts_per_task}) tugadi."
            )

        # 6. Verify HMAC flag
        is_correct = verify_flag_hmac(
            raw_flag,
            target_task.flag_hash,
            case_insensitive=target_task.case_insensitive,
        )
        submitted_hash = hash_flag(raw_flag, case_insensitive=target_task.case_insensitive)

        if not is_correct:
            penalty = lab.incorrect_attempt_penalty
            prog.score = max(0, prog.score - penalty)
            attempt = AdvancedLabAttempt(
                progress_id=prog.id,
                user_id=user.id,
                task_id=task_id,
                submitted_hash=submitted_hash,
                is_correct=False,
                points_delta=-penalty,
            )
            self.db.add(attempt)
            await self.db.commit()
            return FlagSubmitResponse(
                correct=False,
                points_delta=-penalty,
                new_score=prog.score,
                message="Noto'g'ri bayroq. Qayta urinib ko'ring.",
            )

        # 7. Correct flag: award task points + check stage/lab completion bonuses
        awarded = target_task.points
        bonus = 0

        self.db.add(
            AdvancedLabAttempt(
                progress_id=prog.id,
                user_id=user.id,
                task_id=task_id,
                submitted_hash=submitted_hash,
                is_correct=True,
                points_delta=awarded,
            )
        )
        self.db.add(
            AdvancedLabTaskCompletion(
                progress_id=prog.id,
                user_id=user.id,
                task_id=task_id,
                points_awarded=awarded,
            )
        )
        completed_task_ids.add(task_id)

        # Check stage completion (award stage_completion_bonus AT MOST ONCE per student & stage)
        stage_req_ids = [t.id for t in target_stage.tasks if t.is_required]
        stage_completed = all(rid in completed_task_ids for rid in stage_req_ids) if stage_req_ids else True
        if stage_completed:
            existing_sc = await self.db.execute(
                select(AdvancedLabStageCompletion).where(
                    AdvancedLabStageCompletion.user_id == user.id,
                    AdvancedLabStageCompletion.stage_id == target_stage.id,
                )
            )
            if not existing_sc.scalar_one_or_none():
                self.db.add(
                    AdvancedLabStageCompletion(
                        progress_id=prog.id,
                        user_id=user.id,
                        stage_id=target_stage.id,
                        bonus_awarded=target_stage.stage_completion_bonus,
                    )
                )
                bonus += target_stage.stage_completion_bonus
                prog.current_stage_order = max(prog.current_stage_order, target_stage.order_index + 1)

        # Check full lab completion
        all_req_ids = [t.id for st in sorted_stages for t in st.tasks if t.is_required]
        lab_completed = all(rid in completed_task_ids for rid in all_req_ids)
        if lab_completed and prog.status != "completed":
            bonus += lab.completion_bonus
            prog.status = "completed"
            prog.completed_at = datetime.now(timezone.utc)

        prog.score = min(lab.max_score, prog.score + awarded + bonus)
        await self.db.commit()

        return FlagSubmitResponse(
            correct=True,
            already_solved=False,
            points_delta=awarded,
            bonus_awarded=bonus,
            new_score=prog.score,
            stage_completed=stage_completed,
            lab_completed=lab_completed,
            message="To'g'ri bayroq! Ballar hisobingizga qo'shildi.",
        )

    async def unlock_hint(
        self,
        lab_id: uuid.UUID,
        hint_id: uuid.UUID,
        user: User,
    ) -> HintUnlockResponse:
        lab = await self._load_lab_tree(str(lab_id))
        if not lab or not lab.is_active:
            raise ValueError("Laboratoriya topilmadi yoki faol emas.")

        target_stage: Optional[AdvancedLabStage] = None
        target_task: Optional[AdvancedLabTask] = None
        target_hint: Optional[AdvancedLabHint] = None
        for st in lab.stages:
            for t in st.tasks:
                for h in t.hints:
                    if h.id == hint_id:
                        target_stage = st
                        target_task = t
                        target_hint = h
                        break

        if not target_stage or not target_task or not target_hint:
            raise ValueError("Maslahat (hint) topilmadi.")

        await self._get_or_create_progress(lab, user)
        prog_res = await self.db.execute(
            select(AdvancedLabProgress)
            .where(
                AdvancedLabProgress.user_id == user.id,
                AdvancedLabProgress.lab_id == lab.id,
            )
            .with_for_update()
        )
        prog = prog_res.scalar_one()

        # Idempotent: check if already unlocked (no double penalty!)
        existing_hu = await self.db.execute(
            select(AdvancedLabHintUnlock).where(
                AdvancedLabHintUnlock.user_id == user.id,
                AdvancedLabHintUnlock.hint_id == hint_id,
            )
        )
        if existing_hu.scalar_one_or_none():
            return HintUnlockResponse(
                hint_id=hint_id,
                content=target_hint.content,
                penalty_applied=0,
                already_unlocked=True,
                new_score=prog.score,
            )

        # Enforce stage progression
        tc_res = await self.db.execute(
            select(AdvancedLabTaskCompletion.task_id).where(
                AdvancedLabTaskCompletion.progress_id == prog.id
            )
        )
        completed_task_ids = set(tc_res.scalars().all())
        for st in sorted(lab.stages, key=lambda s: s.order_index):
            if st.order_index < target_stage.order_index and target_stage.requires_previous_stage:
                req_ids = [t.id for t in st.tasks if t.is_required]
                if not all(rid in completed_task_ids for rid in req_ids):
                    raise PermissionError("Oldingi bosqich yakunlanmaguncha ushbu maslahat yopiq.")

        # Enforce hint progression
        if target_hint.requires_previous_hint and target_hint.order_index > 1:
            hu_res = await self.db.execute(
                select(AdvancedLabHintUnlock.hint_id).where(
                    AdvancedLabHintUnlock.progress_id == prog.id
                )
            )
            unlocked_ids = set(hu_res.scalars().all())
            for h in target_task.hints:
                if h.order_index < target_hint.order_index and h.id not in unlocked_ids:
                    raise PermissionError("Avvalgi maslahatni (hint) ochishingiz kerak.")

        penalty = target_hint.point_penalty
        prog.score = max(0, prog.score - penalty)
        self.db.add(
            AdvancedLabHintUnlock(
                progress_id=prog.id,
                user_id=user.id,
                hint_id=hint_id,
                penalty_applied=penalty,
            )
        )
        await self.db.commit()

        return HintUnlockResponse(
            hint_id=hint_id,
            content=target_hint.content,
            penalty_applied=penalty,
            already_unlocked=False,
            new_score=prog.score,
        )

    async def get_lab_result(self, lab_id: uuid.UUID, user: User) -> AdvancedLabResultResponse:
        lab = await self._load_lab_tree(str(lab_id))
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")

        p_res = await self.db.execute(
            select(AdvancedLabProgress).where(
                AdvancedLabProgress.user_id == user.id,
                AdvancedLabProgress.lab_id == lab.id,
            )
        )
        prog = p_res.scalar_one_or_none()
        total_tasks = sum(len(st.tasks) for st in lab.stages)

        if not prog:
            return AdvancedLabResultResponse(
                lab_id=lab.id,
                lab_title=lab.title,
                category=lab.category,
                status="not_started",
                score=0,
                max_score=lab.max_score,
                completed_tasks_count=0,
                total_tasks_count=total_tasks,
                hints_used_count=0,
            )

        tc_count = (
            await self.db.execute(
                select(func.count(AdvancedLabTaskCompletion.id)).where(
                    AdvancedLabTaskCompletion.progress_id == prog.id
                )
            )
        ).scalar() or 0

        hu_count = (
            await self.db.execute(
                select(func.count(AdvancedLabHintUnlock.id)).where(
                    AdvancedLabHintUnlock.progress_id == prog.id
                )
            )
        ).scalar() or 0

        return AdvancedLabResultResponse(
            lab_id=lab.id,
            lab_title=lab.title,
            category=lab.category,
            status=prog.status,
            score=prog.score,
            max_score=lab.max_score,
            completed_tasks_count=tc_count,
            total_tasks_count=total_tasks,
            hints_used_count=hu_count,
            started_at=prog.started_at,
            completed_at=prog.completed_at,
        )

    async def create_lab(self, payload: AdvancedLabCreateRequest, creator: User) -> AdvancedLab:
        if payload.category not in [c.value for c in AdvancedLabCategory]:
            raise ValueError(f"Noto'g'ri kategoriya: {payload.category}")
        if payload.environment_type not in [e.value for e in AdvancedLabEnvType]:
            raise ValueError(f"Noto'g'ri muhit turi: {payload.environment_type}")

        lab = AdvancedLab(
            slug=payload.slug,
            title=payload.title,
            description=payload.description,
            scenario=payload.scenario,
            category=payload.category,
            difficulty=payload.difficulty,
            estimated_minutes=payload.estimated_minutes,
            learning_objectives=payload.learning_objectives,
            prerequisites=payload.prerequisites,
            environment_type=payload.environment_type,
            linked_lab_id=payload.linked_lab_id,
            max_score=payload.max_score,
            completion_bonus=payload.completion_bonus,
            max_flag_attempts_per_task=payload.max_flag_attempts_per_task,
            incorrect_attempt_penalty=payload.incorrect_attempt_penalty,
            is_active=payload.is_active,
            created_by=creator.id,
        )
        self.db.add(lab)
        await self.db.flush()

        for st_in in payload.stages:
            stage = AdvancedLabStage(
                lab_id=lab.id,
                order_index=st_in.order_index,
                title=st_in.title,
                description=st_in.description,
                stage_completion_bonus=st_in.stage_completion_bonus,
                requires_previous_stage=st_in.requires_previous_stage,
            )
            self.db.add(stage)
            await self.db.flush()

            for t_in in st_in.tasks:
                task = AdvancedLabTask(
                    stage_id=stage.id,
                    order_index=t_in.order_index,
                    title=t_in.title,
                    description=t_in.description,
                    points=t_in.points,
                    flag_hash=hash_flag(t_in.flag, case_insensitive=t_in.case_insensitive),
                    case_insensitive=t_in.case_insensitive,
                    flag_format_hint=t_in.flag_format_hint,
                    is_required=t_in.is_required,
                )
                self.db.add(task)
                await self.db.flush()

                for h_in in t_in.hints:
                    hint = AdvancedLabHint(
                        task_id=task.id,
                        order_index=h_in.order_index,
                        content=h_in.content,
                        point_penalty=h_in.point_penalty,
                        requires_previous_hint=h_in.requires_previous_hint,
                    )
                    self.db.add(hint)

        await self.db.commit()
        await self.db.refresh(lab)
        return lab

    async def set_lab_active_status(self, lab_id: uuid.UUID, is_active: bool) -> AdvancedLab:
        res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        lab.is_active = is_active
        await self.db.commit()
        await self.db.refresh(lab)
        return lab

    @staticmethod
    def _verify_manage_permission(lab: AdvancedLab, actor: User) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if actor.role == UserRole.INSTRUCTOR and lab.created_by == actor.id:
            return
        raise PermissionError("Sizda ushbu laboratoriyani tahrirlash huquqi yo'q.")

    async def update_lab(
        self, lab_id: uuid.UUID, payload: AdvancedLabUpdateRequest, actor: User
    ) -> AdvancedLab:
        res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        data = payload.model_dump(exclude_unset=True)
        if "category" in data and data["category"] not in [c.value for c in AdvancedLabCategory]:
            raise ValueError(f"Noto'g'ri kategoriya: {data['category']}")
        if "environment_type" in data and data["environment_type"] not in [e.value for e in AdvancedLabEnvType]:
            raise ValueError(f"Noto'g'ri muhit turi: {data['environment_type']}")

        for k, v in data.items():
            setattr(lab, k, v)
        await self.db.commit()
        await self.db.refresh(lab)
        return lab

    async def add_stage(
        self, lab_id: uuid.UUID, payload: StageCreateInput, actor: User
    ) -> AdvancedLabStage:
        res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        stage = AdvancedLabStage(
            lab_id=lab.id,
            order_index=payload.order_index,
            title=payload.title,
            description=payload.description,
            stage_completion_bonus=payload.stage_completion_bonus,
            requires_previous_stage=payload.requires_previous_stage,
        )
        self.db.add(stage)
        await self.db.flush()

        for t_in in payload.tasks:
            task = AdvancedLabTask(
                stage_id=stage.id,
                order_index=t_in.order_index,
                title=t_in.title,
                description=t_in.description,
                points=t_in.points,
                flag_hash=hash_flag(t_in.flag, case_insensitive=t_in.case_insensitive),
                case_insensitive=t_in.case_insensitive,
                flag_format_hint=t_in.flag_format_hint,
                is_required=t_in.is_required,
            )
            self.db.add(task)
            await self.db.flush()
            for h_in in t_in.hints:
                self.db.add(
                    AdvancedLabHint(
                        task_id=task.id,
                        order_index=h_in.order_index,
                        content=h_in.content,
                        point_penalty=h_in.point_penalty,
                        requires_previous_hint=h_in.requires_previous_hint,
                    )
                )

        await self.db.commit()
        await self.db.refresh(stage)
        return stage

    async def update_stage(
        self, lab_id: uuid.UUID, stage_id: uuid.UUID, payload: StageUpdateRequest, actor: User
    ) -> AdvancedLabStage:
        lab_res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = lab_res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        st_res = await self.db.execute(
            select(AdvancedLabStage).where(
                AdvancedLabStage.id == stage_id,
                AdvancedLabStage.lab_id == lab_id,
            )
        )
        stage = st_res.scalar_one_or_none()
        if not stage:
            raise ValueError("Bosqich ushbu laboratoriyada topilmadi.")

        for k, v in payload.model_dump(exclude_unset=True).items():
            setattr(stage, k, v)
        await self.db.commit()
        await self.db.refresh(stage)
        return stage

    async def reorder_stages(
        self, lab_id: uuid.UUID, stage_ids: List[uuid.UUID], actor: User
    ) -> None:
        lab = await self._load_lab_tree(str(lab_id))
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        existing_map = {st.id: st for st in lab.stages}
        if set(stage_ids) != set(existing_map.keys()) or len(stage_ids) != len(existing_map):
            raise ValueError("Bosqichlar ro'yxati laboratoriyadagi barcha bosqichlarga mos kelishi shart.")

        # Two-phase update to avoid uq_adv_lab_stage_order collisions
        for idx, sid in enumerate(stage_ids, start=1):
            existing_map[sid].order_index = 10000 + idx
        await self.db.flush()

        for idx, sid in enumerate(stage_ids, start=1):
            existing_map[sid].order_index = idx
        await self.db.commit()

    async def add_task(
        self, lab_id: uuid.UUID, stage_id: uuid.UUID, payload: TaskCreateInput, actor: User
    ) -> AdvancedLabTask:
        lab_res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = lab_res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        st_res = await self.db.execute(
            select(AdvancedLabStage).where(
                AdvancedLabStage.id == stage_id,
                AdvancedLabStage.lab_id == lab_id,
            )
        )
        if not st_res.scalar_one_or_none():
            raise ValueError("Bosqich ushbu laboratoriyada topilmadi.")

        task = AdvancedLabTask(
            stage_id=stage_id,
            order_index=payload.order_index,
            title=payload.title,
            description=payload.description,
            points=payload.points,
            flag_hash=hash_flag(payload.flag, case_insensitive=payload.case_insensitive),
            case_insensitive=payload.case_insensitive,
            flag_format_hint=payload.flag_format_hint,
            is_required=payload.is_required,
        )
        self.db.add(task)
        await self.db.flush()
        for h_in in payload.hints:
            self.db.add(
                AdvancedLabHint(
                    task_id=task.id,
                    order_index=h_in.order_index,
                    content=h_in.content,
                    point_penalty=h_in.point_penalty,
                    requires_previous_hint=h_in.requires_previous_hint,
                )
            )
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def update_task(
        self, lab_id: uuid.UUID, task_id: uuid.UUID, payload: TaskUpdateRequest, actor: User
    ) -> AdvancedLabTask:
        lab_res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = lab_res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        t_res = await self.db.execute(
            select(AdvancedLabTask)
            .join(AdvancedLabStage)
            .where(AdvancedLabTask.id == task_id, AdvancedLabStage.lab_id == lab_id)
        )
        task = t_res.scalar_one_or_none()
        if not task:
            raise ValueError("Topshiriq ushbu laboratoriyada topilmadi.")

        data = payload.model_dump(exclude_unset=True)
        new_flag = data.pop("flag", None)
        for k, v in data.items():
            setattr(task, k, v)
        if new_flag is not None:
            task.flag_hash = hash_flag(new_flag, case_insensitive=task.case_insensitive)

        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def add_hint(
        self, lab_id: uuid.UUID, task_id: uuid.UUID, payload: HintCreateInput, actor: User
    ) -> AdvancedLabHint:
        lab_res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = lab_res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        t_res = await self.db.execute(
            select(AdvancedLabTask)
            .join(AdvancedLabStage)
            .where(AdvancedLabTask.id == task_id, AdvancedLabStage.lab_id == lab_id)
        )
        if not t_res.scalar_one_or_none():
            raise ValueError("Topshiriq ushbu laboratoriyada topilmadi.")

        hint = AdvancedLabHint(
            task_id=task_id,
            order_index=payload.order_index,
            content=payload.content,
            point_penalty=payload.point_penalty,
            requires_previous_hint=payload.requires_previous_hint,
        )
        self.db.add(hint)
        await self.db.commit()
        await self.db.refresh(hint)
        return hint

    async def update_hint(
        self, lab_id: uuid.UUID, hint_id: uuid.UUID, payload: HintUpdateRequest, actor: User
    ) -> AdvancedLabHint:
        lab_res = await self.db.execute(select(AdvancedLab).where(AdvancedLab.id == lab_id))
        lab = lab_res.scalar_one_or_none()
        if not lab:
            raise ValueError("Laboratoriya topilmadi.")
        self._verify_manage_permission(lab, actor)

        h_res = await self.db.execute(
            select(AdvancedLabHint)
            .join(AdvancedLabTask)
            .join(AdvancedLabStage)
            .where(AdvancedLabHint.id == hint_id, AdvancedLabStage.lab_id == lab_id)
        )
        hint = h_res.scalar_one_or_none()
        if not hint:
            raise ValueError("Maslahat ushbu laboratoriyada topilmadi.")

        for k, v in payload.model_dump(exclude_unset=True).items():
            setattr(hint, k, v)
        await self.db.commit()
        await self.db.refresh(hint)
        return hint
