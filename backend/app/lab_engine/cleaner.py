from datetime import datetime, timezone
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.lab import LabSession, LabSessionStatus
from backend.app.lab_engine.docker_client import docker_client_wrapper
from backend.app.lab_engine.repository import LabEngineRepository

logger = logging.getLogger("educyber.lab_engine.cleaner")


class DockerCleaner:
    @classmethod
    async def cleanup_session_resources(cls, session: LabSession) -> None:
        """Stops and terminates container, releases port, and removes isolated network."""
        sid_str = str(session.id)
        logger.info(f"[DockerCleaner] Cleaning up session {sid_str}")

        if session.docker_container_id:
            try:
                docker_client_wrapper.terminate_container(
                    session.docker_container_id,
                    host_port=session.port
                )
            except Exception as e:
                logger.warning(f"[DockerCleaner] Error terminating container for {sid_str}: {e}")

        if session.docker_network_id or sid_str:
            try:
                net_name = f"pca-net-{sid_str[:8]}"
                docker_client_wrapper.remove_network(session.docker_network_id or net_name)
            except Exception as e:
                logger.warning(f"[DockerCleaner] Error removing network for {sid_str}: {e}")

    @classmethod
    async def terminate_session(
        cls,
        db: AsyncSession,
        session: LabSession,
        reason: str = "User requested termination"
    ) -> LabSession:
        prev_status = session.status
        if prev_status == LabSessionStatus.TERMINATED.value:
            return session

        # Cleanup Docker
        await cls.cleanup_session_resources(session)

        now = datetime.now(timezone.utc)
        session.status = LabSessionStatus.TERMINATED.value
        session.stopped_at = now
        session.failure_reason = None if prev_status != LabSessionStatus.FAILED.value else session.failure_reason

        await LabEngineRepository.update_session(db, session)
        await LabEngineRepository.create_event(
            db,
            session_id=session.id,
            from_status=prev_status,
            to_status=LabSessionStatus.TERMINATED.value,
            event_type="SESSION_TERMINATED",
            message=reason,
        )
        return session

    @classmethod
    async def sweep_expired_sessions(cls, db: AsyncSession) -> int:
        now = datetime.now(timezone.utc)
        expired_sessions = await LabEngineRepository.find_expired_sessions(db, now)
        count = 0

        for s in expired_sessions:
            prev_status = s.status
            # Log EXPIRED event
            await LabEngineRepository.create_event(
                db,
                session_id=s.id,
                from_status=prev_status,
                to_status=LabSessionStatus.EXPIRED.value,
                event_type="SESSION_EXPIRED",
                message="Session exceeded maximum allocated duration and was swept by cleaner.",
            )
            # Cleanup and set TERMINATED
            await cls.cleanup_session_resources(s)
            s.status = LabSessionStatus.TERMINATED.value
            s.stopped_at = now
            await LabEngineRepository.update_session(db, s)
            await LabEngineRepository.create_event(
                db,
                session_id=s.id,
                from_status=LabSessionStatus.EXPIRED.value,
                to_status=LabSessionStatus.TERMINATED.value,
                event_type="SESSION_TERMINATED",
                message="Cleaned up after expiration",
            )
            count += 1

        if count > 0:
            logger.info(f"[DockerCleaner] Swept and terminated {count} expired lab sessions.")
        return count
