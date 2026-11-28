import logging
from typing import Optional

from backend.app.core.config import settings
from backend.app.vm_engine.providers.base import VMProvider
from backend.app.vm_engine.providers.proxmox import ProxmoxVMProvider
from backend.app.vm_engine.providers.kvm import KVMVMProvider
from backend.app.vm_engine.providers.simulation import SimulationVMProvider

logger = logging.getLogger("vm_engine.factory")

_singleton_provider: Optional[VMProvider] = None


def get_vm_provider(force_refresh: bool = False) -> VMProvider:
    """
    Returns the configured VMProvider implementation.
    Enforces production safety rules:
    - In production ('production'), simulation mode is strictly forbidden.
    - If provider is unconfigured in production, raises RuntimeError.
    - In development/testing, falls back to SimulationVMProvider if hypervisors are offline.
    """
    global _singleton_provider
    if _singleton_provider is not None and not force_refresh:
        return _singleton_provider

    provider_type = (settings.VM_PROVIDER_TYPE or "simulation").lower()
    is_prod = (settings.APP_ENV == "production")

    if provider_type == "simulation":
        if is_prod:
            raise ValueError(
                "CRITICAL SECURITY VIOLATION: SimulationVMProvider cannot be used in production environment."
            )
        if not settings.ALLOW_VM_SIMULATION:
            raise RuntimeError("VM simulation is explicitly disabled by configuration (ALLOW_VM_SIMULATION=False).")
        logger.info("Initializing SimulationVMProvider for development/testing.")
        _singleton_provider = SimulationVMProvider()
        return _singleton_provider

    elif provider_type == "proxmox":
        pve = ProxmoxVMProvider()
        if not pve.is_available:
            if is_prod:
                raise RuntimeError("Proxmox VE is unconfigured or unavailable in production.")
            if settings.ALLOW_VM_SIMULATION:
                logger.warning("Proxmox VE is offline/unconfigured. Falling back to SimulationVMProvider for development.")
                _singleton_provider = SimulationVMProvider()
                return _singleton_provider
            raise RuntimeError("Proxmox VE is unavailable and simulation is disabled.")
        logger.info("Initializing ProxmoxVMProvider.")
        _singleton_provider = pve
        return _singleton_provider

    elif provider_type == "kvm":
        kvm = KVMVMProvider()
        if not kvm.is_available:
            if is_prod:
                raise RuntimeError("KVM/libvirt is unavailable in production.")
            if settings.ALLOW_VM_SIMULATION:
                logger.warning("KVM is offline. Falling back to SimulationVMProvider for development.")
                _singleton_provider = SimulationVMProvider()
                return _singleton_provider
            raise RuntimeError("KVM is unavailable and simulation is disabled.")
        logger.info("Initializing KVMVMProvider.")
        _singleton_provider = kvm
        return _singleton_provider

    else:
        raise ValueError(f"Unknown VM provider type: '{provider_type}'")


def reset_vm_provider():
    """Resets the singleton provider, useful for isolated unit testing."""
    global _singleton_provider
    _singleton_provider = None
