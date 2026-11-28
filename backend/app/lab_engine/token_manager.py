import base64
import hashlib
import hmac
import json
import time
from typing import Optional, Dict, Any
from backend.app.core.config import settings


class SessionTokenManager:
    @staticmethod
    def _b64encode(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")

    @staticmethod
    def _b64decode(data: str) -> bytes:
        padding = 4 - (len(data) % 4)
        if padding < 4:
            data += "=" * padding
        return base64.urlsafe_b64decode(data)

    @classmethod
    def generate_token(
        cls,
        session_id: str,
        user_id: str,
        expires_delta_seconds: int = 3600,
        secret_key: str = settings.APP_SECRET_KEY
    ) -> str:
        header = {"alg": "HS256", "typ": "LAB_SESSION"}
        now = int(time.time())
        payload = {
            "sub": str(session_id),
            "uid": str(user_id),
            "iat": now,
            "exp": now + expires_delta_seconds,
            "iss": "educyber-lab-engine",
        }

        h_bytes = cls._b64encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        p_bytes = cls._b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        signing_input = f"{h_bytes}.{p_bytes}".encode("utf-8")
        signature = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
        sig_str = cls._b64encode(signature)

        return f"{h_bytes}.{p_bytes}.{sig_str}"

    @classmethod
    def verify_token(cls, token: str, secret_key: str = settings.APP_SECRET_KEY) -> Optional[Dict[str, Any]]:
        try:
            parts = token.split(".")
            if len(parts) != 3:
                return None
            h_str, p_str, sig_str = parts

            signing_input = f"{h_str}.{p_str}".encode("utf-8")
            expected_sig = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
            actual_sig = cls._b64decode(sig_str)

            if not hmac.compare_digest(expected_sig, actual_sig):
                return None

            payload_bytes = cls._b64decode(p_str)
            payload = json.loads(payload_bytes.decode("utf-8"))

            now = int(time.time())
            if payload.get("exp", 0) < now:
                return None

            return payload
        except Exception:
            return None
