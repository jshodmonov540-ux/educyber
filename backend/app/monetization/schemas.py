from datetime import datetime
from decimal import Decimal
from typing import Optional, List, Dict, Any
import uuid
from pydantic import BaseModel, Field, ConfigDict


class PlanFeatureItem(BaseModel):
    feature_key: str
    feature_value: str


class SubscriptionPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str
    price_monthly: Decimal
    price_annual: Decimal
    currency: str
    trial_days: int
    is_trial_eligible: bool
    max_active_labs: int
    max_lab_runtime_minutes: int
    vm_resource_profile: str
    is_active: bool
    display_order: int
    features: List[PlanFeatureItem] = Field(default_factory=list)


class PlanCreateRequest(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=5)
    price_monthly: Decimal = Field(Decimal("0.00"), ge=Decimal("0"))
    price_annual: Decimal = Field(Decimal("0.00"), ge=Decimal("0"))
    currency: str = Field("UZS", min_length=3, max_length=10)
    trial_days: int = Field(0, ge=0, le=90)
    is_trial_eligible: bool = False
    max_active_labs: int = Field(1, ge=1, le=20)
    max_lab_runtime_minutes: int = Field(45, ge=10, le=480)
    vm_resource_profile: str = "small"
    is_active: bool = True
    display_order: int = 0
    features: List[PlanFeatureItem] = Field(default_factory=list)


class PlanUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    description: Optional[str] = Field(None, min_length=5)
    price_monthly: Optional[Decimal] = Field(None, ge=Decimal("0"))
    price_annual: Optional[Decimal] = Field(None, ge=Decimal("0"))
    currency: Optional[str] = Field(None, min_length=3, max_length=10)
    trial_days: Optional[int] = Field(None, ge=0, le=90)
    is_trial_eligible: Optional[bool] = None
    max_active_labs: Optional[int] = Field(None, ge=1, le=20)
    max_lab_runtime_minutes: Optional[int] = Field(None, ge=10, le=480)
    vm_resource_profile: Optional[str] = None
    is_active: Optional[bool] = None
    display_order: Optional[int] = None
    features: Optional[List[PlanFeatureItem]] = None


class CheckoutRequest(BaseModel):
    plan_slug: str
    billing_interval: str = Field("monthly", pattern="^(monthly|annual)$")
    provider: str = Field("payme", pattern="^(payme|click)$")
    idempotency_key: str = Field(..., min_length=8, max_length=128)
    return_url: Optional[str] = None


class CheckoutResponse(BaseModel):
    payment_id: uuid.UUID
    provider: str
    provider_transaction_id: Optional[str] = None
    amount: Decimal
    currency: str
    status: str
    checkout_url: Optional[str] = None
    is_sandbox: bool = True
    is_configured: bool = False
    message: str


class TrialStartRequest(BaseModel):
    plan_slug: str = "pro"


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    plan_id: uuid.UUID
    plan_slug: str = ""
    plan_name: str = ""
    status: str
    billing_interval: str
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    trial_start: Optional[datetime] = None
    trial_end: Optional[datetime] = None
    cancel_at_period_end: bool
    cancelled_at: Optional[datetime] = None
    created_at: datetime


class CancelSubscriptionRequest(BaseModel):
    immediate: bool = False


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    subscription_id: Optional[uuid.UUID] = None
    plan_id: uuid.UUID
    provider: str
    provider_transaction_id: Optional[str] = None
    amount: Decimal
    currency: str
    billing_interval: str
    status: str
    paid_at: Optional[datetime] = None
    created_at: datetime


class RefundRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)
    amount: Optional[Decimal] = Field(None, gt=Decimal("0"))
    idempotency_key: Optional[str] = Field(None, min_length=4, max_length=128)


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    user_id: uuid.UUID
    idempotency_key: Optional[str] = None
    amount: Decimal
    currency: str
    reason: str
    status: str
    provider_refund_id: Optional[str] = None
    is_provider_confirmed: bool = False
    processed_at: Optional[datetime] = None


class FinancialAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    admin_id: Optional[uuid.UUID] = None
    action: str
    target_type: str
    target_id: uuid.UUID
    target_user_id: Optional[uuid.UUID] = None
    before_state: Dict[str, Any]
    after_state: Dict[str, Any]
    reason: str
    correlation_id: str
    created_at: datetime


class AdminSubscriptionAdjustRequest(BaseModel):
    status: Optional[str] = None
    extend_days: int = Field(0, ge=-365, le=365)
    admin_notes: str = Field(..., min_length=3, max_length=500)


class ReferralApplyRequest(BaseModel):
    referral_code: str = Field(..., min_length=4, max_length=32)


class ReferralDashboardResponse(BaseModel):
    referral_code: str
    total_referrals: int
    qualified_referrals: int
    total_reward_days: int
    referrals: List[Dict[str, Any]] = Field(default_factory=list)


class FinancialAnalyticsResponse(BaseModel):
    gross_collected_amount: Decimal
    total_refunded_amount: Decimal
    net_revenue_amount: Decimal
    currency: str
    successful_payments_count: int
    failed_payments_count: int
    active_subscriptions_count: int
    trialing_subscriptions_count: int
    cancelled_subscriptions_count: int
    revenue_by_plan: List[Dict[str, Any]] = Field(default_factory=list)
