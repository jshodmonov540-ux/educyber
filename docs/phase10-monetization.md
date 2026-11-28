# Phase 10 — Monetization Architecture & Security Documentation

## 1. Overview
Phase 10 introduces a production-oriented monetization, subscription, payment, entitlement, trial, referral, and financial analytics system for **Personal Cyber Academy** (`backend/app/monetization/`), backed by PostgreSQL (`0012_monetization_models`) and integrated with existing Phase 0–9 modules.

## 2. Database Models & Migration (`0012_monetization_models`)
All monetary columns use `NUMERIC(14, 2)` and Python `Decimal` (no floating-point arithmetic):
- `subscription_plans` & `subscription_plan_features`: Configurable plans (`free`, `basic`, `pro`) with monthly/annual pricing, currency (`UZS` default), trial eligibility, lab concurrency limits, runtime limits, and VM resource profiles.
- `subscriptions`: Tracks `pending`, `trialing`, `active`, `past_due`, `cancelled`, `expired`, `suspended`, `refunded` lifecycles.
- `payments`, `payment_transactions`, `payment_webhook_events`: Tracks payment intents with `idempotency_key`, immutable transaction audit trail, and `provider_event_id` deduplication.
- `refunds` & `invoices`: Tracks admin-issued refunds (with duplicate refund prevention) and invoice records.
- `user_entitlements`: Synced entitlement records (`advanced_labs_access`, `max_active_labs`, `max_lab_runtime_minutes`, `vm_resource_profile`).
- `trial_records`: Enforces one-time trial policy per user.
- `referrals` & `referral_rewards`: Tracks referral invitations and issues reward days **only** when the referred user completes a qualifying paid payment.

## 3. Payment Provider Abstraction (`backend/app/monetization/providers/`)
- `PaymentProvider` (`base.py`): Abstract base class defining `create_payment_intent`, `verify_webhook_signature`, `parse_webhook_event`, `get_payment_status`, and `request_refund`.
- `PaymeProvider` (`payme.py`) & `ClickProvider` (`click.py`):
  - Server-side price calculation from database plan records (client-supplied prices are ignored).
  - HMAC-SHA256 webhook signature verification (`hmac.compare_digest`) + timestamp replay window validation (`<= 300s`).
  - When `PAYME_SECRET_KEY` / `CLICK_SECRET_KEY` are unconfigured, providers explicitly report `is_configured=False` and `is_sandbox=True`. Live merchant transactions are **NOT VERIFIED** in this environment.

## 4. Security Controls
- **No Card Data Stored**: No PAN, CVV, or raw card credentials are stored anywhere.
- **Idempotency & Concurrency**: Checkout uses `idempotency_key`; webhooks lock the `Payment` row (`SELECT ... FOR UPDATE`) and deduplicate `PaymentWebhookEvent.provider_event_id` to prevent double activation or race conditions.
- **Entitlement Enforcement**: `EntitlementService` enforces subscription boundaries in `backend/app/advanced_labs/service.py`, preserving Admin/Instructor access and backward compatibility (`REQUIRE_SUBSCRIPTION_FOR_ADVANCED_LABS = False` by default) while strictly blocking explicit `free`, `expired`, `cancelled`, or `refunded` accounts.

## 5. Frontend Pages & Localization
- `/pricing` (`frontend/app/pricing/page.tsx`): Public/student plan comparison, monthly/annual toggle, Payme/Click checkout initiation, and trial start, localized in `uz`, `ru`, `en` (`frontend/lib/monetization-i18n.ts`).
- `/student/subscription` (`frontend/app/student/subscription/page.tsx`): Active subscription status, immediate/period-end cancellation, payment history, and referral dashboard.
- `/admin/monetization` (`frontend/app/admin/monetization/page.tsx`): Financial analytics (Gross, Refunded, Net Revenue), plan overview, payment refund controls, subscription list, and expiration sweep trigger.


## 6. Remediation Updates (Official Protocols, Concurrency, Scheduler & Audit)
- **Payme Merchant API (`backend/app/monetization/providers/payme.py`)**: Implements JSON-RPC 2.0 (`CheckPerformTransaction`, `CreateTransaction`, `PerformTransaction`, `CancelTransaction`, `CheckTransaction`) with HTTP Basic Auth (`Paycom:<PAYME_SECRET_KEY>`) and integer tiyin (`1 UZS = 100 tiyin`).
- **Click Shop API (`backend/app/monetization/providers/click.py`)**: Implements `action=0` (Prepare) and `action=1` (Complete) with official MD5 `sign_string` verification.
- **Immutable `PAID` State**: `VALID_PAYMENT_TRANSITIONS` prevents `PAID` or `REFUNDED` payments from being downgraded by delayed or contradictory `payment.failed` / `payment.pending` callbacks.
- **Entitlements & Running Labs Policy**: `EntitlementService` is enforced across Courses (`enroll_course`), Docker Lab Engine (`start_session`), VM Lab Engine (`provision_vm`), and Advanced Labs (`start_or_resume_lab`), with `REQUIRE_SUBSCRIPTION_FOR_ADVANCED_LABS=True`. Already-running Docker/VM sessions are **not** terminated mid-session when a subscription expires; they run until their `expires_at` timeout, while new session launches are blocked.
- **Automatic Expiration Scheduler**: `monetization.expire_subscriptions` (`backend/app/tasks/monetization_tasks.py`) is scheduled every 5 minutes via `celery_app.conf.beat_schedule` using `FOR UPDATE SKIP LOCKED` in bounded batches (`batch_size=100`).
- **Immutable Financial Audit Log**: `financial_audit_logs` (`0013_monetization_audit`) records admin plan, subscription, and refund actions without any update/delete endpoints.
