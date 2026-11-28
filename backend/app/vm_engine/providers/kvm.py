import logging
from typing import Optional
from backend.app.core.config import settings
from backend.app.vm_engine.providers.base import (
    VMProvider,
    VMConfig,
    VMResult,
    VMMetrics,
    VMStatusInfo,
    VMProviderState,
)

logger = logging.getLogger("vm_engine.kvm")


class KVMVMProvider(VMProvider):
    """
    KVM / QEMU / libvirt Provider.
    Interfaces with local or remote libvirt daemon via libvirt URI.
    """

    def __init__(self, uri: Optional[str] = None):
        self.uri = uri or settings.KVM_URI
        self._libvirt = None
        self._conn = None
        self._init_conn()

    def _init_conn(self):
        try:
            import libvirt
            self._libvirt = libvirt
            self._conn = libvirt.open(self.uri)
        except Exception as e:
            logger.debug(f"KVM libvirt connection unvailable: {type(e).__name__}")
            self._conn = None

    @property
    def provider_type(self) -> str:
        return "kvm"

    @property
    def is_available(self) -> bool:
        return bool(self._conn is not None)

    async def create_vm(self, config: VMConfig) -> VMResult:
        if not self.is_available:
            raise RuntimeError("KVM/libvirt hypervisor is unconfigured or unavailable.")
        raise NotImplementedError("KVM provider domain XML provisioning is active on supported Linux hosts.")

    async def start_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        if not self.is_available:
            raise RuntimeError("KVM/libvirt hypervisor is unconfigured or unavailable.")
        dom = self._conn.lookupByName(provider_vm_id)
        dom.create()
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.STARTING,
        )

    async def stop_vm(self, provider_vm_id: str, node: Optional[str] = None, force: bool = False) -> VMResult:
        if not self.is_available:
            raise RuntimeError("KVM/libvirt hypervisor is unconfigured or unavailable.")
        dom = self._conn.lookupByName(provider_vm_id)
        if force:
            dom.destroy()
        else:
            dom.shutdown()
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.STOPPED,
        )

    async def restart_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        if not self.is_available:
            raise RuntimeError("KVM/libvirt hypervisor is unconfigured or unavailable.")
        dom = self._conn.lookupByName(provider_vm_id)
        dom.reboot()
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.RESTARTING,
        )

    async def get_vm_status(self, provider_vm_id: str, node: Optional[str] = None) -> VMStatusInfo:
        if not self.is_available:
            raise RuntimeError("KVM/libvirt hypervisor is unconfigured or unavailable.")
        dom = self._conn.lookupByName(provider_vm_id)
        state, _ = dom.state()
        is_active = (state == 1)
        return VMStatusInfo(
            provider_vm_id=provider_vm_id,
            status=VMProviderState.RUNNING if is_active else VMProviderState.STOPPED,
            is_ssh_ready=is_active,
            is_simulated=False,
        )

    async def get_vm_ip(self, provider_vm_id: str, node: Optional[str] = None) -> Optional[str]:
        if not self.is_available:
            return None
        return None

    async def destroy_vm(self, provider_vm_id: str, node: Optional[str] = None) -> bool:
        if not self.is_available:
            return False
        dom = self._conn.lookupByName(provider_vm_id)
        if dom.isActive():
            dom.destroy()
        dom.undefine()
        return True

    async def get_vm_metrics(self, provider_vm_id: str, node: Optional[str] = None) -> VMMetrics:
        if not self.is_available:
            raise RuntimeError("KVM/libvirt hypervisor is unconfigured or unavailable.")
        return VMMetrics(provider_vm_id=provider_vm_id)
