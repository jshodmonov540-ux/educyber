from backend.app.monetization.providers.base import PaymentProvider
from backend.app.monetization.providers.payme import PaymeProvider
from backend.app.monetization.providers.click import ClickProvider


def get_payment_provider(provider_name: str) -> PaymentProvider:
    name = (provider_name or "").lower().strip()
    if name == "payme":
        return PaymeProvider()
    elif name == "click":
        return ClickProvider()
    raise ValueError(f"Qo'llab-quvvatlanmaydigan to'lov provayderi: '{provider_name}'")
