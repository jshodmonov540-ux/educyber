import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole


async def create_user_with_role(db: AsyncSession, email: str, role: UserRole) -> User:
    user = User(
        email=email,
        full_name=f"{role.value.capitalize()} User",
        hashed_password=hash_password("RoleTestPassword123!"),
        role=role,
        is_active=True,
        is_verified=True
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def get_auth_token(client: TestClient, email: str) -> str:
    login_resp = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "RoleTestPassword123!"
    })
    assert login_resp.status_code == 200
    return login_resp.json()["access_token"]


@pytest.mark.asyncio
async def test_student_role_restrictions(client: TestClient, db_session: AsyncSession):
    await create_user_with_role(db_session, "student_rbac@test.com", UserRole.STUDENT)
    token = get_auth_token(client, "student_rbac@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Student can access student endpoint
    r_student = client.get("/api/v1/auth/student-check", headers=headers)
    assert r_student.status_code == 200
    assert r_student.json()["role"] == "student"

    # Student CANNOT access instructor endpoint (403 Forbidden)
    r_inst = client.get("/api/v1/auth/instructor-check", headers=headers)
    assert r_inst.status_code == 403
    assert "ruxsat yetarli emas" in r_inst.json()["error"]["message"]

    # Student CANNOT access admin endpoint (403 Forbidden)
    r_admin = client.get("/api/v1/auth/admin-check", headers=headers)
    assert r_admin.status_code == 403
    assert "ruxsat yetarli emas" in r_admin.json()["error"]["message"]


@pytest.mark.asyncio
async def test_instructor_role_permissions(client: TestClient, db_session: AsyncSession):
    await create_user_with_role(db_session, "instructor_rbac@test.com", UserRole.INSTRUCTOR)
    token = get_auth_token(client, "instructor_rbac@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Instructor can access student endpoint
    r_student = client.get("/api/v1/auth/student-check", headers=headers)
    assert r_student.status_code == 200

    # Instructor can access instructor endpoint
    r_inst = client.get("/api/v1/auth/instructor-check", headers=headers)
    assert r_inst.status_code == 200
    assert r_inst.json()["role"] == "instructor"

    # Instructor CANNOT access admin endpoint (403 Forbidden)
    r_admin = client.get("/api/v1/auth/admin-check", headers=headers)
    assert r_admin.status_code == 403


@pytest.mark.asyncio
async def test_admin_role_has_full_access(client: TestClient, db_session: AsyncSession):
    await create_user_with_role(db_session, "admin_rbac@test.com", UserRole.ADMIN)
    token = get_auth_token(client, "admin_rbac@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Admin can access student endpoint
    r_student = client.get("/api/v1/auth/student-check", headers=headers)
    assert r_student.status_code == 200

    # Admin can access instructor endpoint
    r_inst = client.get("/api/v1/auth/instructor-check", headers=headers)
    assert r_inst.status_code == 200

    # Admin can access admin endpoint
    r_admin = client.get("/api/v1/auth/admin-check", headers=headers)
    assert r_admin.status_code == 200
    assert r_admin.json()["role"] == "admin"
