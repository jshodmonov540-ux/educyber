from datetime import datetime, timezone, timedelta
import json
from typing import Optional, List
import uuid
from urllib.parse import parse_qs
from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api import deps
from backend.app.core.database import get_db
from backend.app.models.user import User, UserRole
from backend.app.models.monetization import (
    Subscription,
    SubscriptionPlan,
    Payment,
    FinancialAuditLog,
    SubscriptionStatus,
)
from backend.app.monetization.service import MonetizationService
from backend.app.monetization.entitlements import EntitlementService, _ensure_utc
from backend.app.monetization.schemas import (
    SubscriptionPlanResponse,
    PlanCreateRequest,
    PlanUpdateRequest,
    CheckoutRequest,
    CheckoutResponse,
    TrialStartRequest,
    SubscriptionResponse,
    CancelSubscriptionRequest,
    PaymentResponse,
    RefundRequest,
    RefundResponse,
    AdminSubscriptionAdjustRequest,
    ReferralApplyRequest,
    ReferralDashboardResponse,
    FinancialAnalyticsResponse,
    FinancialAuditLogResponse,
)

router = APIRouter()
admin_router = APIRouter()


# ---------------------------------------------------------------------------
# Public Plans & Student Entitlements
# ---------------------------------------------------------------------------

@router.get("/plans", response_model=List[SubscriptionPlanResponse])
async def list_subscription_plans(db: AsyncSession = Depends(get_db)):
    svc = MonetizationService(db)
    return await svc.list_plans(include_inactive=False)


@router.get("/entitlements")
async def get_my_entitlements(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    ent = EntitlementService(db)
    return await ent.get_user_entitlements(current_user)


# ---------------------------------------------------------------------------
# Student Subscription, Trial & Checkout
# ---------------------------------------------------------------------------

@router.get("/subscription", response_model=Optional[SubscriptionResponse])
async def get_my_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = MonetizationService(db)
    return await svc.get_my_subscription(current_user)


@router.post("/trial/start", response_model=SubscriptionResponse)
async def start_free_trial(
    payload: TrialStartRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = MonetizationService(db)
    try:
        await svc.start_free_trial(current_user, plan_slug=payload.plan_slug)
        sub_resp = await svc.get_my_subscription(current_user)
        assert sub_resp is not None
        return sub_resp
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/checkout", response_model=CheckoutResponse)
async def initiate_checkout(
    payload: CheckoutRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = MonetizationService(db)
    try:
        return await svc.initiate_checkout(current_user, payload)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/subscription/cancel", response_model=SubscriptionResponse)
async def cancel_my_subscription(
    payload: CancelSubscriptionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = MonetizationService(db)
    try:
        await svc.cancel_subscription(current_user, immediate=payload.immediate)
        sub_resp = await svc.get_my_subscription(current_user)
        assert sub_resp is not None
        return sub_resp
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/payments", response_model=List[PaymentResponse])
async def list_my_payments(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    res = await db.execute(
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
    )
    return list(res.scalars().all())


# ---------------------------------------------------------------------------
# Referrals
# ---------------------------------------------------------------------------

@router.get("/referrals/dashboard", response_model=ReferralDashboardResponse)
async def get_referral_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = MonetizationService(db)
    return await svc.get_referral_dashboard(current_user)


@router.post("/referrals/apply")
async def apply_referral_code(
    payload: ReferralApplyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(deps.get_current_user),
):
    svc = MonetizationService(db)
    try:
        ref = await svc.register_referral(current_user, payload.referral_code)
        return {"status": ref.status, "referral_id": str(ref.id)}
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ---------------------------------------------------------------------------
# Official Payment Provider Webhooks
# ---------------------------------------------------------------------------

@router.post("/webhooks/payme")
async def handle_payme_jsonrpc_webhook(
    request: Request,
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
):
    """Official Payme Merchant API JSON-RPC 2.0 endpoint (HTTP Basic Auth)."""
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}

    svc = MonetizationService(db)
    return await svc.process_payme_rpc(payload=payload, authorization=authorization)


@router.post("/webhooks/click")
async def handle_click_shop_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Official Click Shop API Prepare (action=0) & Complete (action=1) endpoint (form-urlencoded or JSON)."""
    raw_body = await request.body()
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/x-www-form-urlencoded" in content_type:
        parsed = parse_qs(raw_body.decode("utf-8"), keep_blank_values=True)
        payload = {k: v[0] if len(v) == 1 else v for k, v in parsed.items()}
    else:
        try:
            payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except Exception:
            return {"error": -8, "error_note": "Error in request from click"}

    svc = MonetizationService(db)
    return await svc.process_click_callback(payload=payload)


@router.post("/webhooks/{provider}")
async def handle_payment_webhook(
    provider: str,
    request: Request,
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Noto'g'ri JSON webhook tanasi.")

    sig = x_signature or authorization
    svc = MonetizationService(db)
    try:
        return await svc.process_webhook(
            provider_name=provider,
            payload=payload,
            signature=sig,
            raw_body=raw_body,
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ---------------------------------------------------------------------------
# Admin Monetization Endpoints
# ---------------------------------------------------------------------------

@admin_router.get("/monetization/plans", response_model=List[SubscriptionPlanResponse])
async def admin_list_plans(
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    return await svc.list_plans(include_inactive=True)


@admin_router.post("/monetization/plans", response_model=SubscriptionPlanResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_plan(
    payload: PlanCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    try:
        return await svc.create_plan(payload, admin_user=current_admin)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.patch("/monetization/plans/{plan_id}", response_model=SubscriptionPlanResponse)
async def admin_update_plan(
    plan_id: uuid.UUID,
    payload: PlanUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    try:
        return await svc.update_plan(plan_id, payload, admin_user=current_admin)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@admin_router.get("/monetization/subscriptions", response_model=List[SubscriptionResponse])
async def admin_list_subscriptions(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    stmt = select(Subscription, SubscriptionPlan).join(
        SubscriptionPlan, Subscription.plan_id == SubscriptionPlan.id
    ).order_by(Subscription.created_at.desc())
    if status_filter:
        stmt = stmt.where(Subscription.status == status_filter)
    rows = (await db.execute(stmt)).all()
    return [
        SubscriptionResponse(
            id=sub.id,
            user_id=sub.user_id,
            plan_id=sub.plan_id,
            plan_slug=plan.slug,
            plan_name=plan.name,
            status=sub.status,
            billing_interval=sub.billing_interval,
            current_period_start=sub.current_period_start,
            current_period_end=sub.current_period_end,
            trial_start=sub.trial_start,
            trial_end=sub.trial_end,
            cancel_at_period_end=sub.cancel_at_period_end,
            cancelled_at=sub.cancelled_at,
            created_at=sub.created_at,
        )
        for sub, plan in rows
    ]


@admin_router.patch("/monetization/subscriptions/{subscription_id}", response_model=SubscriptionResponse)
async def admin_adjust_subscription(
    subscription_id: uuid.UUID,
    payload: AdminSubscriptionAdjustRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    sub = (
        await db.execute(select(Subscription).where(Subscription.id == subscription_id).with_for_update())
    ).scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Obuna topilmadi.")
    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id))
    ).scalar_one()

    before_state = {
        "status": sub.status,
        "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
    }

    if payload.status:
        if payload.status not in {s.value for s in SubscriptionStatus}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Noto'g'ri obuna holati.")
        sub.status = payload.status

    if payload.extend_days != 0:
        base_end = _ensure_utc(sub.current_period_end) or datetime.now(timezone.utc)
        sub.current_period_end = base_end + timedelta(days=payload.extend_days)

    sub.admin_notes = payload.admin_notes
    ent = EntitlementService(db)
    await ent.sync_entitlements_for_subscription(
        user_id=sub.user_id,
        plan=plan if sub.status in (SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value) else None,
        status=sub.status,
        expires_at=sub.current_period_end,
    )

    svc = MonetizationService(db)
    await svc.record_audit_log(
        admin_id=current_admin.id,
        action="subscription.adjust",
        target_type="subscription",
        target_id=sub.id,
        target_user_id=sub.user_id,
        before_state=before_state,
        after_state={
            "status": sub.status,
            "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
        },
        reason=payload.admin_notes,
    )
    await db.commit()
    await db.refresh(sub)

    return SubscriptionResponse(
        id=sub.id,
        user_id=sub.user_id,
        plan_id=sub.plan_id,
        plan_slug=plan.slug,
        plan_name=plan.name,
        status=sub.status,
        billing_interval=sub.billing_interval,
        current_period_start=sub.current_period_start,
        current_period_end=sub.current_period_end,
        trial_start=sub.trial_start,
        trial_end=sub.trial_end,
        cancel_at_period_end=sub.cancel_at_period_end,
        cancelled_at=sub.cancelled_at,
        created_at=sub.created_at,
    )


@admin_router.get("/monetization/payments", response_model=List[PaymentResponse])
async def admin_list_payments(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    stmt = select(Payment).order_by(Payment.created_at.desc())
    if status_filter:
        stmt = stmt.where(Payment.status == status_filter)
    res = await db.execute(stmt)
    return list(res.scalars().all())


@admin_router.post("/monetization/payments/{payment_id}/refund", response_model=RefundResponse)
async def admin_refund_payment(
    payment_id: uuid.UUID,
    payload: RefundRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    try:
        return await svc.request_refund(
            payment_id=payment_id,
            reason=payload.reason,
            admin_user=current_admin,
            amount=payload.amount,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.post("/monetization/refunds/{refund_id}/confirm", response_model=RefundResponse)
async def admin_confirm_refund(
    refund_id: uuid.UUID,
    provider_refund_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    try:
        return await svc.confirm_refund(refund_id=refund_id, admin_user=current_admin, provider_refund_id=provider_refund_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.post("/monetization/refunds/{refund_id}/fail", response_model=RefundResponse)
async def admin_fail_refund(
    refund_id: uuid.UUID,
    reason: str = Query(..., min_length=3),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    try:
        return await svc.fail_refund(refund_id=refund_id, admin_user=current_admin, reason=reason)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@admin_router.post("/monetization/subscriptions/expire-sweep")
async def admin_expire_sweep(
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    expired_count = await svc.process_expired_subscriptions()
    return {"expired_count": expired_count}


@admin_router.get("/monetization/analytics", response_model=FinancialAnalyticsResponse)
async def admin_financial_analytics(
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    svc = MonetizationService(db)
    return await svc.get_financial_analytics()


@admin_router.get("/monetization/audit-logs", response_model=List[FinancialAuditLogResponse])
async def admin_list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(deps.require_role(UserRole.ADMIN)),
):
    res = await db.execute(
        select(FinancialAuditLog).order_by(FinancialAuditLog.created_at.desc()).limit(limit)
    )
    return list(res.scalars().all())
