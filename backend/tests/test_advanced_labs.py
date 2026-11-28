import json
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.lab import Lab, LabType, LabStatus
from backend.app.advanced_labs.security import hash_flag, verify_flag_hmac


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


def test_hmac_flag_normalization_and_verification():
    """Verifies keyed HMAC-SHA256 flag hashing and normalization."""
    expected_hash = hash_flag("PCA{web_sqli_2026}", case_insensitive=False)
    assert expected_hash != "PCA{web_sqli_2026}"
    assert verify_flag_hmac("  PCA{web_sqli_2026}\n ", expected_hash, case_insensitive=False) is True
    assert verify_flag_hmac("pca{web_sqli_2026}", expected_hash, case_insensitive=False) is False

    ci_hash = hash_flag("PCA{Case_Test}", case_insensitive=True)
    assert verify_flag_hmac("pca{case_test}", ci_hash, case_insensitive=True) is True


@pytest.mark.asyncio
async def test_advanced_labs_full_lifecycle_progression_and_security(pg_session_factory):
    """
    End-to-end Phase 9 test against live PostgreSQL:
    - Admin creates multi-stage Advanced Lab (2 stages, hints, scoring rules)
    - Student cannot access Admin endpoints (403)
    - Expected flags & locked hints never appear in student API responses
    - Stage 2 task is blocked before Stage 1 completion (403)
    - Hint 2 is blocked before Hint 1; Hint 1 penalty applied only once
    - Incorrect flag penalty, correct flag points, duplicate submission blocked (0 delta)
    - Stage completion & full lab completion bonuses awarded
    - Unavailable environment (e.g. AD) reports UNAVAILABLE honestly
    """
    async with pg_session_factory() as session:
        admin = User(
            email=f"adv_admin_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Adv Admin",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.ADMIN,
        )
        student = User(
            email=f"adv_stud_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Adv Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        other_student = User(
            email=f"adv_other_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Other Student",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add_all([admin, student, other_student])
        await session.commit()
        for u in [admin, student, other_student]:
            await session.refresh(u)
        from datetime import datetime, timezone, timedelta
        from sqlalchemy import select
        from backend.app.models.monetization import SubscriptionPlan, Subscription, SubscriptionStatus
        pro_plan = (await session.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one_or_none()
        if pro_plan:
            for stu in [student, other_student]:
                session.add(Subscription(user_id=stu.id, plan_id=pro_plan.id, status=SubscriptionStatus.ACTIVE.value, billing_interval="monthly", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30)))
            await session.commit()

    admin_token = create_access_token(user_id=admin.id, role=admin.role.value, email=admin.email)
    student_token = create_access_token(user_id=student.id, role=student.role.value, email=student.email)
    other_token = create_access_token(user_id=other_student.id, role=other_student.role.value, email=other_student.email)

    headers_admin = {"Authorization": f"Bearer {admin_token}"}
    headers_student = {"Authorization": f"Bearer {student_token}"}
    headers_other = {"Authorization": f"Bearer {other_token}"}

    slug = f"web-pentest-{uuid.uuid4().hex[:6]}"
    create_payload = {
        "slug": slug,
        "title": "Web App Penetration Testing",
        "description": "Multi-stage OWASP lab",
        "scenario": "Investigate an isolated vulnerable web portal.",
        "category": "web_security",
        "difficulty": "medium",
        "estimated_minutes": 60,
        "learning_objectives": ["SQLi", "IDOR"],
        "prerequisites": ["HTTP Basics"],
        "environment_type": "file_based",
        "max_score": 300,
        "completion_bonus": 50,
        "max_flag_attempts_per_task": 5,
        "incorrect_attempt_penalty": 5,
        "is_active": True,
        "stages": [
            {
                "order_index": 1,
                "title": "Reconnaissance",
                "description": "Discover hidden endpoints.",
                "stage_completion_bonus": 20,
                "requires_previous_stage": True,
                "tasks": [
                    {
                        "order_index": 1,
                        "title": "Find Admin Endpoint",
                        "description": "Locate the exposed path.",
                        "points": 100,
                        "flag": "PCA{stage1_recon_ok}",
                        "hints": [
                            {"order_index": 1, "content": "Check /robots.txt", "point_penalty": 10, "requires_previous_hint": True},
                            {"order_index": 2, "content": "Look at Disallow entries", "point_penalty": 15, "requires_previous_hint": True},
                        ],
                    }
                ],
            },
            {
                "order_index": 2,
                "title": "Exploitation",
                "description": "Exploit the discovered flaw.",
                "stage_completion_bonus": 30,
                "requires_previous_stage": True,
                "tasks": [
                    {
                        "order_index": 1,
                        "title": "Extract Secret Token",
                        "description": "Submit the extracted token.",
                        "points": 100,
                        "flag": "PCA{stage2_exploit_ok}",
                        "hints": [],
                    }
                ],
            },
        ],
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Student cannot create lab (RBAC 403)
        res_forbid = await ac.post("/api/v1/admin/advanced-labs", headers=headers_student, json=create_payload)
        assert res_forbid.status_code == 403

        # 2. Admin creates lab
        res_create = await ac.post("/api/v1/admin/advanced-labs", headers=headers_admin, json=create_payload)
        assert res_create.status_code == 201, res_create.text
        created = res_create.json()
        lab_id = created["id"]

        # 3. Student retrieves lab detail — verify flags & locked hints are NEVER leaked
        res_detail = await ac.get(f"/api/v1/advanced-labs/{slug}", headers=headers_student)
        assert res_detail.status_code == 200
        raw_json = json.dumps(res_detail.json())
        assert "PCA{stage1_recon_ok}" not in raw_json
        assert "PCA{stage2_exploit_ok}" not in raw_json
        assert "Check /robots.txt" not in raw_json
        assert "flag_hash" not in raw_json

        detail = res_detail.json()
        stage1_task_id = detail["stages"][0]["tasks"][0]["id"]
        hint1_id = detail["stages"][0]["tasks"][0]["hints"][0]["id"]
        hint2_id = detail["stages"][0]["tasks"][0]["hints"][1]["id"]
        stage2_task_id = detail["stages"][1]["tasks"][0]["id"]
        assert detail["stages"][0]["is_unlocked"] is True
        assert detail["stages"][1]["is_unlocked"] is False

        # 4. Student starts lab environment
        res_start = await ac.post(f"/api/v1/advanced-labs/{lab_id}/start", headers=headers_student)
        assert res_start.status_code == 200
        assert res_start.json()["execution_status"] == "READY"

        # 5. Stage 2 flag submission before Stage 1 is blocked (403)
        res_skip = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/tasks/{stage2_task_id}/submit",
            headers=headers_student,
            json={"flag": "PCA{stage2_exploit_ok}"},
        )
        assert res_skip.status_code == 403

        # 6. Hint 2 cannot be unlocked before Hint 1 (403)
        res_h2_early = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/hints/{hint2_id}/unlock",
            headers=headers_student,
        )
        assert res_h2_early.status_code == 403

        # 7. Unlock Hint 1 -> reveals content, penalty 10; unlocking again is idempotent (0 penalty)
        res_h1 = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/hints/{hint1_id}/unlock",
            headers=headers_student,
        )
        assert res_h1.status_code == 200
        assert res_h1.json()["content"] == "Check /robots.txt"
        assert res_h1.json()["penalty_applied"] == 10

        res_h1_again = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/hints/{hint1_id}/unlock",
            headers=headers_student,
        )
        assert res_h1_again.status_code == 200
        assert res_h1_again.json()["already_unlocked"] is True
        assert res_h1_again.json()["penalty_applied"] == 0

        # 8. Incorrect flag submission
        res_wrong = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/tasks/{stage1_task_id}/submit",
            headers=headers_student,
            json={"flag": "PCA{wrong}"},
        )
        assert res_wrong.status_code == 200
        assert res_wrong.json()["correct"] is False

        # 9. Correct Stage 1 flag -> awards 100 + 20 stage bonus = 120
        res_s1_ok = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/tasks/{stage1_task_id}/submit",
            headers=headers_student,
            json={"flag": "PCA{stage1_recon_ok}"},
        )
        assert res_s1_ok.status_code == 200
        s1_data = res_s1_ok.json()
        assert s1_data["correct"] is True
        assert s1_data["stage_completed"] is True
        assert s1_data["lab_completed"] is False
        assert s1_data["new_score"] == 120

        # 10. Duplicate Stage 1 submission -> 0 points delta
        res_dup = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/tasks/{stage1_task_id}/submit",
            headers=headers_student,
            json={"flag": "PCA{stage1_recon_ok}"},
        )
        assert res_dup.status_code == 200
        assert res_dup.json()["already_solved"] is True
        assert res_dup.json()["points_delta"] == 0
        assert res_dup.json()["new_score"] == 120

        # 11. Other student's progress is completely isolated (still at Stage 1, score 0)
        res_other = await ac.get(f"/api/v1/advanced-labs/{slug}", headers=headers_other)
        assert res_other.status_code == 200
        assert res_other.json()["user_score"] == 0
        assert res_other.json()["stages"][1]["is_unlocked"] is False

        # 12. Correct Stage 2 flag -> completes lab! (120 + 100 + 30 stage2 bonus + 50 lab bonus = 300)
        res_s2_ok = await ac.post(
            f"/api/v1/advanced-labs/{lab_id}/tasks/{stage2_task_id}/submit",
            headers=headers_student,
            json={"flag": "PCA{stage2_exploit_ok}"},
        )
        assert res_s2_ok.status_code == 200
        s2_data = res_s2_ok.json()
        assert s2_data["correct"] is True
        assert s2_data["lab_completed"] is True
        assert s2_data["new_score"] == 300

        # 13. Final result endpoint
        res_result = await ac.get(f"/api/v1/advanced-labs/{lab_id}/result", headers=headers_student)
        assert res_result.status_code == 200
        assert res_result.json()["status"] == "completed"
        assert res_result.json()["score"] == 300
        assert res_result.json()["hints_used_count"] == 1

        # 14. Unavailable infrastructure lab (Active Directory without AD DC) reports UNAVAILABLE
        ad_payload = {
            **create_payload,
            "slug": f"ad-enum-{uuid.uuid4().hex[:6]}",
            "title": "Active Directory Enumeration",
            "category": "active_directory",
            "environment_type": "unavailable",
        }
        res_ad = await ac.post("/api/v1/admin/advanced-labs", headers=headers_admin, json=ad_payload)
        assert res_ad.status_code == 201
        ad_id = res_ad.json()["id"]
        res_ad_start = await ac.post(f"/api/v1/advanced-labs/{ad_id}/start", headers=headers_student)
        assert res_ad_start.status_code == 200
        assert res_ad_start.json()["execution_status"] == "UNAVAILABLE"
