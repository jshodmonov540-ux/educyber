import logging
from pathlib import Path
import pytest
from httpx import AsyncClient, ASGITransport

from backend.app.main import app
from backend.app.core.logging import SecretRedactionFilter, JsonFormatter, redact_secrets


def test_secret_redaction_and_json_logging():
    raw = 'Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.secret.sig {"password": "MySecret123", "flag": "PCA{secret_flag}"}'
    masked = redact_secrets(raw)
    assert "eyJhbGciOiJIUzI1NiJ9" not in masked
    assert "MySecret123" not in masked
    assert "PCA{secret_flag}" not in masked
    assert "***REDACTED***" in masked

    flt = SecretRedactionFilter()
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Token Bearer abcdef123456",
        args=(),
        exc_info=None,
    )
    assert flt.filter(rec) is True
    assert "abcdef123456" not in rec.msg

    fmt = JsonFormatter()
    out = fmt.format(rec)
    assert '"correlation_id"' in out
    assert "abcdef123456" not in out


@pytest.mark.asyncio
async def test_health_and_correlation_id_middleware():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/healthz", headers={"X-Request-ID": "req_audit_12345"})
        assert r.status_code in (200, 503)
        assert r.headers.get("X-Request-ID") == "req_audit_12345"

        r2 = await client.get("/api/v1/health")
        assert r2.status_code in (200, 503)
        assert r2.headers.get("X-Request-ID", "").startswith("req_")


def test_production_compose_security_invariants():
    root = Path(__file__).resolve().parents[2]
    prod_compose = (root / "docker-compose.prod.yml").read_text(encoding="utf-8")
    assert "celery_beat:" in prod_compose
    assert "internal: true" in prod_compose
    assert "cap_drop:" in prod_compose
    assert "no-new-privileges:true" in prod_compose
    assert "cyberpassword_secure_dev_123" not in prod_compose
    assert '"5432:5432"' not in prod_compose
    assert '"6379:6379"' not in prod_compose
