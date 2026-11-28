import asyncio
import logging
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.core.celery_app import celery_app
from backend.app.core.config import settings
from backend.app.monetization.service import MonetizationService

logger = logging.getLogger("monetization.tasks")


async def _run_expiration_sweep_async(batch_size: int = 100) -> dict:
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with session_factory() as db:
            svc = MonetizationService(db)
            expired_count = await svc.process_expired_subscriptions(batch_size=batch_size)
            logger.info("Monetization expiration sweep completed: expired_count=%s", expired_count)
            return {"status": "ok", "expired_count": expired_count, "batch_size": batch_size}
    finally:
        await engine.dispose()


@celery_app.task(name="monetization.expire_subscriptions", bind=True, max_retries=3, default_retry_delay=60)
def expire_subscriptions_task(self, batch_size: int = 100) -> dict:
    """Idempotent scheduled task that expires overdue active/trialing subscriptions in bounded batches."""
    try:
        return asyncio.run(_run_expiration_sweep_async(batch_size=batch_size))
    except Exception as exc:
        logger.error("Monetization expiration sweep failed: %s", exc)
        raise self.retry(exc=exc)
