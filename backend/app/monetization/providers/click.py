"""
Official Click Shop API (Prepare & Complete v2) Adapter.
Specification reference: Click Merchant API (https://docs.click.uz/en/click-api-request/).
- Callbacks: action=0 (Prepare), action=1 (Complete)
- Signature verification (`sign_string` MD5):
  * Prepare (action=0): md5(click_trans_id + service_id + secret_key + merchant_trans_id + amount + action + sign_time)
  * Complete (action=1): md5(click_trans_id + service_id + secret_key + merchant_trans_id + merchant_prepare_id + amount + action + sign_time)
"""
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
from typing import Optional, Dict, Any
import uuid

from backend.app.core.config import settings
from backend.app.monetization.providers.base import (
    PaymentProvider,
    ProviderPaymentResult,
    WebhookVerificationResult,
    ProviderRefundResult,
)


class ClickProvider(PaymentProvider):
    """Official Click Shop API Prepare/Complete Adapter."""

    # Official Click error codes
    ERR_SUCCESS = 0
    ERR_SIGN_CHECK_FAILED = -1
    ERR_INCORRECT_AMOUNT = -2
    ERR_ACTION_NOT_FOUND = -3
    ERR_ALREADY_PAID = -4
    ERR_USER_OR_ORDER_NOT_FOUND = -5
    ERR_TRANSACTION_NOT_FOUND = -6
    ERR_FAILED_TO_UPDATE = -7
    ERR_ERROR_IN_REQUEST = -8
    ERR_TRANSACTION_CANCELLED = -9

    def __init__(
        self,
        service_id: Optional[str] = None,
        merchant_id: Optional[str] = None,
        secret_key: Optional[str] = None,
        sandbox: Optional[bool] = None,
    ):
        self.service_id = service_id if service_id is not None else settings.CLICK_SERVICE_ID
        self.merchant_id = merchant_id if merchant_id is not None else settings.CLICK_MERCHANT_ID
        self.secret_key = secret_key if secret_key is not None else settings.CLICK_SECRET_KEY
        self.sandbox = sandbox if sandbox is not None else settings.CLICK_SANDBOX

    @property
    def provider_name(self) -> str:
        return "click"

    @property
    def is_configured(self) -> bool:
        return bool(self.service_id and self.merchant_id and self.secret_key)

    def compute_sign_string(self, payload: Dict[str, Any]) -> Optional[str]:
        """Computes official Click MD5 sign_string for action=0 (Prepare) or action=1 (Complete)."""
        if not self.secret_key:
            return None
        click_trans_id = str(payload.get("click_trans_id", ""))
        service_id = str(payload.get("service_id", ""))
        merchant_trans_id = str(payload.get("merchant_trans_id", ""))
        amount = str(payload.get("amount", ""))
        action = str(payload.get("action", ""))
        sign_time = str(payload.get("sign_time", ""))

        if action == "0":
            raw = f"{click_trans_id}{service_id}{self.secret_key}{merchant_trans_id}{amount}{action}{sign_time}"
        elif action == "1":
            merchant_prepare_id = str(payload.get("merchant_prepare_id", ""))
            raw = f"{click_trans_id}{service_id}{self.secret_key}{merchant_trans_id}{merchant_prepare_id}{amount}{action}{sign_time}"
        else:
            return None

        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def verify_click_signature(self, payload: Dict[str, Any]) -> bool:
        """Verifies Click service_id and MD5 sign_string."""
        if not self.secret_key or not self.service_id:
            return False
        if str(payload.get("service_id", "")) != str(self.service_id):
            return False
        provided = str(payload.get("sign_string") or "").strip().lower()
        expected = self.compute_sign_string(payload)
        if not provided or not expected:
            return False
        return hmac.compare_digest(expected.lower(), provided)

    async def create_payment(
        self,
        payment_id: uuid.UUID,
        amount: Decimal,
        currency: str,
        description: str,
        return_url: Optional[str] = None,
    ) -> ProviderPaymentResult:
        tx_id = f"click_{payment_id.hex[:16]}"
        if not self.is_configured:
            return ProviderPaymentResult(
                success=True,
                provider=self.provider_name,
                provider_transaction_id=tx_id,
                checkout_url=None,
                is_sandbox=True,
                is_configured=False,
                message="Click merchant credentials unconfigured; checkout initialized in PENDING state.",
            )

        checkout_url = (
            f"https://my.click.uz/services/pay?service_id={self.service_id}"
            f"&merchant_id={self.merchant_id}&amount={amount}&transaction_param={payment_id}"
        )
        if return_url:
            checkout_url += f"&return_url={return_url}"

        return ProviderPaymentResult(
            success=True,
            provider=self.provider_name,
            provider_transaction_id=tx_id,
            checkout_url=checkout_url,
            is_sandbox=self.sandbox,
            is_configured=True,
            message="Click checkout URL generated.",
        )

    async def verify_payment(self, provider_transaction_id: str) -> Dict[str, Any]:
        if not self.is_configured:
            return {"status": "unconfigured", "verified": False}
        return {"status": "pending", "verified": False, "provider_transaction_id": provider_transaction_id}

    async def process_webhook(
        self,
        payload: Dict[str, Any],
        signature: Optional[str],
        raw_body: Optional[bytes] = None,
    ) -> WebhookVerificationResult:
        sig_ok = self.verify_click_signature(payload)
        click_trans_id = str(payload.get("click_trans_id") or "")
        action = str(payload.get("action") if payload.get("action") is not None else "")
        event_id = f"click_{click_trans_id}_act_{action}" if click_trans_id else ""

        merchant_trans_id = payload.get("merchant_trans_id")
        parsed_payment_id = None
        if merchant_trans_id:
            try:
                parsed_payment_id = uuid.UUID(str(merchant_trans_id))
            except ValueError:
                parsed_payment_id = None

        amount_dec = None
        if payload.get("amount") is not None:
            try:
                amount_dec = Decimal(str(payload["amount"])).quantize(Decimal("0.01"))
            except (InvalidOperation, ValueError):
                amount_dec = None

        raw_cur = payload.get("currency")
        currency = "UZS" if raw_cur is None else str(raw_cur).upper().strip()

        error_code = 0
        try:
            error_code = int(payload.get("error", 0))
        except (TypeError, ValueError):
            error_code = -8

        if action == "0":
            event_type = "payment.prepare"
        elif action == "1":
            event_type = "payment.failed" if error_code < 0 else "payment.paid"
        else:
            event_type = "payment.unknown"

        return WebhookVerificationResult(
            signature_valid=sig_ok,
            provider=self.provider_name,
            provider_event_id=event_id,
            event_type=event_type,
            payment_id=parsed_payment_id,
            provider_transaction_id=click_trans_id or None,
            amount=amount_dec,
            currency=currency,
            message="Valid Click sign_string" if sig_ok else "SIGN CHECK FAILED!",
        )

    async def request_refund(
        self,
        provider_transaction_id: str,
        amount: Decimal,
        reason: str,
    ) -> ProviderRefundResult:
        # Click Shop API reversal requires authenticated merchant API call;
        # never mark an unconfirmed local refund as provider-succeeded.
        return ProviderRefundResult(
            success=False,
            provider_refund_id=None,
            status="pending",
            message="Click provider refund confirmation pending (merchant API confirmation required).",
        )

    async def get_transaction_status(self, provider_transaction_id: str) -> str:
        return "pending"
