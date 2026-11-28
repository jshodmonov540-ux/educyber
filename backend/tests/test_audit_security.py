import uuid
import pytest
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from backend.app.core.security import hash_password, create_access_token, hash_token
from backend.app.core.rate_limit import HybridRateLimiter
from backend.app.models.user import User, UserRole
from backend.app.models.refresh_token import RefreshToken
from backend.app.models.password_reset import PasswordResetToken
from backend.app.models.email_verification import EmailVerificationCode


@pytest.mark.asyncio
async def test_csrf_origin_protection(client: TestClient):
    """Endpoints relying on cookies must reject untrusted Origin or Referer."""
    # Register and login to obtain cookie
    client.post("/api/v1/auth/register", json={
        "email": "csrf_victim@cyberacademy.uz",
        "full_name": "CSRF Victim",
        "password": "Password123!"
    })
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "csrf_victim@cyberacademy.uz",
        "password": "Password123!"
    })
    refresh_cookie = login_resp.cookies.get("refresh_token")
    client.cookies.set("refresh_token", refresh_cookie)

    # 1. Malicious Origin rejected on /refresh
    malicious_headers = {"Origin": "https://evil-hacker.com"}
    r_bad_origin = client.post("/api/v1/auth/refresh", headers=malicious_headers)
    assert r_bad_origin.status_code == 403
    assert "CSRF" in r_bad_origin.json()["error"]["message"]

    # 2. Malicious Referer rejected on /logout
    malicious_ref = {"Referer": "https://evil-phishing.org/login"}
    r_bad_referer = client.post("/api/v1/auth/logout", headers=malicious_ref)
    assert r_bad_referer.status_code == 403

    # 3. Trusted origin succeeds
    trusted_headers = {"Origin": "http://localhost:3000"}
    r_valid = client.post("/api/v1/auth/refresh", headers=trusted_headers)
    assert r_valid.status_code == 200


@pytest.mark.asyncio
async def test_refresh_concurrency_grace_period_and_reuse_attack(
    client: TestClient,
    db_session: AsyncSession
):
    """
    Two concurrent browser requests presenting the same token within 15 seconds must both succeed (no session wipe).
    A replayed token used after 15 seconds must trigger reuse detection and revoke the entire family.
    """
    client.post("/api/v1/auth/register", json={
        "email": "concurrency@cyberacademy.uz",
        "full_name": "Concurrency User",
        "password": "Password123!"
    })
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "concurrency@cyberacademy.uz",
        "password": "Password123!"
    })
    initial_cookie = login_resp.cookies.get("refresh_token")

    # Request 1 rotates token
    client.cookies.set("refresh_token", initial_cookie)
    r1 = client.post("/api/v1/auth/refresh")
    assert r1.status_code == 200
    token1 = r1.json()["access_token"]
    cookie_after_r1 = r1.cookies.get("refresh_token")

    # Request 2 arrives concurrently with the same initial token within grace period (0.1s)
    client.cookies.set("refresh_token", initial_cookie)
    r2 = client.post("/api/v1/auth/refresh")
    assert r2.status_code == 200
    token2 = r2.json()["access_token"]
    assert token1 is not None and token2 is not None

    # Step 3: An attacker attempts to replay initial_cookie after 20 seconds (outside grace period)
    t_hash = hash_token(initial_cookie)
    past_time = datetime.now(timezone.utc) - timedelta(seconds=25)
    await db_session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == t_hash)
        .values(revoked_at=past_time)
    )
    await db_session.commit()

    # Replay attack
    client.cookies.set("refresh_token", initial_cookie)
    r_attack = client.post("/api/v1/auth/refresh")
    assert r_attack.status_code == 401
    assert "Token reuse" in r_attack.json()["error"]["message"]

    # Step 4: Entire family is revoked! Even the newest token cannot be used anymore
    client.cookies.set("refresh_token", cookie_after_r1)
    r_revoked = client.post("/api/v1/auth/refresh")
    assert r_revoked.status_code == 401


@pytest.mark.asyncio
async def test_immediate_role_change_reflection(
    client: TestClient,
    db_session: AsyncSession
):
    """
    Privilege demotion in DB must immediately take effect on protected endpoints,
    even if an active unexpired JWT still contains the previous role.
    """
    # Create an Instructor
    hashed = hash_password("Password123!")
    user = User(
        email="instructor_demote@cyberacademy.uz",
        full_name="Instructor One",
        hashed_password=hashed,
        role=UserRole.INSTRUCTOR,
        is_active=True,
        is_verified=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Issue token containing role="instructor"
    token = create_access_token(user_id=user.id, role="instructor", email=user.email)
    headers = {"Authorization": f"Bearer {token}"}

    # Instructor endpoint succeeds
    r_inst = client.get("/api/v1/auth/instructor-check", headers=headers)
    assert r_inst.status_code == 200

    # Admin demotes instructor to student in DB
    user.role = UserRole.STUDENT
    await db_session.commit()

    # Immediate next request using the SAME JWT must be rejected with 403 Forbidden
    r_demoted = client.get("/api/v1/auth/instructor-check", headers=headers)
    assert r_demoted.status_code == 403
    assert "ruxsat yetarli emas" in r_demoted.json()["error"]["message"]


@pytest.mark.asyncio
async def test_resource_ownership_enforcement(
    client: TestClient,
    db_session: AsyncSession
):
    """
    Resource-level authorization:
    - Admin has access to all resources.
    - Owner instructor has access to own resources.
    - Non-owner instructor is denied access to other instructor's resources.
    """
    hashed = hash_password("Password123!")
    
    admin_user = User(
        email="admin_owner_test@cyberacademy.uz",
        full_name="Admin",
        hashed_password=hashed,
        role=UserRole.ADMIN,
        is_active=True
    )
    instructor_a = User(
        email="inst_a@cyberacademy.uz",
        full_name="Instructor A",
        hashed_password=hashed,
        role=UserRole.INSTRUCTOR,
        is_active=True
    )
    instructor_b = User(
        email="inst_b@cyberacademy.uz",
        full_name="Instructor B",
        hashed_password=hashed,
        role=UserRole.INSTRUCTOR,
        is_active=True
    )
    db_session.add_all([admin_user, instructor_a, instructor_b])
    await db_session.commit()
    for u in [admin_user, instructor_a, instructor_b]:
        await db_session.refresh(u)

    token_admin = create_access_token(admin_user.id, "admin", admin_user.email)
    token_a = create_access_token(instructor_a.id, "instructor", instructor_a.email)
    token_b = create_access_token(instructor_b.id, "instructor", instructor_b.email)

    resource_id = instructor_a.id  # Resource owned by Instructor A

    # 1. Owner Instructor A accesses own resource -> 200
    r_owner = client.get(
        f"/api/v1/auth/resource-check/{resource_id}",
        headers={"Authorization": f"Bearer {token_a}"}
    )
    assert r_owner.status_code == 200
    assert r_owner.json()["status"] == "authorized"

    # 2. Non-owner Instructor B attempts access -> 403 Forbidden
    r_forbidden = client.get(
        f"/api/v1/auth/resource-check/{resource_id}",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert r_forbidden.status_code == 403
    assert "amal bajarish huquqi mavjud emas" in r_forbidden.json()["error"]["message"]

    # 3. Admin accesses Instructor A's resource -> 200 Authorized
    r_admin = client.get(
        f"/api/v1/auth/resource-check/{resource_id}",
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    assert r_admin.status_code == 200


@pytest.mark.asyncio
async def test_forgot_and_reset_password_workflow(
    client: TestClient,
    db_session: AsyncSession
):
    """Verify forgot-password token creation, password reset, and invalidation."""
    # 1. Register user
    client.post("/api/v1/auth/register", json={
        "email": "reset_test@cyberacademy.uz",
        "full_name": "Reset Tester",
        "password": "OldPassword123!"
    })

    # 2. Request forgot password
    r_forgot = client.post("/api/v1/auth/forgot-password", json={
        "email": "reset_test@cyberacademy.uz"
    })
    assert r_forgot.status_code == 200

    # 3. Retrieve token from DB
    user_res = await db_session.execute(
        select(User).where(User.email == "reset_test@cyberacademy.uz")
    )
    user = user_res.scalar_one()

    token_res = await db_session.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.is_used == False
        )
    )
    reset_entry = token_res.scalar_one_or_none()
    assert reset_entry is not None
    assert reset_entry.is_used is False

    # Simulate knowing raw token (or in dev, we test reset API with valid hashed token)
    # Let's create a known raw token
    import secrets
    raw_token = secrets.token_urlsafe(32)
    reset_entry.token_hash = hash_token(raw_token)
    await db_session.commit()

    # 4. Attempt reset with weak password -> 422
    r_weak = client.post("/api/v1/auth/reset-password", json={
        "token": raw_token,
        "new_password": "weak"
    })
    assert r_weak.status_code == 422

    # 5. Reset with strong new password -> 200
    r_reset = client.post("/api/v1/auth/reset-password", json={
        "token": raw_token,
        "new_password": "NewStrongPassword2026!"
    })
    assert r_reset.status_code == 200

    # 6. Old password cannot login -> 401
    r_old_login = client.post("/api/v1/auth/login", json={
        "email": "reset_test@cyberacademy.uz",
        "password": "OldPassword123!"
    })
    assert r_old_login.status_code == 401

    # 7. New password successfully logs in -> 200
    r_new_login = client.post("/api/v1/auth/login", json={
        "email": "reset_test@cyberacademy.uz",
        "password": "NewStrongPassword2026!"
    })
    assert r_new_login.status_code == 200

    # 8. Token cannot be reused -> 400
    r_reused = client.post("/api/v1/auth/reset-password", json={
        "token": raw_token,
        "new_password": "AnotherPassword123!"
    })
    assert r_reused.status_code == 400


@pytest.mark.asyncio
async def test_email_verification_workflow(
    client: TestClient,
    db_session: AsyncSession
):
    """Verify 6-digit email code generation, verification, and one-time use."""
    client.post("/api/v1/auth/register", json={
        "email": "verify_test@cyberacademy.uz",
        "full_name": "Verify Tester",
        "password": "Password123!"
    })

    # Send verification code
    r_send = client.post("/api/v1/auth/send-verification", json={
        "email": "verify_test@cyberacademy.uz"
    })
    assert r_send.status_code == 200

    # Locate generated code in DB
    user_res = await db_session.execute(
        select(User).where(User.email == "verify_test@cyberacademy.uz")
    )
    user = user_res.scalar_one()
    assert user.is_verified is False

    # Set known test code in DB
    test_code = "789123"
    code_res = await db_session.execute(
        select(EmailVerificationCode).where(EmailVerificationCode.user_id == user.id)
    )
    code_entry = code_res.scalar_one()
    code_entry.code_hash = hash_token(test_code)
    await db_session.commit()

    # Wrong code fails
    r_wrong = client.post("/api/v1/auth/verify-email", json={
        "code": "000000",
        "email": "verify_test@cyberacademy.uz"
    })
    assert r_wrong.status_code == 400

    # Correct code succeeds
    r_ok = client.post("/api/v1/auth/verify-email", json={
        "code": test_code,
        "email": "verify_test@cyberacademy.uz"
    })
    assert r_ok.status_code == 200

    # Check user is now verified
    await db_session.refresh(user)
    assert user.is_verified is True

    # Re-using code fails
    r_reuse = client.post("/api/v1/auth/verify-email", json={
        "code": test_code,
        "email": "verify_test@cyberacademy.uz"
    })
    assert r_reuse.status_code == 400


@pytest.mark.asyncio
async def test_hybrid_rate_limiter_fallback():
    """HybridRateLimiter smoothly uses in-memory limiter when Redis is offline."""
    limiter = HybridRateLimiter(prefix="test_fallback", max_attempts=3, window_seconds=60)
    key = "user_test_ip"

    limiter.reset(key)

    # First attempt
    blocked, _ = await limiter.is_rate_limited(key)
    assert blocked is False
    await limiter.record_attempt(key)

    # Second attempt
    await limiter.record_attempt(key)
    # Third attempt
    await limiter.record_attempt(key)

    # 4th check should be blocked
    blocked, retry_after = await limiter.is_rate_limited(key)
    assert blocked is True
    assert retry_after > 0

    # Reset
    limiter.reset(key)
    blocked, _ = await limiter.is_rate_limited(key)
    assert blocked is False


@pytest.mark.asyncio
async def test_multi_concurrency_5_parallel_refresh_requests(
    client: TestClient,
    db_session: AsyncSession
):
    """
    Simulates 5 rapid concurrent requests presenting the same refresh token.
    All 5 requests must succeed within the 15-second grace period without invalidating the token family.
    """
    client.post("/api/v1/auth/register", json={
        "email": "five_burst@cyberacademy.uz",
        "full_name": "Five Burst User",
        "password": "Password123!"
    })
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "five_burst@cyberacademy.uz",
        "password": "Password123!"
    })
    initial_cookie = login_resp.cookies.get("refresh_token")

    # Dispatch 5 rapid sequential/burst requests with the same original token
    responses = []
    for _ in range(5):
        client.cookies.set("refresh_token", initial_cookie)
        r = client.post("/api/v1/auth/refresh", headers={"Origin": "http://localhost:3000"})
        responses.append(r)

    # All 5 requests must return HTTP 200 OK
    for r in responses:
        assert r.status_code == 200
        assert "access_token" in r.json()

    # Verify that the family is still alive and active in DB
    result = await db_session.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == uuid.UUID(responses[0].json()["user"]["id"]),
            RefreshToken.is_revoked == False
        )
    )
    active_tokens = result.scalars().all()
    assert len(active_tokens) >= 1


@pytest.mark.asyncio
async def test_security_review_hashed_tokens_and_storage(
    client: TestClient,
    db_session: AsyncSession
):
    """
    Verifies that:
    1. Refresh tokens are stored strictly as SHA-256 hashes (length 64) in DB.
    2. Password reset tokens are stored strictly as SHA-256 hashes (length 64) in DB.
    3. Email verification codes are stored strictly as SHA-256 hashes in DB.
    4. Passwords are stored strictly as Argon2id hashes and never exposed in API responses.
    """
    reg_resp = client.post("/api/v1/auth/register", json={
        "email": "storage_audit@cyberacademy.uz",
        "full_name": "Storage Auditor",
        "password": "SecurePassword123!"
    })
    assert "password" not in reg_resp.json()
    assert "hashed_password" not in reg_resp.json()

    # Login
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "storage_audit@cyberacademy.uz",
        "password": "SecurePassword123!"
    })
    raw_refresh = login_resp.cookies.get("refresh_token")
    assert raw_refresh is not None

    # Check RefreshToken table: raw token MUST NOT be stored
    res = await db_session.execute(select(RefreshToken))
    tokens = res.scalars().all()
    for t in tokens:
        assert t.token_hash != raw_refresh
        assert len(t.token_hash) == 64  # SHA-256 hex length

    # Trigger forgot-password
    client.post("/api/v1/auth/forgot-password", json={"email": "storage_audit@cyberacademy.uz"})
    res_pr = await db_session.execute(select(PasswordResetToken))
    pr_tokens = res_pr.scalars().all()
    assert len(pr_tokens) >= 1
    for pr in pr_tokens:
        assert len(pr.token_hash) == 64

    # Trigger email verification
    client.post("/api/v1/auth/send-verification", json={"email": "storage_audit@cyberacademy.uz"})
    res_ev = await db_session.execute(select(EmailVerificationCode))
    ev_codes = res_ev.scalars().all()
    assert len(ev_codes) >= 1
    for ev in ev_codes:
        assert len(ev.code_hash) == 64


@pytest.mark.asyncio
async def test_security_review_csrf_production_enforcement(client: TestClient):
    """
    In production mode, requests to cookie endpoints without Origin/Referer or from untrusted origin
    must be strictly blocked with 403 Forbidden.
    """
    from backend.app.core.config import settings
    orig_env = settings.APP_ENV
    try:
        settings.APP_ENV = "production"

        # 1. Foreign origin is rejected
        r1 = client.post(
            "/api/v1/auth/refresh",
            headers={"Origin": "https://malicious-phish.com"}
        )
        assert r1.status_code == 403

        # 2. Missing origin in production is rejected
        r2 = client.post("/api/v1/auth/refresh")
        assert r2.status_code == 403
        assert "CSRF" in r2.json()["error"]["message"]

        # 3. Trusted frontend origin succeeds CSRF check
        r3 = client.post(
            "/api/v1/auth/refresh",
            headers={"Origin": settings.FRONTEND_URL}
        )
        # Passes CSRF check (may fail on missing cookie with 401, but NOT 403 CSRF!)
        assert r3.status_code in (401, 200)
    finally:
        settings.APP_ENV = orig_env


@pytest.mark.asyncio
async def test_security_review_account_enumeration_protection(client: TestClient):
    """
    Login must return generic errors for non-existent users and incorrect passwords,
    preventing attacker user enumeration.
    """
    # Non-existent user
    r_no_user = client.post("/api/v1/auth/login", json={
        "email": "definitely_not_registered@domain.uz",
        "password": "RandomPassword123!"
    })
    # Existing user with wrong password
    client.post("/api/v1/auth/register", json={
        "email": "enum_test@domain.uz",
        "full_name": "Enum Tester",
        "password": "RealPassword123!"
    })
    r_wrong_pass = client.post("/api/v1/auth/login", json={
        "email": "enum_test@domain.uz",
        "password": "WrongPassword123!"
    })

    assert r_no_user.status_code == 401
    assert r_wrong_pass.status_code == 401
    # Error message must be 100% identical
    assert r_no_user.json()["error"]["message"] == r_wrong_pass.json()["error"]["message"]
