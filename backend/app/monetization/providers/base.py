from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional, Dict, Any
import uuid


@dataclass
class ProviderPaymentResult:
    success: bool
    provider: str
    provider_transaction_id: str
    checkout_url: Optional[str] = None
    is_sandbox: bool = True
    is_configured: bool = False
    message: str = ""
    raw_response: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WebhookVerificationResult:
    signature_valid: bool
    provider: str
    provider_event_id: str
    event_type: str  # "payment.paid", "payment.failed", "payment.refunded"
    payment_id: Optional[uuid.UUID] = None
    provider_transaction_id: Optional[str] = None
    amount: Optional[Decimal] = None
    currency: Optional[str] = None
    message: str = ""


@dataclass
class ProviderRefundResult:
    success: bool
    provider_refund_id: Optional[str] = None
    status: str = "completed"
    message: str = ""


class PaymentProvider(ABC):
    """Abstract base class for Payment Provider Adapters (e.g. Payme, Click)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Returns True only when real merchant credentials are configured."""
        pass

    @abstractmethod
    async def create_payment(
        self,
        payment_id: uuid.UUID,
        amount: Decimal,
        currency: str,
        description: str,
        return_url: Optional[str] = None,
    ) -> ProviderPaymentResult:
        pass

    @abstractmethod
    async def verify_payment(self, provider_transaction_id: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def process_webhook(
        self,
        payload: Dict[str, Any],
        signature: Optional[str],
        raw_body: Optional[bytes] = None,
    ) -> WebhookVerificationResult:
        pass

    @abstractmethod
    async def request_refund(
        self,
        provider_transaction_id: str,
        amount: Decimal,
        reason: str,
    ) -> ProviderRefundResult:
        pass

    @abstractmethod
    async def get_transaction_status(self, provider_transaction_id: str) -> str:
        pass
