from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from enum import Enum


class VMProviderState(str, Enum):
    PENDING = "pending"
    PROVISIONING = "provisioning"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    RESTARTING = "restarting"
    FAILED = "failed"
    EXPIRED = "expired"
    TERMINATING = "terminating"
    TERMINATED = "terminated"
    UNKNOWN = "unknown"


@dataclass
class VMConfig:
    vm_name: str
    template_id: Optional[str] = None
    node: str = "pve"
    cpu_cores: int = 1
    memory_mb: int = 1024
    disk_gb: int = 10
    network_bridge: str = "vmbr1"
    vlan_id: Optional[int] = None
    ssh_user: str = "student"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VMResult:
    success: bool
    provider_vm_id: str
    provider_type: str
    status: VMProviderState
    ip_address: Optional[str] = None
    ssh_port: int = 22
    ssh_user: str = "student"
    is_ssh_ready: bool = False
    message: str = ""
    is_simulated: bool = False
    raw_response: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VMMetrics:
    provider_vm_id: str
    cpu_usage_percent: float = 0.0
    memory_usage_mb: float = 0.0
    storage_usage_mb: float = 0.0
    uptime_seconds: int = 0
    is_running: bool = False
    collected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class VMStatusInfo:
    provider_vm_id: str
    status: VMProviderState
    ip_address: Optional[str] = None
    is_ssh_ready: bool = False
    is_simulated: bool = False
    message: str = ""


class VMProvider(ABC):
    """Abstract Base Class for all Virtual Machine Providers."""

    @property
    @abstractmethod
    def provider_type(self) -> str:
        """Returns the provider identifier (e.g. 'proxmox', 'kvm', 'simulation')."""
        pass

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Returns True if the provider hypervisor connection is active and authenticated."""
        pass

    @abstractmethod
    async def create_vm(self, config: VMConfig) -> VMResult:
        """Provisions a new virtual machine."""
        pass

    @abstractmethod
    async def start_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        """Starts an existing virtual machine."""
        pass

    @abstractmethod
    async def stop_vm(self, provider_vm_id: str, node: Optional[str] = None, force: bool = False) -> VMResult:
        """Stops/shuts down a virtual machine."""
        pass

    @abstractmethod
    async def restart_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        """Reboots/resets a virtual machine."""
        pass

    @abstractmethod
    async def get_vm_status(self, provider_vm_id: str, node: Optional[str] = None) -> VMStatusInfo:
        """Returns current operational status of the VM."""
        pass

    @abstractmethod
    async def get_vm_ip(self, provider_vm_id: str, node: Optional[str] = None) -> Optional[str]:
        """Resolves the assigned IP address of the VM."""
        pass

    @abstractmethod
    async def destroy_vm(self, provider_vm_id: str, node: Optional[str] = None) -> bool:
        """Destroys and cleans up a virtual machine."""
        pass

    @abstractmethod
    async def get_vm_metrics(self, provider_vm_id: str, node: Optional[str] = None) -> VMMetrics:
        """Fetches resource utilization metrics for the VM."""
        pass
