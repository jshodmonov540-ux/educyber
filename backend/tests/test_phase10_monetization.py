import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.advanced_lab import AdvancedLab, AdvancedLabEnvType
from backend.app.models.monetization import (
    SubscriptionPlan,
    Subscription,
    Payment,
    SubscriptionStatus,
    PaymentStatus,
)


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


async def _create_user(session: AsyncSession, role: UserRole, prefix: str) -> User:
    uid = uuid.uuid4()
    u = User(
        id=uid,
        email=f"{prefix}_{uid.hex[:8]}@example.com",
        full_name=f"{prefix.title()} User",
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    session.add(u)
    await session.commit()
    await session.refresh(u)
    return u


def _payme_basic_auth(secret: str) -> str:
    import base64
    token = base64.b64encode(f"Paycom:{secret}".encode("utf-8")).decode("utf-8")
    return f"Basic {token}"


@pytest.mark.asyncio
async def test_phase10_plans_trial_checkout_webhooks_and_refunds(pg_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "PAYME_MERCHANT_ID", "test_merchant")
    monkeypatch.setattr(settings, "PAYME_SECRET_KEY", "test_payme_secret_key_123")
    monkeypatch.setattr(settings, "PAYME_SANDBOX", True)

    async with pg_session_factory() as db:
        student = await _create_user(db, UserRole.STUDENT, "p10_student")
        admin = await _create_user(db, UserRole.ADMIN, "p10_admin")

    student_headers = {"Authorization": f"Bearer {create_access_token(user_id=student.id, role=student.role.value, email=student.email)}"}
    admin_headers = {"Authorization": f"Bearer {create_access_token(user_id=admin.id, role=admin.role.value, email=admin.email)}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Public plans list
        r = await client.get("/api/v1/monetization/plans")
        assert r.status_code == 200
        plans = r.json()
        slugs = {p["slug"] for p in plans}
        assert {"free", "basic", "pro"}.issubset(slugs)

        # 2. Student cannot access admin monetization endpoints
        r = await client.get("/api/v1/admin/monetization/analytics", headers=student_headers)
        assert r.status_code == 403

        # 3. Start free trial once, reject duplicate trial
        r = await client.post("/api/v1/monetization/trial/start", json={"plan_slug": "pro"}, headers=student_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "trialing"

        r = await client.post("/api/v1/monetization/trial/start", json={"plan_slug": "pro"}, headers=student_headers)
        assert r.status_code == 403

        # 4. Checkout with idempotency_key
        idem_key = f"idem-{uuid.uuid4().hex}"
        r1 = await client.post(
            "/api/v1/monetization/checkout",
            json={
                "plan_slug": "pro",
                "billing_interval": "monthly",
                "provider": "payme",
                "idempotency_key": idem_key,
            },
            headers=student_headers,
        )
        assert r1.status_code == 200
        chk1 = r1.json()
        assert chk1["status"] == "pending"
        payment_id = chk1["payment_id"]

        r2 = await client.post(
            "/api/v1/monetization/checkout",
            json={
                "plan_slug": "pro",
                "billing_interval": "monthly",
                "provider": "payme",
                "idempotency_key": idem_key,
            },
            headers=student_headers,
        )
        assert r2.status_code == 200
        assert r2.json()["payment_id"] == payment_id

        # 5. Invalid Payme Basic Auth -> JSON-RPC -32504
        tiyin = int(Decimal(chk1["amount"]) * Decimal("100"))
        r = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "CheckPerformTransaction",
                "params": {"amount": tiyin, "account": {"order_id": payment_id}},
            },
            headers={"Authorization": "Basic aW52YWxpZDppbnZhbGlk"},
        )
        assert r.status_code == 200
        assert r.json()["error"]["code"] == -32504

        # 6. Amount mismatch Payme JSON-RPC -> -31001
        auth_hdr = {"Authorization": _payme_basic_auth("test_payme_secret_key_123")}
        r = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "CheckPerformTransaction",
                "params": {"amount": 100, "account": {"order_id": payment_id}},
            },
            headers=auth_hdr,
        )
        assert r.status_code == 200
        assert r.json()["error"]["code"] == -31001

        # 7. Valid Payme CreateTransaction + PerformTransaction activates subscription + idempotent replay
        payme_tx = f"ptx_{uuid.uuid4().hex[:12]}"
        r_ct = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "CreateTransaction",
                "params": {"id": payme_tx, "time": int(datetime.now(timezone.utc).timestamp() * 1000), "amount": tiyin, "account": {"order_id": payment_id}},
            },
            headers=auth_hdr,
        )
        assert r_ct.status_code == 200
        assert r_ct.json()["result"]["state"] == 1

        r = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 4, "method": "PerformTransaction", "params": {"id": payme_tx}},
            headers=auth_hdr,
        )
        assert r.status_code == 200
        assert r.json()["result"]["state"] == 2

        # Replay PerformTransaction -> idempotent state 2
        r_dup = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 5, "method": "PerformTransaction", "params": {"id": payme_tx}},
            headers=auth_hdr,
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["result"]["state"] == 2

        # Verify subscription is active
        r = await client.get("/api/v1/monetization/subscription", headers=student_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "active"
        assert r.json()["plan_slug"] == "pro"

        # 8. Admin refund request (PENDING) -> confirm_refund (SUCCEEDED) -> revokes subscription & prevents over-refund
        r = await client.post(
            f"/api/v1/admin/monetization/payments/{payment_id}/refund",
            json={"reason": "Customer requested refund"},
            headers=admin_headers,
        )
        assert r.status_code == 200
        refund_id = r.json()["id"]
        assert r.json()["status"] == "pending"
        assert r.json()["is_provider_confirmed"] is False

        r_dup_ref = await client.post(
            f"/api/v1/admin/monetization/payments/{payment_id}/refund",
            json={"reason": "Duplicate"},
            headers=admin_headers,
        )
        assert r_dup_ref.status_code == 400

        r_conf = await client.post(
            f"/api/v1/admin/monetization/refunds/{refund_id}/confirm",
            headers=admin_headers,
        )
        assert r_conf.status_code == 200
        assert r_conf.json()["status"] == "succeeded"

        r_sub_after = await client.get("/api/v1/monetization/subscription", headers=student_headers)
        assert r_sub_after.status_code == 200
        assert r_sub_after.json()["status"] == "refunded"

        # 9. Admin financial analytics
        r_ana = await client.get("/api/v1/admin/monetization/analytics", headers=admin_headers)
        assert r_ana.status_code == 200
        ana = r_ana.json()
        assert Decimal(ana["gross_collected_amount"]) >= Decimal(chk1["amount"])
        assert Decimal(ana["total_refunded_amount"]) >= Decimal(chk1["amount"])


@pytest.mark.asyncio
async def test_phase10_entitlements_and_referrals(pg_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "PAYME_MERCHANT_ID", "test_merchant")
    monkeypatch.setattr(settings, "PAYME_SECRET_KEY", "test_payme_secret_key_123")

    async with pg_session_factory() as db:
        referrer = await _create_user(db, UserRole.STUDENT, "p10_ref1")
        referred = await _create_user(db, UserRole.STUDENT, "p10_ref2")
        free_user = await _create_user(db, UserRole.STUDENT, "p10_free")

        free_plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "free"))).scalar_one()
        pro_plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one()

        # Assign explicit free subscription to free_user
        db.add(
            Subscription(
                user_id=free_user.id,
                plan_id=free_plan.id,
                status=SubscriptionStatus.ACTIVE.value,
                billing_interval="monthly",
                current_period_start=datetime.now(timezone.utc),
                current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )
        # Assign active pro subscription to referrer
        db.add(
            Subscription(
                user_id=referrer.id,
                plan_id=pro_plan.id,
                status=SubscriptionStatus.ACTIVE.value,
                billing_interval="monthly",
                current_period_start=datetime.now(timezone.utc),
                current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )

        # Create a FILE_BASED Advanced Lab to test entitlement enforcement
        lab = AdvancedLab(
            slug=f"p10-ent-lab-{uuid.uuid4().hex[:8]}",
            title="P10 Entitlement Test Lab",
            description="Test lab for monetization entitlements",
            scenario="Test scenario",
            category="forensics",
            difficulty="intermediate",
            estimated_minutes=30,
            environment_type=AdvancedLabEnvType.FILE_BASED.value,
            is_active=True,
        )
        db.add(lab)
        await db.commit()
        await db.refresh(lab)

    ref1_headers = {"Authorization": f"Bearer {create_access_token(user_id=referrer.id, role=referrer.role.value, email=referrer.email)}"}
    ref2_headers = {"Authorization": f"Bearer {create_access_token(user_id=referred.id, role=referred.role.value, email=referred.email)}"}
    free_headers = {"Authorization": f"Bearer {create_access_token(user_id=free_user.id, role=free_user.role.value, email=free_user.email)}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Free user blocked from starting Advanced Lab (403)
        r = await client.post(f"/api/v1/advanced-labs/{lab.id}/start", headers=free_headers)
        assert r.status_code == 403

        # 2. Pro user (referrer) allowed to start Advanced Lab (200)
        r = await client.post(f"/api/v1/advanced-labs/{lab.id}/start", headers=ref1_headers)
        assert r.status_code == 200

        # 3. Referral dashboard & self-referral rejection
        r_dash = await client.get("/api/v1/monetization/referrals/dashboard", headers=ref1_headers)
        assert r_dash.status_code == 200
        ref_code = r_dash.json()["referral_code"]

        r_self = await client.post(
            "/api/v1/monetization/referrals/apply",
            json={"referral_code": ref_code},
            headers=ref1_headers,
        )
        assert r_self.status_code == 400

        # 4. Referred user applies code; reward NOT issued before payment
        r_apply = await client.post(
            "/api/v1/monetization/referrals/apply",
            json={"referral_code": ref_code},
            headers=ref2_headers,
        )
        assert r_apply.status_code == 200

        r_dash_before = await client.get("/api/v1/monetization/referrals/dashboard", headers=ref1_headers)
        assert r_dash_before.json()["qualified_referrals"] == 0
        assert r_dash_before.json()["total_reward_days"] == 0

        # 5. Referred user completes paid checkout via webhook -> referrer receives reward days
        r_chk = await client.post(
            "/api/v1/monetization/checkout",
            json={
                "plan_slug": "basic",
                "billing_interval": "monthly",
                "provider": "payme",
                "idempotency_key": f"ref-pay-{uuid.uuid4().hex}",
            },
            headers=ref2_headers,
        )
        assert r_chk.status_code == 200
        chk = r_chk.json()

        payme_tx_ref = f"ptx_ref_{uuid.uuid4().hex[:12]}"
        tiyin_ref = int(Decimal(chk["amount"]) * Decimal("100"))
        auth_hdr = {"Authorization": _payme_basic_auth("test_payme_secret_key_123")}
        r_ct = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={
                "jsonrpc": "2.0",
                "id": 10,
                "method": "CreateTransaction",
                "params": {"id": payme_tx_ref, "time": int(datetime.now(timezone.utc).timestamp() * 1000), "amount": tiyin_ref, "account": {"order_id": chk["payment_id"]}},
            },
            headers=auth_hdr,
        )
        assert r_ct.status_code == 200
        r_wh = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 11, "method": "PerformTransaction", "params": {"id": payme_tx_ref}},
            headers=auth_hdr,
        )
        assert r_wh.status_code == 200
        assert r_wh.json()["result"]["state"] == 2

        r_dash_after = await client.get("/api/v1/monetization/referrals/dashboard", headers=ref1_headers)
        assert r_dash_after.json()["qualified_referrals"] == 1
        assert r_dash_after.json()["total_reward_days"] == settings.REFERRAL_REWARD_TRIAL_DAYS
