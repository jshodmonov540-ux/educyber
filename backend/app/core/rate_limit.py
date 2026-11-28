import time
from typing import Dict, Tuple, Optional
from collections import defaultdict
from backend.app.core.redis import get_redis_client
from backend.app.core.logging import logger


class InMemoryRateLimiter:
    def __init__(self, max_attempts: int = 5, window_seconds: int = 900):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.attempts: Dict[str, list] = defaultdict(list)

    def is_rate_limited(self, key: str) -> Tuple[bool, int]:
        now = time.time()
        self.attempts[key] = [t for t in self.attempts[key] if now - t < self.window_seconds]
        if len(self.attempts[key]) >= self.max_attempts:
            oldest = self.attempts[key][0]
            retry_after = int(self.window_seconds - (now - oldest))
            return True, max(1, retry_after)
        return False, 0

    def record_attempt(self, key: str):
        self.attempts[key].append(time.time())

    def reset(self, key: str):
        if key in self.attempts:
            del self.attempts[key]


class HybridRateLimiter:
    """
    Production-grade rate limiter that uses Redis when connected,
    with seamless and graceful fallback to InMemoryRateLimiter if Redis is down or unavailable.
    """
    def __init__(self, prefix: str = "rl", max_attempts: int = 5, window_seconds: int = 900):
        self.prefix = prefix
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._fallback = InMemoryRateLimiter(max_attempts=max_attempts, window_seconds=window_seconds)

    async def is_rate_limited(self, key: str) -> Tuple[bool, int]:
        redis_key = f"{self.prefix}:{key}"
        try:
            client = await get_redis_client()
            if client:
                val = await client.get(redis_key)
                if val is not None and int(val) >= self.max_attempts:
                    ttl = await client.ttl(redis_key)
                    return True, max(1, ttl if ttl > 0 else self.window_seconds)
                return False, 0
        except Exception as e:
            logger.debug(f"Redis rate limiter check fallback: {e}")

        # Fallback to in-memory
        return self._fallback.is_rate_limited(key)

    async def record_attempt(self, key: str):
        redis_key = f"{self.prefix}:{key}"
        try:
            client = await get_redis_client()
            if client:
                pipe = client.pipeline()
                pipe.incr(redis_key)
                # Set expire if key is new
                pipe.expire(redis_key, self.window_seconds, nx=True)
                await pipe.execute()
                return
        except Exception as e:
            logger.debug(f"Redis rate limiter record fallback: {e}")

        self._fallback.record_attempt(key)

    def reset(self, key: str):
        """Synchronously reset in-memory limiter (ideal for tests and synchronous callers)."""
        self._fallback.reset(key)

    async def areset(self, key: str):
        """Asynchronously reset rate limit in both Redis and in-memory fallback."""
        redis_key = f"{self.prefix}:{key}"
        try:
            client = await get_redis_client()
            if client:
                await client.delete(redis_key)
        except Exception as e:
            logger.debug(f"Redis rate limiter reset fallback: {e}")

        self._fallback.reset(key)


login_rate_limiter = HybridRateLimiter(prefix="rl:login", max_attempts=5, window_seconds=900)
password_reset_rate_limiter = HybridRateLimiter(prefix="rl:reset", max_attempts=3, window_seconds=900)
email_verify_rate_limiter = HybridRateLimiter(prefix="rl:verify", max_attempts=5, window_seconds=900)
