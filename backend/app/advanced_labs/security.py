import hashlib
import hmac
import logging
from typing import Optional
import uuid

import redis.asyncio as aioredis
from redis.exceptions import RedisError

from backend.app.core.config import settings
from backend.app.core.redis import get_redis_client

logger = logging.getLogger("advanced_labs.security")

# Atomic sliding/fixed-window Lua script:
# Increments counter and sets TTL on first request in window.
_RATE_LIMIT_LUA = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end
return current
"""


def normalize_flag(raw: str, case_insensitive: bool = False) -> str:
    """Normalizes flag input by stripping whitespace and control characters."""
    cleaned = raw.strip().replace("\r", "").replace("\n", "")
    if case_insensitive:
        cleaned = cleaned.lower()
    return cleaned


def _hmac_with_key(normalized_flag: str, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        normalized_flag.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def hash_flag(raw_flag: str, case_insensitive: bool = False) -> str:
    """Computes a keyed HMAC-SHA256 hash using the current active FLAG_HMAC_SECRET."""
    normalized = normalize_flag(raw_flag, case_insensitive=case_insensitive)
    return _hmac_with_key(normalized, settings.FLAG_HMAC_SECRET)


def verify_flag_hmac(submitted_flag: str, expected_hash: str, case_insensitive: bool = False) -> bool:
    """
    Constant-time verification of a submitted flag against the stored HMAC-SHA256 hash.
    Supports seamless key rotation via FLAG_HMAC_PREVIOUS_SECRET.
    """
    if not submitted_flag or not expected_hash:
        return False

    normalized = normalize_flag(submitted_flag, case_insensitive=case_insensitive)

    # 1. Verify against current active secret
    current_hash = _hmac_with_key(normalized, settings.FLAG_HMAC_SECRET)
    if hmac.compare_digest(current_hash, expected_hash):
        return True

    # 2. Verify against previous secret during key rotation window
    if settings.FLAG_HMAC_PREVIOUS_SECRET:
        prev_hash = _hmac_with_key(normalized, settings.FLAG_HMAC_PREVIOUS_SECRET)
        if hmac.compare_digest(prev_hash, expected_hash):
            return True

    return False


class RateLimiterUnavailableError(RuntimeError):
    """Raised when the shared Redis rate limiter is unreachable (fail-closed)."""
    pass


class FlagSubmissionRateLimiter:
    """
    Shared atomic Redis rate limiter for flag submissions across all FastAPI workers.
    - Key: adv_lab:flag_rl:{user_id}:{task_id}
    - Enforces max_per_minute per window_seconds using atomic Redis Lua script.
    - Explicitly FAIL-CLOSED if Redis is unavailable or returns an error.
    - Never logs submitted flags or secrets.
    """

    def __init__(
        self,
        max_per_minute: Optional[int] = None,
        window_seconds: Optional[int] = None,
    ):
        self._max_per_minute = max_per_minute
        self._window_seconds = window_seconds

    @property
    def max_per_minute(self) -> int:
        return self._max_per_minute or settings.FLAG_RATE_LIMIT_MAX_PER_MIN

    @property
    def window_seconds(self) -> int:
        return self._window_seconds or settings.FLAG_RATE_LIMIT_WINDOW_SECONDS

    async def check_and_record(
        self,
        user_id: uuid.UUID,
        task_id: uuid.UUID,
        redis_override: Optional[aioredis.Redis] = None,
    ) -> int:
        import sys
        client = redis_override or await get_redis_client()
        if client is None:
            logger.error("Redis rate limiter unavailable; enforcing fail-closed rejection.")
            raise RateLimiterUnavailableError(
                "Bayroq tekshirish xizmati vaqtincha mavjud emas (rate limiter offline)."
            )

        key = f"adv_lab:flag_rl:{user_id}:{task_id}"
        try:
            count = int(await client.eval(_RATE_LIMIT_LUA, 1, key, str(self.window_seconds)))
        except RuntimeError as loop_err:
            # Handle pytest event loop rotation if shared singleton client was bound to a closed loop
            if "pytest" in sys.modules and "Event loop is closed" in str(loop_err) and redis_override is None:
                import backend.app.core.redis as redis_mod
                redis_mod.redis_client = None
                client = await get_redis_client()
                if client is None:
                    raise RateLimiterUnavailableError(
                        "Bayroq tekshirish xizmati vaqtincha mavjud emas (rate limiter offline)."
                    )
                count = int(await client.eval(_RATE_LIMIT_LUA, 1, key, str(self.window_seconds)))
            else:
                raise RateLimiterUnavailableError("Rate limiter xatoligi (fail-closed).")
        except RedisError as e:
            logger.error(f"Redis rate limiter error ({type(e).__name__}); enforcing fail-closed.")
            raise RateLimiterUnavailableError(
                "Bayroq tekshirish xizmati vaqtincha mavjud emas (rate limiter error)."
            )

        if count > self.max_per_minute:
            raise PermissionError(
                "Juda ko'p bayroq urinishlari (rate limit). Iltimos, 1 daqiqa kuting."
            )
        return count


flag_rate_limiter = FlagSubmissionRateLimiter()
