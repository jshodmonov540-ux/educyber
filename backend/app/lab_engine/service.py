from datetime import datetime, timezone, timedelta
import logging
from typing import Optional, List, Dict, Any
import uuid
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.lab import Lab, LabSession, LabSessionEvent, LabWorker, LabSessionStatus, LabStatus
from backend.app.models.user import User, UserRole
from backend.app.repositories.lab_repo import LabRepository
from backend.app.schemas.lab_config import verify_flag_submission, FlagConfig
from backend.app.lab_engine.docker_client import docker_client_wrapper
from backend.app.lab_engine.provisioner import DockerProvisioner
from backend.app.lab_engine.cleaner import DockerCleaner
from backend.app.lab_engine.token_manager import SessionTokenManager
from backend.app.lab_engine.repository import LabEngineRepository
from backend.app.lab_engine.schemas import (
    SessionDetailResponse,
    SessionAccessTokenResponse,
    SessionFlagVerifyResponse,
    LabEngineHealthResponse,
    LabWorkerResponse,
)

logger = logging.getLogger("educyber.lab_engine.service")


class DockerLabEngineService:
    VALID_TRANSITIONS = {
        LabSessionStatus.PENDING.value: [
            LabSessionStatus.PROVISIONING.value,
            LabSessionStatus.FAILED.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.PROVISIONING.value: [
            LabSessionStatus.STARTING.value,
            LabSessionStatus.FAILED.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.STARTING.value: [
            LabSessionStatus.RUNNING.value,
            LabSessionStatus.FAILED.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.RUNNING.value: [
            LabSessionStatus.STOPPING.value,
            LabSessionStatus.EXPIRED.value,
            LabSessionStatus.FAILED.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.STOPPING.value: [
            LabSessionStatus.STOPPED.value,
            LabSessionStatus.FAILED.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.STOPPED.value: [
            LabSessionStatus.STARTING.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.FAILED.value: [
            LabSessionStatus.PROVISIONING.value,
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.EXPIRED.value: [
            LabSessionStatus.TERMINATED.value,
        ],
        LabSessionStatus.TERMINATED.value: [],
    }

    @classmethod
    def _validate_transition(cls, current_status: str, target_status: str) -> None:
        if current_status == target_status:
            return
        allowed = cls.VALID_TRANSITIONS.get(current_status, [])
        if target_status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Noto'g'ri holat o'tishi: '{current_status}' dan '{target_status}' ga o'tib bo'lmaydi."
            )

    @classmethod
    async def _transition_status(
        cls,
        db: AsyncSession,
        session: LabSession,
        target_status: str,
        event_type: str,
        message: Optional[str] = None,
        metadata_json: Optional[dict] = None
    ) -> LabSession:
        prev_status = session.status
        cls._validate_transition(prev_status, target_status)
        session.status = target_status
        await LabEngineRepository.update_session(db, session)
        await LabEngineRepository.create_event(
            db,
            session_id=session.id,
            from_status=prev_status,
            to_status=target_status,
            event_type=event_type,
            message=message,
            metadata_json=metadata_json,
        )
        return session

    @classmethod
    async def start_session(
        cls,
        db: AsyncSession,
        user: User,
        lab_id: uuid.UUID,
        custom_timeout_minutes: Optional[int] = None
    ) -> LabSession:
        # 1. Verify lab exists
        lab = await LabRepository.get_by_id(db, lab_id)
        if not lab:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya topilmadi")

        if not lab.is_published or lab.status != LabStatus.PUBLISHED.value or lab.is_archived:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Laboratoriya chop etilmagan yoki arxivlangan, sessiya ochib bo'lmaydi"
            )

        # 2. Check if user already has an active session for THIS lab
        existing_active = await LabEngineRepository.get_active_session_for_user_and_lab(db, user.id, lab_id)
        if existing_active:
            # If already running or provisioning, return it idempotently
            if existing_active.status in [LabSessionStatus.RUNNING.value, LabSessionStatus.PROVISIONING.value, LabSessionStatus.STARTING.value]:
                return existing_active

        # 3. Check student concurrent session limit via centralized EntitlementService
        if user.role == UserRole.STUDENT:
            from backend.app.monetization.entitlements import EntitlementService
            active_count = await LabEngineRepository.get_user_active_sessions_count(db, user.id)
            try:
                await EntitlementService(db).check_lab_launch_quota(user, active_count)
            except PermissionError as e:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=str(e),
                )

        # 4. Resolve worker
        worker = await LabEngineRepository.get_best_available_worker(db)
        if not worker:
            worker = await LabEngineRepository.get_or_create_worker(
                db,
                worker_id="worker-default-01",
                hostname="local-node",
                ip_address="127.0.0.1",
                daemon_connected=docker_client_wrapper.is_daemon_connected,
                docker_version=docker_client_wrapper.get_daemon_info().get("version")
            )

        # Calculate session expiration
        duration_minutes = custom_timeout_minutes or lab.estimated_time_minutes or 60
        duration_minutes = max(15, min(duration_minutes, 180))
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=duration_minutes)

        # 5. Create session in PENDING state
        session = LabSession(
            user_id=user.id,
            lab_id=lab.id,
            lab_version=lab.version,
            status=LabSessionStatus.PENDING.value,
            worker_id=worker.worker_id,
            expires_at=expires_at,
            configuration_snapshot=lab.config,
        )
        session = await LabEngineRepository.create_session(db, session)
        await LabEngineRepository.create_event(
            db,
            session_id=session.id,
            from_status=None,
            to_status=LabSessionStatus.PENDING.value,
            event_type="SESSION_REQUESTED",
            message=f"Session requested for lab '{lab.title}' (v{lab.version})",
        )

        # 6. Execute provisioning workflow
        try:
            # PENDING -> PROVISIONING
            session = await cls._transition_status(
                db,
                session,
                LabSessionStatus.PROVISIONING.value,
                event_type="PROVISIONING_STARTED",
                message="Allocating isolated network and container resources",
            )

            provision_result = DockerProvisioner.provision_session(
                session_id=session.id,
                lab_config=lab.config,
                worker_id=worker.worker_id,
            )

            session.docker_container_id = provision_result["docker_container_id"]
            session.docker_network_id = provision_result["docker_network_id"]
            session.ip_address = provision_result["ip_address"]
            session.port = provision_result["port"]
            session.connection_details = provision_result["connection_details"]

            # PROVISIONING -> STARTING
            session = await cls._transition_status(
                db,
                session,
                LabSessionStatus.STARTING.value,
                event_type="CONTAINER_STARTING",
                message="Container created, initializing services",
            )

            # Generate short-lived HMAC access token
            token = SessionTokenManager.generate_token(str(session.id), str(user.id))
            session.access_token = token
            session.access_url = f"http://{session.ip_address}:{session.port}?token={token}"
            session.started_at = datetime.now(timezone.utc)

            # STARTING -> RUNNING
            session = await cls._transition_status(
                db,
                session,
                LabSessionStatus.RUNNING.value,
                event_type="SESSION_RUNNING",
                message=f"Lab is online and accessible at port {session.port}",
                metadata_json={"port": session.port, "host": session.ip_address},
            )

            # Increment worker session count
            worker.current_sessions_count += 1
            await db.commit()

            return session

        except Exception as e:
            logger.error(f"[DockerLabEngineService] Failed to start lab session {session.id}: {e}", exc_info=True)
            session.status = LabSessionStatus.FAILED.value
            session.failure_reason = str(e)
            await LabEngineRepository.update_session(db, session)
            await LabEngineRepository.create_event(
                db,
                session_id=session.id,
                from_status=session.status,
                to_status=LabSessionStatus.FAILED.value,
                event_type="PROVISIONING_FAILED",
                message=f"Error provisioning session: {str(e)}",
            )
            # Cleanup any partial docker resources
            await DockerCleaner.cleanup_session_resources(session)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Laboratoriyani ishga tushirishda xatolik yuz berdi: {str(e)}"
            )

    @classmethod
    async def get_session(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID
    ) -> LabSession:
        session = await LabEngineRepository.get_session_by_id(db, session_id)
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Laboratoriya sessiyasi topilmadi")

        # Student isolation check
        if user.role == UserRole.STUDENT and session.user_id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ushbu sessiyaga kirish huquqingiz yo'q")

        # Update stats if running
        if session.status == LabSessionStatus.RUNNING.value and session.docker_container_id:
            stats = docker_client_wrapper.get_container_stats(session.docker_container_id)
            session.cpu_usage_percent = stats.get("cpu_percent", 0.0)
            session.memory_usage_mb = stats.get("memory_mb", 0.0)

        return session

    @classmethod
    async def stop_session(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID
    ) -> LabSession:
        session = await cls.get_session(db, user, session_id)

        if session.status != LabSessionStatus.RUNNING.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Faqat ishlayotgan (RUNNING) sessiyani to'xtatish mumkin. Joriy holat: {session.status}"
            )

        # RUNNING -> STOPPING
        session = await cls._transition_status(
            db,
            session,
            LabSessionStatus.STOPPING.value,
            event_type="STOP_REQUESTED",
            message="Stopping lab container",
        )

        docker_client_wrapper.stop_container(session.docker_container_id)

        # STOPPING -> STOPPED
        session = await cls._transition_status(
            db,
            session,
            LabSessionStatus.STOPPED.value,
            event_type="SESSION_STOPPED",
            message="Container stopped successfully",
        )
        return session

    @classmethod
    async def restart_session(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID
    ) -> LabSession:
        session = await cls.get_session(db, user, session_id)

        if session.status != LabSessionStatus.STOPPED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Faqat to'xtatilgan (STOPPED) sessiyani qayta ishga tushirish mumkin. Joriy holat: {session.status}"
            )

        # STOPPED -> STARTING
        session = await cls._transition_status(
            db,
            session,
            LabSessionStatus.STARTING.value,
            event_type="RESTART_REQUESTED",
            message="Restarting stopped lab container",
        )

        docker_client_wrapper.restart_container(session.docker_container_id)

        # STARTING -> RUNNING
        session = await cls._transition_status(
            db,
            session,
            LabSessionStatus.RUNNING.value,
            event_type="SESSION_RUNNING",
            message="Container restarted and running",
        )
        return session

    @classmethod
    async def terminate_session(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID
    ) -> LabSession:
        session = await cls.get_session(db, user, session_id)

        if session.status == LabSessionStatus.TERMINATED.value:
            return session

        return await DockerCleaner.terminate_session(
            db,
            session,
            reason=f"Terminated by user {user.email} ({user.role})"
        )

    @classmethod
    async def extend_session(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID,
        minutes: int = 30
    ) -> LabSession:
        session = await cls.get_session(db, user, session_id)

        if session.status not in [LabSessionStatus.RUNNING.value, LabSessionStatus.STOPPED.value]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Faqat faol sessiya muddatini uzaytirish mumkin."
            )

        now = datetime.now(timezone.utc)
        curr_exp = session.expires_at.replace(tzinfo=timezone.utc) if session.expires_at.tzinfo is None else session.expires_at
        base_time = max(now, curr_exp)
        new_expires_at = base_time + timedelta(minutes=minutes)

        # Max total ceiling 4 hours from creation
        c_at = session.created_at.replace(tzinfo=timezone.utc) if session.created_at.tzinfo is None else session.created_at
        max_allowed = c_at + timedelta(hours=4)
        if new_expires_at > max_allowed:
            new_expires_at = max_allowed

        session.expires_at = new_expires_at
        await LabEngineRepository.update_session(db, session)
        await LabEngineRepository.create_event(
            db,
            session_id=session.id,
            from_status=session.status,
            to_status=session.status,
            event_type="SESSION_EXTENDED",
            message=f"Session extended by {minutes} minutes until {new_expires_at.isoformat()}",
        )
        return session

    @classmethod
    async def get_session_access(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID
    ) -> SessionAccessTokenResponse:
        session = await cls.get_session(db, user, session_id)

        if session.status != LabSessionStatus.RUNNING.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Sessiya ishlayotgan holatda emas. Kirish imkoni yo'q."
            )

        token = SessionTokenManager.generate_token(str(session.id), str(user.id), expires_delta_seconds=3600)
        access_url = f"http://{session.ip_address}:{session.port}?token={token}"

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=3600)

        return SessionAccessTokenResponse(
            access_token=token,
            token_type="Bearer",
            expires_at=expires_at,
            access_url=access_url,
            session_id=session.id,
        )

    @classmethod
    async def verify_flag(
        cls,
        db: AsyncSession,
        user: User,
        session_id: uuid.UUID,
        task_id: str,
        flag_input: str
    ) -> SessionFlagVerifyResponse:
        session = await cls.get_session(db, user, session_id)

        if session.status in [LabSessionStatus.EXPIRED.value, LabSessionStatus.TERMINATED.value]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Sessiya muddati tugagan yoki yakunlangan. Bayroq topshirib bo'lmaydi."
            )

        config = session.configuration_snapshot or {}
        tasks = config.get("tasks") or []

        matched_task = None
        for t in tasks:
            if str(t.get("id")) == str(task_id):
                matched_task = t
                break

        if not matched_task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bunday topshiriq (task) topilmadi")

        flags_list = matched_task.get("flags") or []
        if not flags_list and matched_task.get("flag"):
            flags_list = [matched_task["flag"]]

        is_correct = False
        for f_data in flags_list:
            if isinstance(f_data, dict):
                f_dict = dict(f_data)
                f_dict.setdefault("id", "flag-auto")
                flag_obj = FlagConfig(**f_dict)
            else:
                flag_obj = f_data
            if verify_flag_submission(flag_input, flag_obj):
                is_correct = True
                break

        points = matched_task.get("points", 10) if is_correct else 0
        message = "Tabriklaymiz! Bayroq to'g'ri topildi." if is_correct else "Noto'g'ri bayroq. Qayta urinib ko'ring."

        # Audit event
        await LabEngineRepository.create_event(
            db,
            session_id=session.id,
            from_status=session.status,
            to_status=session.status,
            event_type="FLAG_SUBMITTED",
            message=f"Flag submitted for task {task_id}. Correct: {is_correct}",
            metadata_json={"task_id": task_id, "correct": is_correct, "points": points},
        )

        return SessionFlagVerifyResponse(
            correct=is_correct,
            points_awarded=points,
            message=message,
            task_id=task_id,
        )

    @classmethod
    async def get_health(cls, db: AsyncSession) -> LabEngineHealthResponse:
        daemon_info = docker_client_wrapper.get_daemon_info()
        workers = await LabEngineRepository.list_workers(db)

        total_cap = sum(w.max_concurrent_sessions for w in workers) if workers else 10
        used_cap = sum(w.current_sessions_count for w in workers) if workers else 0
        active_workers = len([w for w in workers if w.status == "active"])

        status_str = "healthy" if daemon_info.get("connected") else "operational_simulation"

        return LabEngineHealthResponse(
            status=status_str,
            daemon_connected=daemon_info.get("connected", False),
            docker_version=daemon_info.get("version"),
            active_workers_count=active_workers,
            active_sessions_count=used_cap,
            total_capacity=total_cap,
            used_capacity=used_cap,
            execution_mode=daemon_info.get("execution_mode", "REAL_DOCKER"),
            simulation_mode=docker_client_wrapper.is_simulation_mode,
            is_simulated=daemon_info.get("is_simulated", False),
            message="Docker Lab Engine operational. Real Docker isolation active." if daemon_info.get("connected") else "Docker daemon not reachable on host. Safe sandbox simulation active.",
        )
