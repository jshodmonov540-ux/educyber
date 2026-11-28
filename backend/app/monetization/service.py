from datetime import datetime, timezone, timedelta
from decimal import Decimal
import logging
from typing import Optional, List, Dict, Any
import uuid
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.config import settings
from backend.app.models.user import User
from backend.app.models.monetization import (
    SubscriptionPlan,
    SubscriptionPlanFeature,
    Subscription,
    Payment,
    PaymentTransaction,
    PaymentWebhookEvent,
    Refund,
    TrialRecord,
    Referral,
    ReferralReward,
    Invoice,
    FinancialAuditLog,
    SubscriptionStatus,
    BillingInterval,
    PaymentStatus,
    RefundStatus,
)
from backend.app.monetization.providers.factory import get_payment_provider
from backend.app.monetization.providers.payme import PaymeProvider
from backend.app.monetization.providers.click import ClickProvider
from backend.app.monetization.entitlements import EntitlementService, _ensure_utc
from backend.app.monetization.schemas import (
    PlanCreateRequest,
    PlanUpdateRequest,
    CheckoutRequest,
    CheckoutResponse,
    SubscriptionResponse,
    FinancialAnalyticsResponse,
    ReferralDashboardResponse,
)

logger = logging.getLogger("monetization.service")

VALID_PAYMENT_TRANSITIONS = {
    PaymentStatus.PENDING.value: {PaymentStatus.PAID.value, PaymentStatus.FAILED.value, PaymentStatus.EXPIRED.value},
    PaymentStatus.PAID.value: {PaymentStatus.REFUNDED.value},
    PaymentStatus.FAILED.value: {PaymentStatus.PAID.value},
    PaymentStatus.EXPIRED.value: set(),
    PaymentStatus.REFUNDED.value: set(),
}

ALLOWED_CURRENCIES = {"UZS", "USD"}


class MonetizationService:
    """Core service for Subscriptions, Trials, Payments, Official Webhooks, Refunds, Referrals, Audit, and Analytics."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.entitlements = EntitlementService(db)

    @staticmethod
    def get_user_referral_code(user_id: uuid.UUID) -> str:
        return f"PCA-{user_id.hex[:8].upper()}"

    async def record_audit_log(
        self,
        admin_id: Optional[uuid.UUID],
        action: str,
        target_type: str,
        target_id: uuid.UUID,
        before_state: Dict[str, Any],
        after_state: Dict[str, Any],
        reason: str,
        target_user_id: Optional[uuid.UUID] = None,
        correlation_id: Optional[str] = None,
    ) -> FinancialAuditLog:
        entry = FinancialAuditLog(
            admin_id=admin_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_user_id=target_user_id,
            before_state=before_state,
            after_state=after_state,
            reason=reason,
            correlation_id=correlation_id or f"aud_{uuid.uuid4().hex[:16]}",
        )
        self.db.add(entry)
        return entry

    # -----------------------------------------------------------------------
    # Subscription Plans (Public & Admin)
    # -----------------------------------------------------------------------

    async def list_plans(self, include_inactive: bool = False) -> List[SubscriptionPlan]:
        stmt = (
            select(SubscriptionPlan)
            .options(selectinload(SubscriptionPlan.features))
            .order_by(SubscriptionPlan.display_order)
        )
        if not include_inactive:
            stmt = stmt.where(SubscriptionPlan.is_active == True)  # noqa: E712
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def create_plan(self, payload: PlanCreateRequest, admin_user: Optional[User] = None) -> SubscriptionPlan:
        plan = SubscriptionPlan(
            slug=payload.slug.lower().strip(),
            name=payload.name,
            description=payload.description,
            price_monthly=payload.price_monthly,
            price_annual=payload.price_annual,
            currency=payload.currency.upper(),
            trial_days=payload.trial_days,
            is_trial_eligible=payload.is_trial_eligible,
            max_active_labs=payload.max_active_labs,
            max_lab_runtime_minutes=payload.max_lab_runtime_minutes,
            vm_resource_profile=payload.vm_resource_profile,
            is_active=payload.is_active,
            display_order=payload.display_order,
        )
        self.db.add(plan)
        await self.db.flush()
        for f in payload.features:
            self.db.add(
                SubscriptionPlanFeature(
                    plan_id=plan.id,
                    feature_key=f.feature_key,
                    feature_value=f.feature_value,
                )
            )
        if admin_user:
            await self.record_audit_log(
                admin_id=admin_user.id,
                action="plan.create",
                target_type="plan",
                target_id=plan.id,
                before_state={},
                after_state={"slug": plan.slug, "price_monthly": str(plan.price_monthly), "currency": plan.currency},
                reason="Admin created subscription plan",
            )
        await self.db.commit()
        res = await self.db.execute(
            select(SubscriptionPlan)
            .options(selectinload(SubscriptionPlan.features))
            .where(SubscriptionPlan.id == plan.id)
        )
        return res.scalar_one()

    async def update_plan(
        self, plan_id: uuid.UUID, payload: PlanUpdateRequest, admin_user: Optional[User] = None
    ) -> SubscriptionPlan:
        res = await self.db.execute(
            select(SubscriptionPlan)
            .options(selectinload(SubscriptionPlan.features))
            .where(SubscriptionPlan.id == plan_id)
        )
        plan = res.scalar_one_or_none()
        if not plan:
            raise ValueError("Obuna tarifi topilmadi.")

        before_state = {
            "name": plan.name,
            "price_monthly": str(plan.price_monthly),
            "price_annual": str(plan.price_annual),
            "is_active": plan.is_active,
        }
        data = payload.model_dump(exclude_unset=True)
        features = data.pop("features", None)
        for k, v in data.items():
            setattr(plan, k, v)

        if features is not None:
            for old in list(plan.features):
                await self.db.delete(old)
            await self.db.flush()
            for f in features:
                self.db.add(
                    SubscriptionPlanFeature(
                        plan_id=plan.id,
                        feature_key=f["feature_key"],
                        feature_value=f["feature_value"],
                    )
                )

        if admin_user:
            await self.record_audit_log(
                admin_id=admin_user.id,
                action="plan.update",
                target_type="plan",
                target_id=plan.id,
                before_state=before_state,
                after_state={
                    "name": plan.name,
                    "price_monthly": str(plan.price_monthly),
                    "price_annual": str(plan.price_annual),
                    "is_active": plan.is_active,
                },
                reason="Admin updated subscription plan",
            )
        await self.db.commit()
        res = await self.db.execute(
            select(SubscriptionPlan)
            .options(selectinload(SubscriptionPlan.features))
            .where(SubscriptionPlan.id == plan.id)
        )
        return res.scalar_one()

    # -----------------------------------------------------------------------
    # Free Trial (PostgreSQL Advisory Lock + Savepoint Safe)
    # -----------------------------------------------------------------------

    async def start_free_trial(self, user: User, plan_slug: str = "pro") -> Subscription:
        plan_res = await self.db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.slug == plan_slug.lower(),
                SubscriptionPlan.is_active == True,  # noqa: E712
            )
        )
        plan = plan_res.scalar_one_or_none()
        if not plan or not plan.is_trial_eligible or plan.trial_days <= 0:
            raise ValueError("Tanlangan tarif bepul sinov (trial) uchun mos emas.")

        # Acquire transaction-scoped advisory lock per user to serialize concurrent trial requests
        await self.db.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {"lock_key": f"trial:{user.id}"},
        )

        existing_trial = await self.db.execute(
            select(TrialRecord).where(TrialRecord.user_id == user.id)
        )
        if existing_trial.scalar_one_or_none():
            raise PermissionError("Bepul sinov muddati har bir foydalanuvchiga faqat bir marta beriladi.")

        now = datetime.now(timezone.utc)
        trial_end = now + timedelta(days=plan.trial_days)

        try:
            async with self.db.begin_nested():
                sub = Subscription(
                    user_id=user.id,
                    plan_id=plan.id,
                    status=SubscriptionStatus.TRIALING.value,
                    billing_interval=BillingInterval.MONTHLY.value,
                    trial_start=now,
                    trial_end=trial_end,
                    current_period_start=now,
                    current_period_end=trial_end,
                )
                self.db.add(sub)
                await self.db.flush()

                self.db.add(
                    TrialRecord(
                        user_id=user.id,
                        plan_id=plan.id,
                        subscription_id=sub.id,
                        started_at=now,
                        expires_at=trial_end,
                    )
                )
                await self.db.flush()
        except IntegrityError:
            raise PermissionError("Bepul sinov muddati har bir foydalanuvchiga faqat bir marta beriladi.")

        await self.entitlements.sync_entitlements_for_subscription(
            user_id=user.id,
            plan=plan,
            status=SubscriptionStatus.TRIALING.value,
            expires_at=trial_end,
        )
        await self.db.commit()
        await self.db.refresh(sub)
        return sub

    # -----------------------------------------------------------------------
    # Checkout & Payment Initiation
    # -----------------------------------------------------------------------

    async def initiate_checkout(self, user: User, req: CheckoutRequest) -> CheckoutResponse:
        existing_pay_res = await self.db.execute(
            select(Payment).where(Payment.idempotency_key == req.idempotency_key)
        )
        existing_pay = existing_pay_res.scalar_one_or_none()
        if existing_pay:
            if existing_pay.user_id != user.id:
                raise PermissionError("Idempotency kaliti boshqa foydalanuvchiga tegishli.")
            provider_obj = get_payment_provider(existing_pay.provider)
            return CheckoutResponse(
                payment_id=existing_pay.id,
                provider=existing_pay.provider,
                provider_transaction_id=existing_pay.provider_transaction_id,
                amount=existing_pay.amount,
                currency=existing_pay.currency,
                status=existing_pay.status,
                checkout_url=existing_pay.checkout_url,
                is_sandbox=True,
                is_configured=provider_obj.is_configured,
                message="Mavjud to'lov sessiyasi qaytarildi (idempotent).",
            )

        plan_res = await self.db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.slug == req.plan_slug.lower(),
                SubscriptionPlan.is_active == True,  # noqa: E712
            )
        )
        plan = plan_res.scalar_one_or_none()
        if not plan:
            raise ValueError("Tanlangan obuna tarifi topilmadi.")

        amount = plan.price_annual if req.billing_interval == "annual" else plan.price_monthly
        if amount <= Decimal("0.00"):
            raise ValueError("Bepul tarif uchun to'lov talab qilinmaydi.")

        provider = get_payment_provider(req.provider)
        now = datetime.now(timezone.utc)

        sub = Subscription(
            user_id=user.id,
            plan_id=plan.id,
            status=SubscriptionStatus.PENDING.value,
            billing_interval=req.billing_interval,
        )
        self.db.add(sub)
        await self.db.flush()

        payment = Payment(
            user_id=user.id,
            subscription_id=sub.id,
            plan_id=plan.id,
            provider=provider.provider_name,
            idempotency_key=req.idempotency_key,
            amount=amount,
            currency=plan.currency,
            billing_interval=req.billing_interval,
            status=PaymentStatus.PENDING.value,
            expires_at=now + timedelta(minutes=30),
        )
        self.db.add(payment)
        await self.db.flush()

        prov_res = await provider.create_payment(
            payment_id=payment.id,
            amount=amount,
            currency=plan.currency,
            description=f"{plan.name} ({req.billing_interval})",
            return_url=req.return_url,
        )
        payment.provider_transaction_id = prov_res.provider_transaction_id
        payment.checkout_url = prov_res.checkout_url

        self.db.add(
            PaymentTransaction(
                payment_id=payment.id,
                event_type="created",
                amount=amount,
                status=PaymentStatus.PENDING.value,
                provider_reference=prov_res.provider_transaction_id,
                metadata_json={"is_sandbox": prov_res.is_sandbox, "is_configured": prov_res.is_configured},
            )
        )
        await self.db.commit()
        await self.db.refresh(payment)

        return CheckoutResponse(
            payment_id=payment.id,
            provider=payment.provider,
            provider_transaction_id=payment.provider_transaction_id,
            amount=payment.amount,
            currency=payment.currency,
            status=payment.status,
            checkout_url=payment.checkout_url,
            is_sandbox=prov_res.is_sandbox,
            is_configured=prov_res.is_configured,
            message=prov_res.message,
        )

    # -----------------------------------------------------------------------
    # Internal Helpers: Safe Event Recording & Payment Activation
    # -----------------------------------------------------------------------

    async def _record_webhook_event_idempotent(
        self,
        provider: str,
        provider_event_id: str,
        payment_id: Optional[uuid.UUID],
        event_type: str,
        signature_valid: bool,
        processed: bool,
        payload: Dict[str, Any],
    ) -> bool:
        """
        Inserts PaymentWebhookEvent safely under a savepoint.
        Returns True if newly inserted, False if duplicate (provider, provider_event_id).
        """
        # Sanitize any sensitive header/secret fields before persisting
        safe_payload = {k: v for k, v in payload.items() if k.lower() not in {"secret", "secret_key", "password", "authorization"}}
        try:
            async with self.db.begin_nested():
                self.db.add(
                    PaymentWebhookEvent(
                        provider=provider,
                        provider_event_id=provider_event_id,
                        payment_id=payment_id,
                        event_type=event_type,
                        signature_valid=signature_valid,
                        processed=processed,
                        payload_json=safe_payload,
                    )
                )
                await self.db.flush()
            return True
        except IntegrityError:
            return False

    @staticmethod
    def _validate_currency(webhook_currency: Optional[str], payment_currency: str) -> None:
        if webhook_currency is None:
            raise ValueError("Webhook valyuta maydoni ko'rsatilmagan.")
        cur = str(webhook_currency).strip().upper()
        if cur not in ALLOWED_CURRENCIES:
            raise ValueError(f"Noto'g'ri valyuta formati: '{cur}'.")
        if cur != payment_currency.upper():
            raise ValueError(f"Valyuta mos kelmadi: kutilgan '{payment_currency}', kelgan '{cur}'.")

    async def _activate_paid_payment(self, payment: Payment, now: datetime) -> None:
        """Marks payment PAID, issues Invoice, activates/extends Subscription & Entitlements, qualifies Referral."""
        payment.status = PaymentStatus.PAID.value
        payment.paid_at = now

        self.db.add(
            PaymentTransaction(
                payment_id=payment.id,
                event_type="paid",
                amount=payment.amount,
                status=PaymentStatus.PAID.value,
                provider_reference=payment.provider_transaction_id,
            )
        )
        self.db.add(
            Invoice(
                invoice_number=f"INV-{now.strftime('%Y%m%d')}-{payment.id.hex[:8].upper()}",
                payment_id=payment.id,
                user_id=payment.user_id,
                amount=payment.amount,
                currency=payment.currency,
                status="paid",
                issued_at=now,
            )
        )

        plan = (
            await self.db.execute(
                select(SubscriptionPlan).where(SubscriptionPlan.id == payment.plan_id)
            )
        ).scalar_one()
        days = 365 if payment.billing_interval == BillingInterval.ANNUAL.value else 30

        if payment.subscription_id:
            sub = (
                await self.db.execute(
                    select(Subscription).where(Subscription.id == payment.subscription_id).with_for_update()
                )
            ).scalar_one_or_none()
            if sub:
                base_start = (
                    _ensure_utc(sub.current_period_end)
                    if sub.status == SubscriptionStatus.ACTIVE.value
                    and sub.current_period_end
                    and _ensure_utc(sub.current_period_end) > now
                    else now
                )
                sub.status = SubscriptionStatus.ACTIVE.value
                sub.current_period_start = sub.current_period_start or now
                sub.current_period_end = base_start + timedelta(days=days)
                sub.cancel_at_period_end = False

                await self.entitlements.sync_entitlements_for_subscription(
                    user_id=payment.user_id,
                    plan=plan,
                    status=SubscriptionStatus.ACTIVE.value,
                    expires_at=sub.current_period_end,
                )

        await self._qualify_referral_on_paid_subscription(payment.user_id)

    # -----------------------------------------------------------------------
    # Official Payme Merchant JSON-RPC 2.0 Handler
    # -----------------------------------------------------------------------

    async def process_payme_rpc(
        self, payload: Dict[str, Any], authorization: Optional[str]
    ) -> Dict[str, Any]:
        rpc_id = payload.get("id")
        method = payload.get("method")
        params = payload.get("params") or {}
        payme = PaymeProvider()

        if not payme.verify_basic_auth(authorization):
            await self._record_webhook_event_idempotent(
                provider="payme",
                provider_event_id=f"payme_unauth_{uuid.uuid4().hex[:10]}",
                payment_id=None,
                event_type=str(method or "unknown"),
                signature_valid=False,
                processed=False,
                payload=payload,
            )
            await self.db.commit()
            return PaymeProvider.jsonrpc_error(
                rpc_id, PaymeProvider.ERR_UNAUTHORIZED, "Ruxsat yo'q", "Недостаточно привилегий", "Insufficient privilege"
            )

        if method not in {
            "CheckPerformTransaction",
            "CreateTransaction",
            "PerformTransaction",
            "CancelTransaction",
            "CheckTransaction",
        }:
            return PaymeProvider.jsonrpc_error(
                rpc_id, PaymeProvider.ERR_METHOD_NOT_FOUND, "Metod topilmadi", "Метод не найден", "Method not found"
            )

        # Resolve payment by account.order_id or provider_transaction_id (params["id"])
        account = params.get("account") or {}
        order_id_str = account.get("order_id")
        payme_tx_id = params.get("id")

        payment: Optional[Payment] = None
        if order_id_str:
            try:
                pid = uuid.UUID(str(order_id_str))
                payment = (
                    await self.db.execute(select(Payment).where(Payment.id == pid).with_for_update())
                ).scalar_one_or_none()
            except ValueError:
                payment = None
        elif payme_tx_id:
            payment = (
                await self.db.execute(
                    select(Payment).where(Payment.provider_transaction_id == str(payme_tx_id)).with_for_update()
                )
            ).scalar_one_or_none()

        if method == "CheckPerformTransaction":
            if not payment:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_ORDER_NOT_FOUND, "Buyurtma topilmadi", "Заказ не найден", "Order not found", "order_id"
                )
            if payment.currency.upper() != "UZS":
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_INVALID_AMOUNT, "Valyuta noto'g'ri", "Неверная валюта", "Invalid currency", "currency"
                )
            if payment.status in (PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value, PaymentStatus.FAILED.value):
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "Tranzaksiyani bajarib bo'lmaydi", "Невозможно выполнить операцию", "Cannot perform operation"
                )
            expected_tiyin = PaymeProvider.to_tiyin(payment.amount)
            if int(params.get("amount", -1)) != expected_tiyin:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_INVALID_AMOUNT, "Noto'g'ri summa", "Неверная сумма", "Incorrect amount", "amount"
                )
            return PaymeProvider.jsonrpc_result(rpc_id, {"allow": True})

        if method == "CreateTransaction":
            if not payment:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_ORDER_NOT_FOUND, "Buyurtma topilmadi", "Заказ не найден", "Order not found", "order_id"
                )
            expected_tiyin = PaymeProvider.to_tiyin(payment.amount)
            if int(params.get("amount", -1)) != expected_tiyin:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_INVALID_AMOUNT, "Noto'g'ri summa", "Неверная сумма", "Incorrect amount", "amount"
                )
            if not payme_tx_id:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "Tranzaksiya ID yo'q", "Отсутствует ID транзакции", "Missing transaction id"
                )

            now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
            req_time_ms = int(params.get("time") or now_ms)

            # Duplicate CreateTransaction with same tx_id
            if payment.provider_transaction_id == str(payme_tx_id):
                if payment.status == PaymentStatus.FAILED.value:
                    return PaymeProvider.jsonrpc_error(
                        rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "Tranzaksiya bekor qilingan", "Транзакция отменена", "Transaction cancelled"
                    )
                if now_ms - req_time_ms > PaymeProvider.TX_TIMEOUT_MS:
                    payment.status = PaymentStatus.EXPIRED.value
                    await self.db.commit()
                    return PaymeProvider.jsonrpc_error(
                        rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "Tranzaksiya muddati tugagan", "Тайм-аут транзакции", "Transaction timeout"
                    )
                state = PaymeProvider.STATE_COMPLETED if payment.status == PaymentStatus.PAID.value else PaymeProvider.STATE_CREATED
                return PaymeProvider.jsonrpc_result(
                    rpc_id,
                    {"create_time": req_time_ms, "transaction": str(payment.id), "state": state},
                )

            # Conflicting tx_id if payment is already bound to a different real Payme tx or terminal state
            if payment.status != PaymentStatus.PENDING.value:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "To'lov holati mos emas", "Неверный статус платежа", "Invalid payment state"
                )
            if payment.provider_transaction_id and not payment.provider_transaction_id.startswith("payme_"):
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "Boshqa tranzaksiya biriktirilgan", "Привязана другая транзакция", "Another transaction bound"
                )

            payment.provider_transaction_id = str(payme_tx_id)
            await self._record_webhook_event_idempotent(
                provider="payme",
                provider_event_id=f"payme_create_{payme_tx_id}",
                payment_id=payment.id,
                event_type="CreateTransaction",
                signature_valid=True,
                processed=True,
                payload=payload,
            )
            await self.db.commit()
            return PaymeProvider.jsonrpc_result(
                rpc_id,
                {"create_time": req_time_ms, "transaction": str(payment.id), "state": PaymeProvider.STATE_CREATED},
            )

        if method == "PerformTransaction":
            if not payment:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_TRANSACTION_NOT_FOUND, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found"
                )
            now = datetime.now(timezone.utc)
            now_ms = int(now.timestamp() * 1000)

            if payment.status == PaymentStatus.PAID.value:
                perform_ms = int(_ensure_utc(payment.paid_at).timestamp() * 1000) if payment.paid_at else now_ms
                await self.db.commit()
                return PaymeProvider.jsonrpc_result(
                    rpc_id,
                    {"transaction": str(payment.id), "perform_time": perform_ms, "state": PaymeProvider.STATE_COMPLETED},
                )
            if payment.status != PaymentStatus.PENDING.value:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_CANNOT_PERFORM, "Tranzaksiyani tasdiqlab bo'lmaydi", "Невозможно выполнить транзакцию", "Cannot perform transaction"
                )

            await self._record_webhook_event_idempotent(
                provider="payme",
                provider_event_id=f"payme_perform_{payme_tx_id}",
                payment_id=payment.id,
                event_type="PerformTransaction",
                signature_valid=True,
                processed=True,
                payload=payload,
            )
            await self._activate_paid_payment(payment, now)
            await self.db.commit()
            return PaymeProvider.jsonrpc_result(
                rpc_id,
                {"transaction": str(payment.id), "perform_time": now_ms, "state": PaymeProvider.STATE_COMPLETED},
            )

        if method == "CancelTransaction":
            if not payment:
                return PaymeProvider.jsonrpc_error(
                    rpc_id, PaymeProvider.ERR_TRANSACTION_NOT_FOUND, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found"
                )
            now = datetime.now(timezone.utc)
            now_ms = int(now.timestamp() * 1000)
            reason = str(params.get("reason") or "Cancelled via Payme")

            await self._record_webhook_event_idempotent(
                provider="payme",
                provider_event_id=f"payme_cancel_{payme_tx_id}",
                payment_id=payment.id,
                event_type="CancelTransaction",
                signature_valid=True,
                processed=True,
                payload=payload,
            )

            if payment.status == PaymentStatus.PENDING.value:
                payment.status = PaymentStatus.FAILED.value
                await self.db.commit()
                return PaymeProvider.jsonrpc_result(
                    rpc_id,
                    {"transaction": str(payment.id), "cancel_time": now_ms, "state": PaymeProvider.STATE_CANCELLED_BEFORE_COMPLETE},
                )
            if payment.status == PaymentStatus.PAID.value:
                # Official Payme CancelTransaction after PerformTransaction triggers refund
                payment.status = PaymentStatus.REFUNDED.value
                self.db.add(
                    Refund(
                        payment_id=payment.id,
                        user_id=payment.user_id,
                        idempotency_key=f"payme_cancel_{payme_tx_id}",
                        amount=payment.amount,
                        currency=payment.currency,
                        reason=f"Payme CancelTransaction reason={reason}",
                        status=RefundStatus.SUCCEEDED.value,
                        provider_refund_id=str(payme_tx_id),
                        is_provider_confirmed=True,
                        processed_at=now,
                    )
                )
                if payment.subscription_id:
                    sub = (
                        await self.db.execute(select(Subscription).where(Subscription.id == payment.subscription_id))
                    ).scalar_one_or_none()
                    if sub:
                        sub.status = SubscriptionStatus.REFUNDED.value
                        await self.entitlements.sync_entitlements_for_subscription(
                            user_id=payment.user_id, plan=None, status=SubscriptionStatus.REFUNDED.value, expires_at=now
                        )
                await self.db.commit()
                return PaymeProvider.jsonrpc_result(
                    rpc_id,
                    {"transaction": str(payment.id), "cancel_time": now_ms, "state": PaymeProvider.STATE_CANCELLED_AFTER_COMPLETE},
                )

            state = (
                PaymeProvider.STATE_CANCELLED_AFTER_COMPLETE
                if payment.status == PaymentStatus.REFUNDED.value
                else PaymeProvider.STATE_CANCELLED_BEFORE_COMPLETE
            )
            await self.db.commit()
            return PaymeProvider.jsonrpc_result(
                rpc_id,
                {"transaction": str(payment.id), "cancel_time": now_ms, "state": state},
            )

        # CheckTransaction
        if not payment:
            return PaymeProvider.jsonrpc_error(
                rpc_id, PaymeProvider.ERR_TRANSACTION_NOT_FOUND, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found"
            )
        create_ms = int(_ensure_utc(payment.created_at).timestamp() * 1000)
        perform_ms = int(_ensure_utc(payment.paid_at).timestamp() * 1000) if payment.paid_at else 0
        state_map = {
            PaymentStatus.PENDING.value: PaymeProvider.STATE_CREATED,
            PaymentStatus.PAID.value: PaymeProvider.STATE_COMPLETED,
            PaymentStatus.FAILED.value: PaymeProvider.STATE_CANCELLED_BEFORE_COMPLETE,
            PaymentStatus.EXPIRED.value: PaymeProvider.STATE_CANCELLED_BEFORE_COMPLETE,
            PaymentStatus.REFUNDED.value: PaymeProvider.STATE_CANCELLED_AFTER_COMPLETE,
        }
        return PaymeProvider.jsonrpc_result(
            rpc_id,
            {
                "create_time": create_ms,
                "perform_time": perform_ms,
                "cancel_time": 0,
                "transaction": str(payment.id),
                "state": state_map.get(payment.status, PaymeProvider.STATE_CREATED),
                "reason": None,
            },
        )

    # -----------------------------------------------------------------------
    # Official Click Shop API (Prepare & Complete) Handler
    # -----------------------------------------------------------------------

    async def process_click_callback(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        click = ClickProvider()
        ver = await click.process_webhook(payload=payload, signature=None, raw_body=None)
        click_trans_id = str(payload.get("click_trans_id") or "")
        merchant_trans_id = str(payload.get("merchant_trans_id") or "")
        action = str(payload.get("action") if payload.get("action") is not None else "")

        if not ver.signature_valid:
            await self._record_webhook_event_idempotent(
                provider="click",
                provider_event_id=ver.provider_event_id or f"click_bad_{uuid.uuid4().hex[:8]}",
                payment_id=ver.payment_id,
                event_type=ver.event_type,
                signature_valid=False,
                processed=False,
                payload=payload,
            )
            await self.db.commit()
            return {"error": ClickProvider.ERR_SIGN_CHECK_FAILED, "error_note": "SIGN CHECK FAILED!"}

        if action not in ("0", "1"):
            return {"error": ClickProvider.ERR_ACTION_NOT_FOUND, "error_note": "Action not found"}

        if not ver.payment_id:
            return {"error": ClickProvider.ERR_USER_OR_ORDER_NOT_FOUND, "error_note": "Order does not exist"}

        payment = (
            await self.db.execute(select(Payment).where(Payment.id == ver.payment_id).with_for_update())
        ).scalar_one_or_none()
        if not payment:
            return {"error": ClickProvider.ERR_USER_OR_ORDER_NOT_FOUND, "error_note": "Order does not exist"}

        # Currency validation
        try:
            self._validate_currency(ver.currency, payment.currency)
        except ValueError as e:
            return {"error": ClickProvider.ERR_ERROR_IN_REQUEST, "error_note": str(e)}

        # Amount validation
        if ver.amount is None or ver.amount != payment.amount:
            return {"error": ClickProvider.ERR_INCORRECT_AMOUNT, "error_note": "Incorrect parameter amount"}

        if payment.status == PaymentStatus.REFUNDED.value:
            return {"error": ClickProvider.ERR_TRANSACTION_CANCELLED, "error_note": "Transaction cancelled"}

        # Duplicate event protection (safe under concurrency)
        is_new = await self._record_webhook_event_idempotent(
            provider="click",
            provider_event_id=ver.provider_event_id,
            payment_id=payment.id,
            event_type=ver.event_type,
            signature_valid=True,
            processed=True,
            payload=payload,
        )
        if not is_new:
            await self.db.commit()
            return {
                "click_trans_id": click_trans_id,
                "merchant_trans_id": merchant_trans_id,
                "merchant_prepare_id": str(payment.id),
                "merchant_confirm_id": str(payment.id),
                "error": ClickProvider.ERR_SUCCESS,
                "error_note": "Success (duplicate ignored)",
            }

        # Action 0: Prepare
        if action == "0":
            if payment.status == PaymentStatus.PAID.value:
                await self.db.commit()
                return {"error": ClickProvider.ERR_ALREADY_PAID, "error_note": "Already paid"}
            if payment.status == PaymentStatus.FAILED.value:
                await self.db.commit()
                return {"error": ClickProvider.ERR_TRANSACTION_CANCELLED, "error_note": "Transaction cancelled"}
            payment.provider_transaction_id = click_trans_id
            await self.db.commit()
            return {
                "click_trans_id": click_trans_id,
                "merchant_trans_id": merchant_trans_id,
                "merchant_prepare_id": str(payment.id),
                "error": ClickProvider.ERR_SUCCESS,
                "error_note": "Success",
            }

        # Action 1: Complete
        if ver.event_type == "payment.failed":
            # Immutable PAID protection: never downgrade an already PAID payment
            if payment.status == PaymentStatus.PAID.value:
                self.db.add(
                    PaymentTransaction(
                        payment_id=payment.id,
                        event_type="contradictory_failed_ignored",
                        amount=payment.amount,
                        status=payment.status,
                        provider_reference=click_trans_id,
                    )
                )
                await self.db.commit()
                return {"error": ClickProvider.ERR_ALREADY_PAID, "error_note": "Already paid (immutable)"}

            payment.status = PaymentStatus.FAILED.value
            self.db.add(
                PaymentTransaction(
                    payment_id=payment.id,
                    event_type="failed",
                    amount=payment.amount,
                    status=PaymentStatus.FAILED.value,
                    provider_reference=click_trans_id,
                )
            )
            await self.db.commit()
            return {"error": ClickProvider.ERR_TRANSACTION_CANCELLED, "error_note": "Transaction cancelled"}

        if payment.status == PaymentStatus.PAID.value:
            await self.db.commit()
            return {
                "click_trans_id": click_trans_id,
                "merchant_trans_id": merchant_trans_id,
                "merchant_confirm_id": str(payment.id),
                "error": ClickProvider.ERR_ALREADY_PAID,
                "error_note": "Already paid",
            }

        if payment.status not in VALID_PAYMENT_TRANSITIONS or PaymentStatus.PAID.value not in VALID_PAYMENT_TRANSITIONS[payment.status]:
            await self.db.commit()
            return {"error": ClickProvider.ERR_TRANSACTION_CANCELLED, "error_note": "Invalid payment state"}

        now = datetime.now(timezone.utc)
        await self._activate_paid_payment(payment, now)
        await self.db.commit()
        return {
            "click_trans_id": click_trans_id,
            "merchant_trans_id": merchant_trans_id,
            "merchant_confirm_id": str(payment.id),
            "error": ClickProvider.ERR_SUCCESS,
            "error_note": "Success",
        }

    # -----------------------------------------------------------------------
    # Generic Signed Webhook Fallback (Strict State Machine + Currency + Concurrency)
    # -----------------------------------------------------------------------

    async def process_webhook(
        self,
        provider_name: str,
        payload: Dict[str, Any],
        signature: Optional[str],
        raw_body: bytes,
    ) -> Dict[str, Any]:
        provider = get_payment_provider(provider_name)
        ver = await provider.process_webhook(payload=payload, signature=signature, raw_body=raw_body)

        if not ver.provider_event_id:
            raise ValueError("Webhook event_id ko'rsatilmagan.")

        if not ver.signature_valid:
            await self._record_webhook_event_idempotent(
                provider=provider.provider_name,
                provider_event_id=ver.provider_event_id,
                payment_id=ver.payment_id,
                event_type=ver.event_type,
                signature_valid=False,
                processed=False,
                payload=payload,
            )
            await self.db.commit()
            raise PermissionError("Webhook imzosi (signature) yaroqsiz.")

        payment_stmt = select(Payment).with_for_update()
        if ver.payment_id:
            payment_stmt = payment_stmt.where(Payment.id == ver.payment_id)
        elif ver.provider_transaction_id:
            payment_stmt = payment_stmt.where(Payment.provider_transaction_id == ver.provider_transaction_id)
        else:
            raise ValueError("Webhook to'lov identifikatorini o'z ichiga olmaydi.")

        payment = (await self.db.execute(payment_stmt)).scalar_one_or_none()
        if not payment:
            raise ValueError("To'lov yozuvi topilmadi.")

        is_new = await self._record_webhook_event_idempotent(
            provider=provider.provider_name,
            provider_event_id=ver.provider_event_id,
            payment_id=payment.id,
            event_type=ver.event_type,
            signature_valid=True,
            processed=True,
            payload=payload,
        )
        if not is_new:
            await self.db.commit()
            return {"status": "duplicate_ignored", "event_id": ver.provider_event_id}

        # Validate currency & amount
        self._validate_currency(ver.currency, payment.currency)
        if ver.amount is not None and ver.amount != payment.amount:
            raise ValueError("To'lov summasi tarif narxiga mos kelmadi.")

        if ver.event_type in ("payment.failed", "payment.pending"):
            # Immutable PAID protection
            if payment.status in (PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value):
                self.db.add(
                    PaymentTransaction(
                        payment_id=payment.id,
                        event_type="contradictory_ignored",
                        amount=payment.amount,
                        status=payment.status,
                        provider_reference=ver.provider_transaction_id,
                        metadata_json={"ignored_event_type": ver.event_type},
                    )
                )
                await self.db.commit()
                return {"status": "ignored_immutable_paid", "payment_id": str(payment.id)}

            if ver.event_type == "payment.failed":
                payment.status = PaymentStatus.FAILED.value
                self.db.add(
                    PaymentTransaction(
                        payment_id=payment.id,
                        event_type="failed",
                        amount=payment.amount,
                        status=PaymentStatus.FAILED.value,
                        provider_reference=ver.provider_transaction_id,
                    )
                )
            await self.db.commit()
            return {"status": "failed_recorded", "payment_id": str(payment.id)}

        if ver.event_type == "payment.paid":
            if payment.status == PaymentStatus.PAID.value:
                await self.db.commit()
                return {"status": "already_paid", "payment_id": str(payment.id)}
            if PaymentStatus.PAID.value not in VALID_PAYMENT_TRANSITIONS.get(payment.status, set()):
                raise ValueError(f"To'lovni '{payment.status}' holatidan PAID ga o'tkazib bo'lmaydi.")
            await self._activate_paid_payment(payment, datetime.now(timezone.utc))
            await self.db.commit()
            return {"status": "activated", "payment_id": str(payment.id)}

        await self.db.commit()
        return {"status": "ignored", "event_type": ver.event_type}

    # -----------------------------------------------------------------------
    # Subscription Management, Cancellation, Expiration, Refunds
    # -----------------------------------------------------------------------

    async def get_my_subscription(self, user: User) -> Optional[SubscriptionResponse]:
        sub = await self.entitlements.get_latest_subscription(user.id)
        if not sub:
            return None
        plan = (
            await self.db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id))
        ).scalar_one()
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

    async def cancel_subscription(self, user: User, immediate: bool = False) -> Subscription:
        sub = await self.entitlements.get_latest_subscription(user.id)
        if not sub:
            raise ValueError("Faol obuna topilmadi.")
        if sub.status not in (SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value):
            raise ValueError(f"Obunani '{sub.status}' holatida bekor qilib bo'lmaydi.")

        now = datetime.now(timezone.utc)
        sub.cancelled_at = now
        if immediate:
            sub.status = SubscriptionStatus.CANCELLED.value
            sub.cancel_at_period_end = False
            await self.entitlements.sync_entitlements_for_subscription(
                user_id=user.id, plan=None, status=SubscriptionStatus.CANCELLED.value, expires_at=now
            )
        else:
            sub.cancel_at_period_end = True

        await self.db.commit()
        await self.db.refresh(sub)
        return sub

    async def request_refund(
        self,
        payment_id: uuid.UUID,
        reason: str,
        admin_user: User,
        amount: Optional[Decimal] = None,
        idempotency_key: Optional[str] = None,
    ) -> Refund:
        if idempotency_key:
            existing_idem = (
                await self.db.execute(select(Refund).where(Refund.idempotency_key == idempotency_key))
            ).scalar_one_or_none()
            if existing_idem:
                return existing_idem

        payment = (
            await self.db.execute(select(Payment).where(Payment.id == payment_id).with_for_update())
        ).scalar_one_or_none()
        if not payment:
            raise ValueError("To'lov topilmadi.")
        if payment.status != PaymentStatus.PAID.value:
            raise ValueError("Faqat to'langan (PAID) to'lovlar uchun refund so'raladi.")

        refund_amount = amount if amount is not None else payment.amount
        if refund_amount <= Decimal("0.00"):
            raise ValueError("Qaytariladigan summa 0 dan katta bo'lishi kerak.")

        sum_res = await self.db.execute(
            select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
                Refund.payment_id == payment.id,
                Refund.status.in_([RefundStatus.PENDING.value, RefundStatus.SUCCEEDED.value]),
            )
        )
        already_refunded = Decimal(str(sum_res.scalar() or "0.00"))
        if already_refunded + refund_amount > payment.amount:
            raise ValueError(
                f"Qaytarish summasi asl to'lovdan oshib ketdi (qolgan limit: {payment.amount - already_refunded} {payment.currency})."
            )

        provider = get_payment_provider(payment.provider)
        prov_ref = await provider.request_refund(
            provider_transaction_id=payment.provider_transaction_id or str(payment.id),
            amount=refund_amount,
            reason=reason,
        )

        # Never mark unconfirmed internal refund as provider-succeeded
        ref_status = (
            RefundStatus.SUCCEEDED.value
            if prov_ref.success and prov_ref.status == RefundStatus.SUCCEEDED.value
            else RefundStatus.PENDING.value
        )
        now = datetime.now(timezone.utc)
        refund = Refund(
            payment_id=payment.id,
            user_id=payment.user_id,
            idempotency_key=idempotency_key,
            amount=refund_amount,
            currency=payment.currency,
            reason=reason,
            status=ref_status,
            provider_refund_id=prov_ref.provider_refund_id,
            is_provider_confirmed=bool(prov_ref.success and ref_status == RefundStatus.SUCCEEDED.value),
            processed_by=admin_user.id,
            processed_at=now if ref_status == RefundStatus.SUCCEEDED.value else None,
        )
        self.db.add(refund)
        await self.db.flush()

        await self.record_audit_log(
            admin_id=admin_user.id,
            action="refund.request",
            target_type="refund",
            target_id=refund.id,
            target_user_id=payment.user_id,
            before_state={"payment_status": payment.status, "already_refunded": str(already_refunded)},
            after_state={"refund_status": refund.status, "refund_amount": str(refund_amount)},
            reason=reason,
        )
        await self.db.commit()
        await self.db.refresh(refund)
        return refund

    async def confirm_refund(
        self, refund_id: uuid.UUID, admin_user: User, provider_refund_id: Optional[str] = None, reason: str = "Provider refund confirmed"
    ) -> Refund:
        refund = (
            await self.db.execute(select(Refund).where(Refund.id == refund_id).with_for_update())
        ).scalar_one_or_none()
        if not refund:
            raise ValueError("Refund yozuvi topilmadi.")
        if refund.status != RefundStatus.PENDING.value:
            raise ValueError(f"Refundni '{refund.status}' holatidan tasdiqlab bo'lmaydi.")

        payment = (
            await self.db.execute(select(Payment).where(Payment.id == refund.payment_id).with_for_update())
        ).scalar_one()

        now = datetime.now(timezone.utc)
        before_status = refund.status
        refund.status = RefundStatus.SUCCEEDED.value
        refund.provider_refund_id = provider_refund_id or refund.provider_refund_id
        refund.is_provider_confirmed = True
        refund.processed_by = admin_user.id
        refund.processed_at = now
        await self.db.flush()

        # Check total succeeded refunds -> if full amount refunded, mark payment REFUNDED & revoke subscription
        tot_res = await self.db.execute(
            select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
                Refund.payment_id == payment.id,
                Refund.status == RefundStatus.SUCCEEDED.value,
            )
        )
        total_succeeded = Decimal(str(tot_res.scalar() or "0.00"))
        if total_succeeded >= payment.amount:
            payment.status = PaymentStatus.REFUNDED.value
            inv = (await self.db.execute(select(Invoice).where(Invoice.payment_id == payment.id))).scalar_one_or_none()
            if inv:
                inv.status = "refunded"
            if payment.subscription_id:
                sub = (
                    await self.db.execute(select(Subscription).where(Subscription.id == payment.subscription_id))
                ).scalar_one_or_none()
                if sub:
                    sub.status = SubscriptionStatus.REFUNDED.value
                    await self.entitlements.sync_entitlements_for_subscription(
                        user_id=payment.user_id, plan=None, status=SubscriptionStatus.REFUNDED.value, expires_at=now
                    )

        self.db.add(
            PaymentTransaction(
                payment_id=payment.id,
                event_type="refund_succeeded",
                amount=refund.amount,
                status=payment.status,
                provider_reference=refund.provider_refund_id,
                metadata_json={"refund_id": str(refund.id), "admin_id": str(admin_user.id)},
            )
        )
        await self.record_audit_log(
            admin_id=admin_user.id,
            action="refund.confirm",
            target_type="refund",
            target_id=refund.id,
            target_user_id=payment.user_id,
            before_state={"refund_status": before_status, "payment_status": PaymentStatus.PAID.value},
            after_state={"refund_status": refund.status, "payment_status": payment.status},
            reason=reason,
        )
        await self.db.commit()
        await self.db.refresh(refund)
        return refund

    async def fail_refund(self, refund_id: uuid.UUID, admin_user: User, reason: str) -> Refund:
        refund = (
            await self.db.execute(select(Refund).where(Refund.id == refund_id).with_for_update())
        ).scalar_one_or_none()
        if not refund:
            raise ValueError("Refund yozuvi topilmadi.")
        if refund.status != RefundStatus.PENDING.value:
            raise ValueError(f"Refundni '{refund.status}' holatidan FAILED ga o'tkazib bo'lmaydi.")

        before_status = refund.status
        refund.status = RefundStatus.FAILED.value
        refund.processed_by = admin_user.id
        refund.processed_at = datetime.now(timezone.utc)

        await self.record_audit_log(
            admin_id=admin_user.id,
            action="refund.fail",
            target_type="refund",
            target_id=refund.id,
            target_user_id=refund.user_id,
            before_state={"refund_status": before_status},
            after_state={"refund_status": RefundStatus.FAILED.value},
            reason=reason,
        )
        await self.db.commit()
        await self.db.refresh(refund)
        return refund

    async def process_expired_subscriptions(self, batch_size: int = 100) -> int:
        """
        Idempotent, concurrency-safe bounded-batch expiration sweep using FOR UPDATE SKIP LOCKED.
        """
        now = datetime.now(timezone.utc)
        stmt = (
            select(Subscription)
            .where(
                Subscription.status.in_([SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value]),
                Subscription.current_period_end <= now,
            )
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        subs = list((await self.db.execute(stmt)).scalars().all())
        count = 0
        for sub in subs:
            sub.status = (
                SubscriptionStatus.CANCELLED.value
                if sub.cancel_at_period_end
                else SubscriptionStatus.EXPIRED.value
            )
            await self.entitlements.sync_entitlements_for_subscription(
                user_id=sub.user_id, plan=None, status=sub.status, expires_at=now
            )
            count += 1
        await self.db.commit()
        return count

    # -----------------------------------------------------------------------
    # Referral System
    # -----------------------------------------------------------------------

    async def register_referral(self, referred_user: User, referral_code: str) -> Referral:
        code = referral_code.strip().upper()
        if not code.startswith("PCA-") or len(code) != 12:
            raise ValueError("Noto'g'ri referal kodi formati.")

        my_code = self.get_user_referral_code(referred_user.id)
        if code == my_code:
            raise ValueError("O'z referal kodingizdan foydalanish taqiqlanadi (self-referral).")

        hex_prefix = code.replace("PCA-", "").lower()
        users = list((await self.db.execute(select(User))).scalars().all())
        referrer = next((u for u in users if u.id.hex[:8].lower() == hex_prefix), None)
        if not referrer:
            raise ValueError("Referal kodi egasi topilmadi.")
        if referrer.id == referred_user.id:
            raise ValueError("O'z referal kodingizdan foydalanish taqiqlanadi.")

        existing = await self.db.execute(
            select(Referral).where(Referral.referred_user_id == referred_user.id)
        )
        if existing.scalar_one_or_none():
            raise ValueError("Siz allaqachon referal dasturida ro'yxatdan o'tgansiz.")

        ref = Referral(
            referrer_id=referrer.id,
            referred_user_id=referred_user.id,
            referral_code=code,
            status="pending",
        )
        self.db.add(ref)
        await self.db.commit()
        await self.db.refresh(ref)
        return ref

    async def _qualify_referral_on_paid_subscription(self, referred_user_id: uuid.UUID) -> None:
        """Issues referral reward ONLY when referred user completes a qualifying paid payment."""
        ref_res = await self.db.execute(
            select(Referral).where(
                Referral.referred_user_id == referred_user_id,
                Referral.status == "pending",
            ).with_for_update()
        )
        ref = ref_res.scalar_one_or_none()
        if not ref:
            return

        now = datetime.now(timezone.utc)
        ref.status = "rewarded"
        ref.qualified_at = now

        reward_days = settings.REFERRAL_REWARD_TRIAL_DAYS
        self.db.add(
            ReferralReward(
                referral_id=ref.id,
                user_id=ref.referrer_id,
                reward_type="trial_days",
                reward_value=reward_days,
                status="issued",
                expires_at=now + timedelta(days=90),
            )
        )

        referrer_sub = await self.entitlements.get_latest_subscription(ref.referrer_id)
        if referrer_sub and referrer_sub.status in (
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.TRIALING.value,
        ) and referrer_sub.current_period_end:
            referrer_sub.current_period_end = _ensure_utc(referrer_sub.current_period_end) + timedelta(
                days=reward_days
            )

    async def get_referral_dashboard(self, user: User) -> ReferralDashboardResponse:
        code = self.get_user_referral_code(user.id)
        refs = list(
            (await self.db.execute(select(Referral).where(Referral.referrer_id == user.id))).scalars().all()
        )
        rewards = list(
            (await self.db.execute(select(ReferralReward).where(ReferralReward.user_id == user.id))).scalars().all()
        )
        total_days = sum(r.reward_value for r in rewards if r.reward_type == "trial_days")
        return ReferralDashboardResponse(
            referral_code=code,
            total_referrals=len(refs),
            qualified_referrals=sum(1 for r in refs if r.status in ("qualified", "rewarded")),
            total_reward_days=total_days,
            referrals=[
                {
                    "id": str(r.id),
                    "status": r.status,
                    "created_at": r.created_at.isoformat(),
                    "qualified_at": r.qualified_at.isoformat() if r.qualified_at else None,
                }
                for r in refs
            ],
        )

    # -----------------------------------------------------------------------
    # Admin Financial Analytics
    # -----------------------------------------------------------------------

    async def get_financial_analytics(self) -> FinancialAnalyticsResponse:
        gross_res = await self.db.execute(
            select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(
                Payment.status.in_([PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value])
            )
        )
        gross = Decimal(str(gross_res.scalar() or "0.00"))

        refund_res = await self.db.execute(
            select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
                Refund.status == RefundStatus.SUCCEEDED.value
            )
        )
        refunded = Decimal(str(refund_res.scalar() or "0.00"))
        net = gross - refunded

        paid_cnt = (
            await self.db.execute(
                select(func.count(Payment.id)).where(
                    Payment.status.in_([PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value])
                )
            )
        ).scalar() or 0
        fail_cnt = (
            await self.db.execute(
                select(func.count(Payment.id)).where(Payment.status == PaymentStatus.FAILED.value)
            )
        ).scalar() or 0

        act_cnt = (
            await self.db.execute(
                select(func.count(Subscription.id)).where(Subscription.status == SubscriptionStatus.ACTIVE.value)
            )
        ).scalar() or 0
        tri_cnt = (
            await self.db.execute(
                select(func.count(Subscription.id)).where(Subscription.status == SubscriptionStatus.TRIALING.value)
            )
        ).scalar() or 0
        can_cnt = (
            await self.db.execute(
                select(func.count(Subscription.id)).where(Subscription.status == SubscriptionStatus.CANCELLED.value)
            )
        ).scalar() or 0

        rev_rows = await self.db.execute(
            select(
                SubscriptionPlan.name,
                func.coalesce(func.sum(Payment.amount), Decimal("0.00")),
            )
            .join(Payment, Payment.plan_id == SubscriptionPlan.id)
            .where(Payment.status.in_([PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value]))
            .group_by(SubscriptionPlan.name)
        )
        revenue_by_plan = [{"plan_name": r[0], "revenue": str(Decimal(str(r[1])))} for r in rev_rows.all()]

        return FinancialAnalyticsResponse(
            gross_collected_amount=gross,
            total_refunded_amount=refunded,
            net_revenue_amount=net,
            currency=settings.PAYMENT_DEFAULT_CURRENCY,
            successful_payments_count=paid_cnt,
            failed_payments_count=fail_cnt,
            active_subscriptions_count=act_cnt,
            trialing_subscriptions_count=tri_cnt,
            cancelled_subscriptions_count=can_cnt,
            revenue_by_plan=revenue_by_plan,
        )
