"""
Official Payme Merchant API (Subscribe / Merchant JSON-RPC 2.0) Adapter.
Specification reference: Payme Business Merchant API v2 (JSON-RPC 2.0 over HTTPS with HTTP Basic Auth).
- Authentication: HTTP Basic Auth `Paycom:<secret_key>`
- Amounts: Integer tiyin (1 UZS = 100 tiyin)
- Methods: CheckPerformTransaction, CreateTransaction, PerformTransaction, CancelTransaction, CheckTransaction
"""
import base64
from decimal import Decimal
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


class PaymeProvider(PaymentProvider):
    """Official Payme Merchant JSON-RPC 2.0 Adapter."""

    # Official Payme JSON-RPC error codes
    ERR_INTERNAL = -32400
    ERR_INVALID_JSON = -32700
    ERR_METHOD_NOT_FOUND = -32601
    ERR_UNAUTHORIZED = -32504
    ERR_INVALID_AMOUNT = -31001
    ERR_ORDER_NOT_FOUND = -31050
    ERR_CANNOT_PERFORM = -31008
    ERR_TRANSACTION_NOT_FOUND = -31003
    ERR_CANNOT_CANCEL = -31007

    # Payme transaction states
    STATE_CREATED = 1
    STATE_COMPLETED = 2
    STATE_CANCELLED_BEFORE_COMPLETE = -1
    STATE_CANCELLED_AFTER_COMPLETE = -2

    # 12 hours in milliseconds per Payme spec
    TX_TIMEOUT_MS = 43_200_000

    def __init__(
        self,
        merchant_id: Optional[str] = None,
        secret_key: Optional[str] = None,
        sandbox: Optional[bool] = None,
    ):
        self.merchant_id = merchant_id if merchant_id is not None else settings.PAYME_MERCHANT_ID
        self.secret_key = secret_key if secret_key is not None else settings.PAYME_SECRET_KEY
        self.sandbox = sandbox if sandbox is not None else settings.PAYME_SANDBOX

    @property
    def provider_name(self) -> str:
        return "payme"

    @property
    def is_configured(self) -> bool:
        return bool(self.merchant_id and self.secret_key)

    def verify_basic_auth(self, authorization_header: Optional[str]) -> bool:
        """
        Verifies Payme HTTP Basic Auth: `Basic base64("Paycom:<secret_key>")`.
        """
        if not self.secret_key or not authorization_header:
            return False
        parts = authorization_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "basic":
            return False
        try:
            decoded = base64.b64decode(parts[1].strip()).decode("utf-8")
        except Exception:
            return False
        expected = f"Paycom:{self.secret_key}"
        return hmac.compare_digest(decoded, expected)

    @staticmethod
    def to_tiyin(amount: Decimal) -> int:
        return int((amount * Decimal("100")).to_integral_value())

    @staticmethod
    def from_tiyin(amount_tiyin: int) -> Decimal:
        return (Decimal(amount_tiyin) / Decimal("100")).quantize(Decimal("0.01"))

    @staticmethod
    def jsonrpc_error(rpc_id: Any, code: int, message_uz: str, message_ru: str, message_en: str, data: Optional[str] = None) -> Dict[str, Any]:
        err: Dict[str, Any] = {
            "code": code,
            "message": {"uz": message_uz, "ru": message_ru, "en": message_en},
        }
        if data:
            err["data"] = data
        return {"jsonrpc": "2.0", "id": rpc_id, "error": err}

    @staticmethod
    def jsonrpc_result(rpc_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": rpc_id, "result": result}

    async def create_payment(
        self,
        payment_id: uuid.UUID,
        amount: Decimal,
        currency: str,
        description: str,
        return_url: Optional[str] = None,
    ) -> ProviderPaymentResult:
        tx_id = f"payme_{payment_id.hex[:16]}"
        amount_tiyin = self.to_tiyin(amount)

        if not self.is_configured:
            return ProviderPaymentResult(
                success=True,
                provider=self.provider_name,
                provider_transaction_id=tx_id,
                checkout_url=None,
                is_sandbox=True,
                is_configured=False,
                message="Payme merchant credentials unconfigured; checkout initialized in PENDING state.",
            )

        base_host = "https://test.paycom.uz" if self.sandbox else "https://checkout.paycom.uz"
        params = f"m={self.merchant_id};ac.order_id={payment_id};a={amount_tiyin}"
        if return_url:
            params += f";c={return_url}"
        encoded = base64.b64encode(params.encode("utf-8")).decode("utf-8")
        checkout_url = f"{base_host}/{encoded}"

        return ProviderPaymentResult(
            success=True,
            provider=self.provider_name,
            provider_transaction_id=tx_id,
            checkout_url=checkout_url,
            is_sandbox=self.sandbox,
            is_configured=True,
            message="Payme checkout URL generated.",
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
        """
        Parses Payme JSON-RPC 2.0 request and verifies HTTP Basic Auth (`signature` holds Authorization header).
        Full stateful handling is orchestrated by MonetizationService.process_payme_rpc().
        """
        sig_ok = self.verify_basic_auth(signature)
        method = str(payload.get("method") or "")
        params = payload.get("params") or {}
        account = params.get("account") or {}
        order_id_str = account.get("order_id")
        tx_id = params.get("id")
        rpc_id = payload.get("id")
        event_id = f"payme_rpc_{method}_{tx_id or rpc_id or uuid.uuid4().hex[:8]}"

        parsed_payment_id = None
        if order_id_str:
            try:
                parsed_payment_id = uuid.UUID(str(order_id_str))
            except ValueError:
                parsed_payment_id = None

        amount_dec = None
        if "amount" in params and params["amount"] is not None:
            try:
                amount_dec = self.from_tiyin(int(params["amount"]))
            except Exception:
                amount_dec = None

        # Payme operates exclusively in UZS (tiyin)
        raw_cur = params.get("currency")
        currency = "UZS" if raw_cur in (None, "860", 860, "UZS") else str(raw_cur)

        event_type = "payment.unknown"
        if method == "PerformTransaction":
            event_type = "payment.paid"
        elif method == "CancelTransaction":
            event_type = "payment.cancelled"
        elif method == "CreateTransaction":
            event_type = "payment.created"
        elif method == "CheckPerformTransaction":
            event_type = "payment.check"
        elif method == "CheckTransaction":
            event_type = "payment.status"

        return WebhookVerificationResult(
            signature_valid=sig_ok,
            provider=self.provider_name,
            provider_event_id=event_id,
            event_type=event_type,
            payment_id=parsed_payment_id,
            provider_transaction_id=str(tx_id) if tx_id else None,
            amount=amount_dec,
            currency=currency,
            message="Valid Payme Basic Auth" if sig_ok else "Unauthorized Payme JSON-RPC request",
        )

    async def request_refund(
        self,
        provider_transaction_id: str,
        amount: Decimal,
        reason: str,
    ) -> ProviderRefundResult:
        # Payme refunds occur via Merchant CancelTransaction or Payme Business portal;
        # no outbound HTTP refund API is invoked without live merchant confirmation.
        return ProviderRefundResult(
            success=False,
            provider_refund_id=None,
            status="pending",
            message="Payme provider refund confirmation pending (manual/CancelTransaction confirmation required).",
        )

    async def get_transaction_status(self, provider_transaction_id: str) -> str:
        return "pending"
