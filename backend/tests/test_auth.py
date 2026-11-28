import pytest
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.security import create_access_token, hash_password
from backend.app.core.bootstrap import bootstrap_admin
from backend.app.core.rate_limit import login_rate_limiter
from backend.app.models.user import User, UserRole


def test_successful_registration(client: TestClient):
    payload = {
        "email": "student1@cyberacademy.uz",
        "full_name": "Azizbek O'quvchi",
        "password": "SecurePassword123!"
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "student1@cyberacademy.uz"
    assert data["full_name"] == "Azizbek O'quvchi"
    assert data["role"] == "student"  # Default role is always student
    assert "hashed_password" not in data


def test_duplicate_email_registration_fails(client: TestClient):
    payload = {
        "email": "duplicate@cyberacademy.uz",
        "full_name": "Test User",
        "password": "Password123!"
    }
    r1 = client.post("/api/v1/auth/register", json=payload)
    assert r1.status_code == 201

    r2 = client.post("/api/v1/auth/register", json=payload)
    assert r2.status_code == 409
    assert "allaqachon ro'yxatdan o'tgan" in r2.json()["error"]["message"]


def test_weak_password_registration_rejected(client: TestClient):
    # Short password
    r1 = client.post("/api/v1/auth/register", json={
        "email": "weak1@test.com",
        "full_name": "User",
        "password": "123"
    })
    assert r1.status_code == 422

    # No digits
    r2 = client.post("/api/v1/auth/register", json={
        "email": "weak2@test.com",
        "full_name": "User",
        "password": "onlylettershere"
    })
    assert r2.status_code == 422


def test_successful_login_and_cookie_security(client: TestClient):
    # Register first
    client.post("/api/v1/auth/register", json={
        "email": "loginuser@test.com",
        "full_name": "Login User",
        "password": "ValidPassword123!"
    })

    # Login
    response = client.post("/api/v1/auth/login", json={
        "email": "loginuser@test.com",
        "password": "ValidPassword123!"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "loginuser@test.com"

    # Check HttpOnly cookie
    cookies = response.cookies
    assert "refresh_token" in cookies
    refresh_cookie = response.headers.get("set-cookie", "")
    assert "HttpOnly" in refresh_cookie


def test_invalid_login_credentials(client: TestClient):
    # Non-existent user
    r1 = client.post("/api/v1/auth/login", json={
        "email": "notfound@test.com",
        "password": "AnyPassword123!"
    })
    assert r1.status_code == 401
    assert "Noto'g'ri email yoki parol" in r1.json()["error"]["message"]

    # Wrong password for existing user
    client.post("/api/v1/auth/register", json={
        "email": "realuser@test.com",
        "full_name": "Real User",
        "password": "CorrectPassword123!"
    })
    r2 = client.post("/api/v1/auth/login", json={
        "email": "realuser@test.com",
        "password": "WrongPassword123!"
    })
    assert r2.status_code == 401


def test_access_token_validation_and_me(client: TestClient):
    reg = client.post("/api/v1/auth/register", json={
        "email": "me_test@test.com",
        "full_name": "Me Tester",
        "password": "Password123!"
    })
    login = client.post("/api/v1/auth/login", json={
        "email": "me_test@test.com",
        "password": "Password123!"
    })
    token = login.json()["access_token"]

    # Without token
    r_unauth = client.get("/api/v1/auth/me")
    assert r_unauth.status_code == 401

    # With valid token
    headers = {"Authorization": f"Bearer {token}"}
    r_auth = client.get("/api/v1/auth/me", headers=headers)
    assert r_auth.status_code == 200
    assert r_auth.json()["email"] == "me_test@test.com"


def test_expired_token_rejected(client: TestClient, db_session: AsyncSession):
    # Create an already expired token (-1 minute)
    import uuid
    dummy_id = uuid.uuid4()
    expired_token = create_access_token(
        user_id=dummy_id,
        role="student",
        email="expired@test.com",
        expires_delta=timedelta(minutes=-1)
    )

    headers = {"Authorization": f"Bearer {expired_token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert "Expired" in response.json()["error"]["message"]


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_reuse_detection(client: TestClient, db_session: AsyncSession):
    client.post("/api/v1/auth/register", json={
        "email": "rotate@test.com",
        "full_name": "Rotate Tester",
        "password": "Password123!"
    })
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "rotate@test.com",
        "password": "Password123!"
    })
    initial_refresh_cookie = login_resp.cookies.get("refresh_token")

    # 1. Normal rotation: use refresh token to get a new pair
    client.cookies.set("refresh_token", initial_refresh_cookie)
    rot_resp = client.post("/api/v1/auth/refresh")
    assert rot_resp.status_code == 200
    new_token = rot_resp.json()["access_token"]
    new_refresh_cookie = rot_resp.cookies.get("refresh_token")
    assert new_refresh_cookie != initial_refresh_cookie

    # 2. Concurrency Grace Period: another request with the initial token within 15s succeeds
    client.cookies.set("refresh_token", initial_refresh_cookie)
    grace_resp = client.post("/api/v1/auth/refresh")
    assert grace_resp.status_code == 200
    assert "access_token" in grace_resp.json()

    # 3. REUSE DETECTION: token used after grace period expires (>15s)
    from datetime import datetime, timedelta, timezone
    from backend.app.models.refresh_token import RefreshToken
    from backend.app.core.security import hash_token
    from sqlalchemy import update
    
    t_hash = hash_token(initial_refresh_cookie)
    old_time = datetime.now(timezone.utc) - timedelta(seconds=30)
    await db_session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == t_hash)
        .values(revoked_at=old_time)
    )
    await db_session.commit()

    client.cookies.set("refresh_token", initial_refresh_cookie)
    reuse_resp = client.post("/api/v1/auth/refresh")
    assert reuse_resp.status_code == 401
    assert "Token reuse" in reuse_resp.json()["error"]["message"]

    # 4. After reuse detection, the new token in that family is also invalidated!
    client.cookies.set("refresh_token", new_refresh_cookie)
    invalidated_resp = client.post("/api/v1/auth/refresh")
    assert invalidated_resp.status_code == 401


def test_logout_and_revocation(client: TestClient):
    client.post("/api/v1/auth/register", json={
        "email": "logout@test.com",
        "full_name": "Logout Tester",
        "password": "Password123!"
    })
    login_resp = client.post("/api/v1/auth/login", json={
        "email": "logout@test.com",
        "password": "Password123!"
    })
    refresh_cookie = login_resp.cookies.get("refresh_token")

    # Logout
    client.cookies.set("refresh_token", refresh_cookie)
    logout_resp = client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200
    assert "muvaffaqiyatli chiqildi" in logout_resp.json()["message"]

    # Trying to refresh after logout fails
    client.cookies.set("refresh_token", refresh_cookie)
    ref_resp = client.post("/api/v1/auth/refresh")
    assert ref_resp.status_code == 401


def test_login_rate_limiting(client: TestClient):
    key = "testclient:ratelimit@test.com"
    login_rate_limiter.reset(key)

    # 5 failed attempts
    for _ in range(5):
        client.post("/api/v1/auth/login", json={
            "email": "ratelimit@test.com",
            "password": "WrongPassword!"
        })

    # 6th attempt triggers 429 Too Many Requests
    resp = client.post("/api/v1/auth/login", json={
        "email": "ratelimit@test.com",
        "password": "WrongPassword!"
    })
    assert resp.status_code == 429
    assert "ko'p muvaffaqiyatsiz urinishlar" in resp.json()["error"]["message"]

    login_rate_limiter.reset(key)


@pytest.mark.asyncio
async def test_admin_bootstrap_idempotency(db_session: AsyncSession):
    # First bootstrap creates admin
    created_first = await bootstrap_admin(db_session)
    assert created_first is True

    # Check user in DB
    result = await db_session.execute(select(User).where(User.email == "admin@cyberacademy.uz"))
    admin = result.scalar_one_or_none()
    assert admin is not None
    assert admin.role == UserRole.ADMIN

    # Second bootstrap runs safely without overwriting
    created_second = await bootstrap_admin(db_session)
    assert created_second is False
