import socket
import sys
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool
from sqlalchemy import text
from backend.app.core.config import settings
from backend.app.core.logging import logger

_engine_kwargs = {"echo": False}
if "pytest" in sys.modules:
    _engine_kwargs["poolclass"] = NullPool
else:
    _engine_kwargs.update({"pool_size": 10, "max_overflow": 20, "pool_pre_ping": True})

engine = create_async_engine(
    settings.async_database_url,
    **_engine_kwargs
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


import time
_db_port_cache = {}

def _is_port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    import os
    import sys
    if "pytest" in sys.modules or os.getenv("APP_ENV") == "testing" or settings.APP_ENV == "testing":
        return False

    now = time.time()
    if (host, port) in _db_port_cache:
        val, ts = _db_port_cache[(host, port)]
        if now - ts < 5.0:
            return val

    try:
        with socket.create_connection((host, port), timeout=timeout):
            _db_port_cache[(host, port)] = (True, now)
            return True
    except (OSError, Exception):
        _db_port_cache[(host, port)] = (False, now)
        return False


async def check_db_health() -> dict:
    # 1. Quick socket check (instant fail if database is not running or unreachable)
    if not _is_port_open(settings.POSTGRES_HOST, settings.POSTGRES_PORT):
        return {"status": "unhealthy", "message": "Database server is offline or unreachable"}

    # 2. Database query verification
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("SELECT 1"))
            val = result.scalar()
            if val == 1:
                return {"status": "healthy", "message": "Database connected successfully"}
            return {"status": "unhealthy", "message": "Unexpected response from database"}
    except Exception as e:
        logger.warning(f"Database query health check failed: {str(e)}")
        return {"status": "unhealthy", "message": str(e)}
