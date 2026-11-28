from datetime import datetime, timezone
from typing import Optional, List
import uuid
from sqlalchemy import select, func, and_, desc, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.lab import Lab, LabSession, LabSessionEvent, LabWorker, LabSessionStatus


class LabEngineRepository:
    @staticmethod
    async def create_session(db: AsyncSession, session: LabSession) -> LabSession:
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return session

    @staticmethod
    async def get_session_by_id(db: AsyncSession, session_id: uuid.UUID) -> Optional[LabSession]:
        query = (
            select(LabSession)
            .where(LabSession.id == session_id)
            .options(
                selectinload(LabSession.lab),
                selectinload(LabSession.events)
            )
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_active_session_for_user_and_lab(
        db: AsyncSession,
        user_id: uuid.UUID,
        lab_id: uuid.UUID
    ) -> Optional[LabSession]:
        active_statuses = [
            LabSessionStatus.PENDING.value,
            LabSessionStatus.PROVISIONING.value,
            LabSessionStatus.STARTING.value,
            LabSessionStatus.RUNNING.value,
            LabSessionStatus.STOPPED.value,
        ]
        query = (
            select(LabSession)
            .where(
                and_(
                    LabSession.user_id == user_id,
                    LabSession.lab_id == lab_id,
                    LabSession.status.in_(active_statuses)
                )
            )
            .options(selectinload(LabSession.lab))
            .order_by(desc(LabSession.created_at))
            .limit(1)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_active_sessions_count(db: AsyncSession, user_id: uuid.UUID) -> int:
        active_statuses = [
            LabSessionStatus.PENDING.value,
            LabSessionStatus.PROVISIONING.value,
            LabSessionStatus.STARTING.value,
            LabSessionStatus.RUNNING.value,
        ]
        query = (
            select(func.count(LabSession.id))
            .where(
                and_(
                    LabSession.user_id == user_id,
                    LabSession.status.in_(active_statuses)
                )
            )
        )
        result = await db.execute(query)
        return result.scalar() or 0

    @staticmethod
    async def list_user_sessions(
        db: AsyncSession,
        user_id: uuid.UUID,
        skip: int = 0,
        limit: int = 50
    ) -> List[LabSession]:
        query = (
            select(LabSession)
            .where(LabSession.user_id == user_id)
            .options(selectinload(LabSession.lab))
            .order_by(desc(LabSession.created_at))
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def list_all_sessions(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 50,
        status: Optional[str] = None,
        user_id: Optional[uuid.UUID] = None,
        lab_id: Optional[uuid.UUID] = None,
    ) -> List[LabSession]:
        query = select(LabSession).options(selectinload(LabSession.lab))
        conditions = []
        if status:
            conditions.append(LabSession.status == status)
        if user_id:
            conditions.append(LabSession.user_id == user_id)
        if lab_id:
            conditions.append(LabSession.lab_id == lab_id)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.order_by(desc(LabSession.created_at)).offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_session(db: AsyncSession, session: LabSession) -> LabSession:
        await db.commit()
        await db.refresh(session)
        return session

    @staticmethod
    async def create_event(
        db: AsyncSession,
        session_id: uuid.UUID,
        from_status: Optional[str],
        to_status: str,
        event_type: str,
        message: Optional[str] = None,
        metadata_json: Optional[dict] = None
    ) -> LabSessionEvent:
        event = LabSessionEvent(
            session_id=session_id,
            from_status=from_status,
            to_status=to_status,
            event_type=event_type,
            message=message,
            metadata_json=metadata_json or {},
        )
        db.add(event)
        await db.commit()
        await db.refresh(event)
        return event

    @staticmethod
    async def get_session_events(db: AsyncSession, session_id: uuid.UUID) -> List[LabSessionEvent]:
        query = (
            select(LabSessionEvent)
            .where(LabSessionEvent.session_id == session_id)
            .order_by(desc(LabSessionEvent.created_at))
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    # -------------------------------------------------------------
    # Workers
    # -------------------------------------------------------------
    @staticmethod
    async def get_or_create_worker(
        db: AsyncSession,
        worker_id: str,
        hostname: str,
        ip_address: str,
        max_concurrent: int = 10,
        daemon_connected: bool = True,
        docker_version: Optional[str] = None,
    ) -> LabWorker:
        query = select(LabWorker).where(LabWorker.worker_id == worker_id)
        result = await db.execute(query)
        worker = result.scalar_one_or_none()
        if not worker:
            worker = LabWorker(
                worker_id=worker_id,
                hostname=hostname,
                ip_address=ip_address,
                max_concurrent_sessions=max_concurrent,
                daemon_connected=daemon_connected,
                docker_version=docker_version,
                status="active",
                current_sessions_count=0,
                last_heartbeat_at=datetime.now(timezone.utc),
            )
            db.add(worker)
            await db.commit()
            await db.refresh(worker)
        return worker

    @staticmethod
    async def list_workers(db: AsyncSession) -> List[LabWorker]:
        query = select(LabWorker).order_by(desc(LabWorker.last_heartbeat_at))
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_best_available_worker(db: AsyncSession) -> Optional[LabWorker]:
        query = (
            select(LabWorker)
            .where(
                and_(
                    LabWorker.status == "active",
                    LabWorker.current_sessions_count < LabWorker.max_concurrent_sessions
                )
            )
            .order_by(LabWorker.current_sessions_count.asc())
            .limit(1)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def find_expired_sessions(db: AsyncSession, now: datetime) -> List[LabSession]:
        active_statuses = [
            LabSessionStatus.PENDING.value,
            LabSessionStatus.PROVISIONING.value,
            LabSessionStatus.STARTING.value,
            LabSessionStatus.RUNNING.value,
            LabSessionStatus.STOPPED.value,
        ]
        query = (
            select(LabSession)
            .where(
                and_(
                    LabSession.status.in_(active_statuses),
                    LabSession.expires_at < now
                )
            )
        )
        result = await db.execute(query)
        return list(result.scalars().all())
