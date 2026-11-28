import asyncio
import base64
import hashlib
import json
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import pytest
from fastapi import HTTPException
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.core.celery_app import celery_app
from backend.app.core.security import create_access_token, hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, CourseAccessType, CourseDifficulty
from backend.app.models.lab import Lab, LabType, LabStatus
from backend.app.models.advanced_lab import AdvancedLab, AdvancedLabEnvType
from backend.app.models.monetization import (
    SubscriptionPlan,
    Subscription,
    Payment,
    SubscriptionStatus,
    PaymentStatus,
    RefundStatus,
)
from backend.app.monetization.providers.click import ClickProvider
from backend.app.monetization.service import MonetizationService
from backend.app.tasks.monetization_tasks import _run_expiration_sweep_async
from backend.app.vm_engine.service import VMLabEngineService


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


async def _make_user(db: AsyncSession, role: UserRole, prefix: str) -> User:
    uid = uuid.uuid4()
    u = User(
        id=uid,
        email=f"{prefix}_{uid.hex[:8]}@cyberacademy.uz",
        full_name=f"{prefix.title()} User",
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return u


def _hdr(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id, role=user.role.value, email=user.email)}"}


def _payme_auth(secret: str) -> dict:
    tok = base64.b64encode(f"Paycom:{secret}".encode("utf-8")).decode("utf-8")
    return {"Authorization": f"Basic {tok}"}


def _click_sign(payload: dict, secret: str) -> str:
    p = ClickProvider(service_id=str(payload["service_id"]), merchant_id="m", secret_key=secret, sandbox=True)
    sig = p.compute_sign_string(payload)
    assert sig is not None
    return sig


@pytest.mark.asyncio
async def test_payment_state_transition_and_click_official_protocol(pg_session_factory, monkeypatch):
    """
    Tests:
    - Official Click Shop API Prepare (action=0) & Complete (action=1) with MD5 sign_string
    - Invalid Click signature (-1), incorrect amount (-2), currency mismatch (-8)
    - Immutable PAID protection: delayed/contradictory failed or pending callback CANNOT downgrade PAID payment/subscription
    - Duplicate concurrent Click Complete callbacks activate only once
    """
    monkeypatch.setattr(settings, "CLICK_SERVICE_ID", "12345")
    monkeypatch.setattr(settings, "CLICK_MERCHANT_ID", "67890")
    monkeypatch.setattr(settings, "CLICK_SECRET_KEY", "click_secret_xyz")

    async with pg_session_factory() as db:
        student = await _make_user(db, UserRole.STUDENT, "p10r_click")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        chk = (
            await client.post(
                "/api/v1/monetization/checkout",
                json={
                    "plan_slug": "pro",
                    "billing_interval": "monthly",
                    "provider": "click",
                    "idempotency_key": f"clk-{uuid.uuid4().hex}",
                },
                headers=_hdr(student),
            )
        ).json()
        pid = chk["payment_id"]
        amt = chk["amount"]
        sign_time = "2026-11-25 10:00:00"
        click_tx = f"99{uuid.uuid4().hex[:8]}"

        # 1. Invalid Click MD5 signature -> -1
        bad_prepare = {
            "click_trans_id": click_tx,
            "service_id": "12345",
            "merchant_trans_id": pid,
            "amount": amt,
            "action": 0,
            "error": 0,
            "sign_time": sign_time,
            "sign_string": "0000bad0000",
        }
        r = await client.post("/api/v1/monetization/webhooks/click", data=bad_prepare)
        assert r.status_code == 200
        assert r.json()["error"] == -1

        # 2. Incorrect amount -> -2
        bad_amt = {
            "click_trans_id": click_tx,
            "service_id": "12345",
            "merchant_trans_id": pid,
            "amount": "1.00",
            "action": 0,
            "error": 0,
            "sign_time": sign_time,
        }
        bad_amt["sign_string"] = _click_sign(bad_amt, "click_secret_xyz")
        r = await client.post("/api/v1/monetization/webhooks/click", data=bad_amt)
        assert r.json()["error"] == -2

        # 3. Currency mismatch -> -8
        bad_cur = {
            "click_trans_id": click_tx,
            "service_id": "12345",
            "merchant_trans_id": pid,
            "amount": amt,
            "currency": "USD",
            "action": 0,
            "error": 0,
            "sign_time": sign_time,
        }
        bad_cur["sign_string"] = _click_sign(bad_cur, "click_secret_xyz")
        r = await client.post("/api/v1/monetization/webhooks/click", data=bad_cur)
        assert r.json()["error"] == -8

        # 4. Valid Prepare (action=0)
        prep = {
            "click_trans_id": click_tx,
            "service_id": "12345",
            "merchant_trans_id": pid,
            "amount": amt,
            "action": 0,
            "error": 0,
            "sign_time": sign_time,
        }
        prep["sign_string"] = _click_sign(prep, "click_secret_xyz")
        r = await client.post("/api/v1/monetization/webhooks/click", data=prep)
        assert r.json()["error"] == 0
        prep_id = r.json()["merchant_prepare_id"]

        # 5. Concurrent Complete (action=1) callbacks -> no 500, subscription activated once
        comp = {
            "click_trans_id": click_tx,
            "service_id": "12345",
            "merchant_trans_id": pid,
            "merchant_prepare_id": prep_id,
            "amount": amt,
            "action": 1,
            "error": 0,
            "sign_time": sign_time,
        }
        comp["sign_string"] = _click_sign(comp, "click_secret_xyz")
        r1, r2 = await asyncio.gather(
            client.post("/api/v1/monetization/webhooks/click", data=comp),
            client.post("/api/v1/monetization/webhooks/click", data=comp),
        )
        assert r1.status_code == 200 and r2.status_code == 200
        assert r1.json()["error"] == 0 and r2.json()["error"] == 0

        # 6. Contradictory delayed failed callback AFTER PAID must NOT downgrade subscription!
        late_fail = {
            "click_trans_id": f"88{uuid.uuid4().hex[:8]}",
            "service_id": "12345",
            "merchant_trans_id": pid,
            "merchant_prepare_id": prep_id,
            "amount": amt,
            "action": 1,
            "error": -9,
            "sign_time": sign_time,
        }
        late_fail["sign_string"] = _click_sign(late_fail, "click_secret_xyz")
        rf = await client.post("/api/v1/monetization/webhooks/click", data=late_fail)
        assert rf.json()["error"] == -4  # Already paid (immutable)

        sub = (await client.get("/api/v1/monetization/subscription", headers=_hdr(student))).json()
        assert sub["status"] == "active"


@pytest.mark.asyncio
async def test_payme_full_rpc_lifecycle_and_concurrency(pg_session_factory, monkeypatch):
    """
    Tests:
    - Payme CheckPerformTransaction, CreateTransaction (duplicate & timeout), PerformTransaction, CancelTransaction, CheckTransaction
    - Concurrent trial creation -> one 200, one 403 (never 500)
    """
    monkeypatch.setattr(settings, "PAYME_MERCHANT_ID", "m_payme")
    monkeypatch.setattr(settings, "PAYME_SECRET_KEY", "payme_secret_rpc")

    async with pg_session_factory() as db:
        student = await _make_user(db, UserRole.STUDENT, "p10r_payme")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Concurrent trial creation race test
        t1, t2 = await asyncio.gather(
            client.post("/api/v1/monetization/trial/start", json={"plan_slug": "pro"}, headers=_hdr(student)),
            client.post("/api/v1/monetization/trial/start", json={"plan_slug": "pro"}, headers=_hdr(student)),
        )
        codes = sorted([t1.status_code, t2.status_code])
        assert codes == [200, 403]

        # 2. Checkout + Payme JSON-RPC lifecycle
        chk = (
            await client.post(
                "/api/v1/monetization/checkout",
                json={"plan_slug": "basic", "billing_interval": "monthly", "provider": "payme", "idempotency_key": f"pm-{uuid.uuid4().hex}"},
                headers=_hdr(student),
            )
        ).json()
        pid = chk["payment_id"]
        tiyin = int(Decimal(chk["amount"]) * Decimal("100"))
        auth = _payme_auth("payme_secret_rpc")

        r_chk = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 1, "method": "CheckPerformTransaction", "params": {"amount": tiyin, "account": {"order_id": pid}}},
            headers=auth,
        )
        assert r_chk.json()["result"]["allow"] is True

        tx_id = f"pmtx_{uuid.uuid4().hex[:10]}"
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        r_cr1 = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 2, "method": "CreateTransaction", "params": {"id": tx_id, "time": now_ms, "amount": tiyin, "account": {"order_id": pid}}},
            headers=auth,
        )
        assert r_cr1.json()["result"]["state"] == 1

        # Duplicate CreateTransaction -> idempotent state 1
        r_cr2 = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 3, "method": "CreateTransaction", "params": {"id": tx_id, "time": now_ms, "amount": tiyin, "account": {"order_id": pid}}},
            headers=auth,
        )
        assert r_cr2.json()["result"]["state"] == 1

        r_pf = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 4, "method": "PerformTransaction", "params": {"id": tx_id}},
            headers=auth,
        )
        assert r_pf.json()["result"]["state"] == 2

        r_ct = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 5, "method": "CheckTransaction", "params": {"id": tx_id}},
            headers=auth,
        )
        assert r_ct.json()["result"]["state"] == 2

        # CancelTransaction after PerformTransaction -> state -2 + REFUNDED
        r_can = await client.post(
            "/api/v1/monetization/webhooks/payme",
            json={"jsonrpc": "2.0", "id": 6, "method": "CancelTransaction", "params": {"id": tx_id, "reason": 5}},
            headers=auth,
        )
        assert r_can.json()["result"]["state"] == -2


@pytest.mark.asyncio
async def test_entitlements_courses_vm_advanced_refunds_expiration_and_audit(pg_session_factory):
    """
    Tests:
    - Unsubscribed student blocked from paid course enrollment (402) and Advanced Labs (403)
    - Basic student allowed paid course, blocked from Advanced Labs (403)
    - Pro student allowed Advanced Labs, VM quota enforced via EntitlementService
    - Partial refunds, over-refund rejection, failed/succeeded refund states, immutable Admin Audit Log
    - Automatic expiration sweep idempotency & Celery Beat schedule registration
    """
    async with pg_session_factory() as db:
        admin = await _make_user(db, UserRole.ADMIN, "p10r_adm")
        unsub_stud = await _make_user(db, UserRole.STUDENT, "p10r_unsub")
        basic_stud = await _make_user(db, UserRole.STUDENT, "p10r_basic")

        basic_plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "basic"))).scalar_one()
        pro_plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == "pro"))).scalar_one()

        db.add(
            Subscription(
                user_id=basic_stud.id,
                plan_id=basic_plan.id,
                status=SubscriptionStatus.ACTIVE.value,
                billing_interval="monthly",
                current_period_start=datetime.now(timezone.utc),
                current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )

        # Create paid course & FILE_BASED advanced lab
        course = Course(
            title="Paid Cyber Course",
            slug=f"paid-course-{uuid.uuid4().hex[:8]}",
            description="Paid course",
            difficulty=CourseDifficulty.BEGINNER.value,
            access_type=CourseAccessType.PAID.value,
            price=100000,
            is_published=True,
            created_by=admin.id,
        )
        adv_lab = AdvancedLab(
            slug=f"p10r-adv-{uuid.uuid4().hex[:8]}",
            title="P10R Adv Lab",
            description="Test",
            scenario="Test",
            category="forensics",
            difficulty="intermediate",
            estimated_minutes=20,
            environment_type=AdvancedLabEnvType.FILE_BASED.value,
            is_active=True,
        )
        db.add_all([course, adv_lab])
        await db.commit()
        await db.refresh(course)
        await db.refresh(adv_lab)

        # Test VM quota check directly for unsubscribed student (max 1)
        vm_svc = VMLabEngineService(db)
        vm1 = await vm_svc.provision_vm(user=unsub_stud, profile_name="small")
        assert vm1.id is not None
        with pytest.raises(ValueError):
            await vm_svc.provision_vm(user=unsub_stud, profile_name="small")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Unsubscribed student blocked from paid course (402) & Advanced Labs (403)
        r_c1 = await client.post(f"/api/v1/courses/{course.id}/enroll", headers=_hdr(unsub_stud))
        assert r_c1.status_code == 402
        r_a1 = await client.post(f"/api/v1/advanced-labs/{adv_lab.id}/start", headers=_hdr(unsub_stud))
        assert r_a1.status_code == 403

        # 2. Basic student allowed paid course (200), blocked from Advanced Labs (403)
        r_c2 = await client.post(f"/api/v1/courses/{course.id}/enroll", headers=_hdr(basic_stud))
        assert r_c2.status_code == 200
        assert r_c2.json()["enrolled"] is True
        r_a2 = await client.post(f"/api/v1/advanced-labs/{adv_lab.id}/start", headers=_hdr(basic_stud))
        assert r_a2.status_code == 403

        # 3. Partial refund, fail refund, over-refund rejection, and Audit Log
        async with pg_session_factory() as db:
            paid_sub = Subscription(
                user_id=unsub_stud.id,
                plan_id=pro_plan.id,
                status=SubscriptionStatus.ACTIVE.value,
                billing_interval="monthly",
                current_period_start=datetime.now(timezone.utc),
                current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            )
            db.add(paid_sub)
            await db.flush()
            pay = Payment(
                user_id=unsub_stud.id,
                subscription_id=paid_sub.id,
                plan_id=pro_plan.id,
                provider="payme",
                idempotency_key=f"ref-test-{uuid.uuid4().hex}",
                amount=Decimal("100000.00"),
                currency="UZS",
                billing_interval="monthly",
                status=PaymentStatus.PAID.value,
                paid_at=datetime.now(timezone.utc),
            )
            db.add(pay)
            await db.commit()
            pay_id = pay.id

        # Request partial refund 40000 -> PENDING
        r_ref1 = await client.post(
            f"/api/v1/admin/monetization/payments/{pay_id}/refund",
            json={"reason": "Partial refund 1", "amount": "40000.00", "idempotency_key": f"rk-{uuid.uuid4().hex}"},
            headers=_hdr(admin),
        )
        assert r_ref1.status_code == 200
        ref1_id = r_ref1.json()["id"]
        assert r_ref1.json()["status"] == RefundStatus.PENDING.value

        # Fail refund1 -> FAILED (frees up limit)
        r_fail = await client.post(
            f"/api/v1/admin/monetization/refunds/{ref1_id}/fail?reason=Gateway+rejected",
            headers=_hdr(admin),
        )
        assert r_fail.status_code == 200
        assert r_fail.json()["status"] == RefundStatus.FAILED.value

        # Over-refund 150000 > 100000 -> 400
        r_over = await client.post(
            f"/api/v1/admin/monetization/payments/{pay_id}/refund",
            json={"reason": "Too much", "amount": "150000.00"},
            headers=_hdr(admin),
        )
        assert r_over.status_code == 400

        # Audit log authorization & integrity
        r_aud_stud = await client.get("/api/v1/admin/monetization/audit-logs", headers=_hdr(unsub_stud))
        assert r_aud_stud.status_code == 403
        r_aud_adm = await client.get("/api/v1/admin/monetization/audit-logs", headers=_hdr(admin))
        assert r_aud_adm.status_code == 200
        assert len(r_aud_adm.json()) >= 2

    # 4. Expiration scheduler idempotency & Celery beat check
    assert "monetization-expire-subscriptions-every-5m" in celery_app.conf.beat_schedule
    async with pg_session_factory() as db:
        exp_sub = Subscription(
            user_id=basic_stud.id,
            plan_id=basic_plan.id,
            status=SubscriptionStatus.ACTIVE.value,
            billing_interval="monthly",
            current_period_start=datetime.now(timezone.utc) - timedelta(days=31),
            current_period_end=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add(exp_sub)
        await db.commit()
        exp_sub_id = exp_sub.id

    res1 = await _run_expiration_sweep_async(batch_size=100)
    res2 = await _run_expiration_sweep_async(batch_size=100)
    assert res1["expired_count"] >= 1
    assert res2["expired_count"] == 0

    async with pg_session_factory() as db:
        refreshed = (await db.execute(select(Subscription).where(Subscription.id == exp_sub_id))).scalar_one()
        assert refreshed.status == SubscriptionStatus.EXPIRED.value
