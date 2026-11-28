import socket
from typing import Optional
import redis.asyncio as aioredis
from backend.app.core.config import settings
from backend.app.core.logging import logger

redis_client: Optional[aioredis.Redis] = None


async def get_redis_client() -> Optional[aioredis.Redis]:
    global redis_client
    # Instant check: if port is closed, do not attempt to initialize or query Redis
    if not _is_port_open(settings.REDIS_HOST, settings.REDIS_PORT):
        return None

    if redis_client is None:
        try:
            redis_client = aioredis.from_url(
                settings.resolved_redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_timeout=0.5
            )
        except Exception as e:
            logger.warning(f"Failed to initialize Redis client: {str(e)}")
            return None
    return redis_client


async def close_redis_client():
    global redis_client
    if redis_client is not None:
        try:
            await redis_client.aclose()
        except Exception as e:
            logger.warning(f"Error while closing Redis client: {str(e)}")
        finally:
            redis_client = None


import time
_redis_port_cache = {}

def _is_port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    now = time.time()
    if (host, port) in _redis_port_cache:
        val, ts = _redis_port_cache[(host, port)]
        if now - ts < 5.0:
            return val

    try:
        with socket.create_connection((host, port), timeout=timeout):
            _redis_port_cache[(host, port)] = (True, now)
            return True
    except (OSError, Exception):
        _redis_port_cache[(host, port)] = (False, now)
        return False


async def check_redis_health() -> dict:
    # 1. Quick socket check (instant fail if redis is not running or unreachable)
    if not _is_port_open(settings.REDIS_HOST, settings.REDIS_PORT):
        return {"status": "unhealthy", "message": "Redis server is offline or unreachable"}

    # 2. Redis PING check
    try:
        client = await get_redis_client()
        if client is None:
            return {"status": "unhealthy", "message": "Redis client initialization failed"}
        pong = await client.ping()
        if pong:
            return {"status": "healthy", "message": "Redis ping successful"}
        return {"status": "unhealthy", "message": "Redis ping failed"}
    except Exception as e:
        logger.warning(f"Redis health check failed (non-fatal): {str(e)}")
        return {"status": "unhealthy", "message": str(e)}
