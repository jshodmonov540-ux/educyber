from datetime import datetime, timezone
from typing import Dict, Any, Optional
import uuid
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.models.user import User, UserRole
from backend.app.models.monetization import (
    Subscription,
    SubscriptionPlan,
    SubscriptionPlanFeature,
    UserEntitlement,
    SubscriptionStatus,
)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


DEFAULT_PLAN_FEATURES = {
    "free": {
        "course_access": "free",
        "advanced_labs_access": "false",
        "premium_learning_analytics": "false",
        "downloadable_resources": "false",
        "priority_support": "false",
    },
    "basic": {
        "course_access": "basic",
        "advanced_labs_access": "false",
        "premium_learning_analytics": "true",
        "downloadable_resources": "true",
        "priority_support": "false",
    },
    "pro": {
        "course_access": "full",
        "advanced_labs_access": "true",
        "premium_learning_analytics": "true",
        "downloadable_resources": "true",
        "priority_support": "true",
    },
}


class EntitlementService:
    """
    Centralized Backend Entitlement & Feature-Based Access Control Service.
    Never relies on frontend visibility; enforces access server-side across
    Courses, Lab Engine, VM Engine, and Advanced Labs.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_latest_subscription(self, user_id: uuid.UUID) -> Optional[Subscription]:
        stmt = (
            select(Subscription)
            .where(Subscription.user_id == user_id)
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def sync_entitlements_for_subscription(
        self,
        user_id: uuid.UUID,
        plan: Optional[SubscriptionPlan],
        status: str,
        expires_at: Optional[datetime],
    ) -> None:
        """Synchronizes UserEntitlement rows whenever subscription state changes."""
        await self.db.execute(
            delete(UserEntitlement).where(
                UserEntitlement.user_id == user_id,
                UserEntitlement.source.in_(["subscription", "trial"]),
            )
        )

        active_states = {SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value}
        if not plan or status not in active_states:
            await self.db.flush()
            return

        # Load configured plan features or fall back to defaults for slug
        f_res = await self.db.execute(
            select(SubscriptionPlanFeature).where(SubscriptionPlanFeature.plan_id == plan.id)
        )
        db_features = {f.feature_key: f.feature_value for f in f_res.scalars().all()}
        merged = {**DEFAULT_PLAN_FEATURES.get(plan.slug, DEFAULT_PLAN_FEATURES["free"]), **db_features}
        merged["max_active_labs"] = str(plan.max_active_labs)
        merged["max_lab_runtime_minutes"] = str(plan.max_lab_runtime_minutes)
        merged["vm_resource_profile"] = plan.vm_resource_profile

        source = "trial" if status == SubscriptionStatus.TRIALING.value else "subscription"
        for k, v in merged.items():
            self.db.add(
                UserEntitlement(
                    user_id=user_id,
                    feature_key=k,
                    feature_value=v,
                    source=source,
                    expires_at=expires_at,
                )
            )
        await self.db.flush()

    async def get_user_entitlements(self, user: User) -> Dict[str, Any]:
        """Returns effective entitlements for a user."""
        if user.role in (UserRole.ADMIN, UserRole.INSTRUCTOR):
            return {
                "plan_slug": "staff",
                "subscription_status": "active",
                "course_access": "full",
                "advanced_labs_access": True,
                "max_active_labs": 10,
                "max_lab_runtime_minutes": 240,
                "vm_resource_profile": "large",
                "premium_learning_analytics": True,
                "downloadable_resources": True,
                "priority_support": True,
            }

        sub = await self.get_latest_subscription(user.id)
        now = datetime.now(timezone.utc)

        if sub:
            exp = _ensure_utc(sub.trial_end if sub.status == SubscriptionStatus.TRIALING.value else sub.current_period_end)
            is_valid = sub.status in (SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value) and (
                exp is None or exp > now
            )
            if is_valid:
                plan_res = await self.db.execute(
                    select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id)
                )
                plan = plan_res.scalar_one_or_none()
                if plan:
                    ent_res = await self.db.execute(
                        select(UserEntitlement).where(UserEntitlement.user_id == user.id)
                    )
                    ent_map = {e.feature_key: e.feature_value for e in ent_res.scalars().all()}
                    defaults = DEFAULT_PLAN_FEATURES.get(plan.slug, DEFAULT_PLAN_FEATURES["free"])
                    return {
                        "plan_slug": plan.slug,
                        "subscription_status": sub.status,
                        "course_access": ent_map.get("course_access", defaults["course_access"]),
                        "advanced_labs_access": ent_map.get("advanced_labs_access", defaults["advanced_labs_access"]) == "true",
                        "max_active_labs": int(ent_map.get("max_active_labs", plan.max_active_labs)),
                        "max_lab_runtime_minutes": int(ent_map.get("max_lab_runtime_minutes", plan.max_lab_runtime_minutes)),
                        "vm_resource_profile": ent_map.get("vm_resource_profile", plan.vm_resource_profile),
                        "premium_learning_analytics": ent_map.get("premium_learning_analytics", defaults["premium_learning_analytics"]) == "true",
                        "downloadable_resources": ent_map.get("downloadable_resources", defaults["downloadable_resources"]) == "true",
                        "priority_support": ent_map.get("priority_support", defaults["priority_support"]) == "true",
                    }

            return {
                "plan_slug": "free",
                "subscription_status": sub.status,
                "course_access": "free",
                "advanced_labs_access": False,
                "max_active_labs": 1,
                "max_lab_runtime_minutes": 45,
                "vm_resource_profile": "small",
                "premium_learning_analytics": False,
                "downloadable_resources": False,
                "priority_support": False,
            }

        # No subscription record yet -> default Free tier limits
        return {
            "plan_slug": "free",
            "subscription_status": "none",
            "course_access": "free",
            "advanced_labs_access": False,
            "max_active_labs": 1,
            "max_lab_runtime_minutes": 45,
            "vm_resource_profile": "small",
            "premium_learning_analytics": False,
            "downloadable_resources": False,
            "priority_support": False,
        }

    async def check_course_access(self, user: User, access_type: str) -> None:
        if user.role in (UserRole.ADMIN, UserRole.INSTRUCTOR):
            return
        if access_type == "free":
            return
        ent = await self.get_user_entitlements(user)
        ca = ent["course_access"]
        if access_type in ("paid", "mixed") and ca in ("basic", "full"):
            return
        if access_type == "premium" and ca == "full":
            return
        raise PermissionError(
            "Ushbu kursga kirish uchun faol Basic yoki Pro obunasi talab qilinadi."
        )

    async def check_advanced_labs_access(self, user: User) -> None:
        if user.role in (UserRole.ADMIN, UserRole.INSTRUCTOR):
            return
        sub = await self.get_latest_subscription(user.id)
        if sub is None and not settings.REQUIRE_SUBSCRIPTION_FOR_ADVANCED_LABS:
            return
        ent = await self.get_user_entitlements(user)
        if not ent["advanced_labs_access"]:
            raise PermissionError(
                "Kengaytirilgan laboratoriyalar (Advanced Labs) faqat faol Pro yoki Trial obunasi bilan ochiladi."
            )

    async def check_lab_launch_quota(self, user: User, current_active_labs: int) -> None:
        if user.role in (UserRole.ADMIN, UserRole.INSTRUCTOR):
            return
        ent = await self.get_user_entitlements(user)
        if current_active_labs >= ent["max_active_labs"]:
            raise PermissionError(
                f"Sizning tarifingiz bo'yicha bir vaqtdagi faol laboratoriyalar limiti ({ent['max_active_labs']}) to'lgan (allaqachon faol sessiya mavjud)."
            )
