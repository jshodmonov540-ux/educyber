import uuid
from typing import Optional, Dict, Any
from datetime import datetime, timezone

from backend.app.vm_engine.providers.base import (
    VMProvider,
    VMConfig,
    VMResult,
    VMMetrics,
    VMStatusInfo,
    VMProviderState,
)


class SimulationVMProvider(VMProvider):
    """
    Dedicated development and test simulation provider.
    Maintains an in-memory registry of simulated VMs.
    Guarantees:
    - Never masquerades as a REAL_VM.
    - Explicitly marks all identifiers with 'sim-vm-'.
    - Explicitly sets is_simulated=True on all results.
    - Provides realistic lifecycle transitions for automated integration and UI tests.
    """

    def __init__(self):
        # In-memory dictionary: provider_vm_id -> dict state
        self._vms: Dict[str, Dict[str, Any]] = {}
        self._ip_counter = 10

    @property
    def provider_type(self) -> str:
        return "simulation"

    @property
    def is_available(self) -> bool:
        return True

    async def create_vm(self, config: VMConfig) -> VMResult:
        sim_id = f"sim-vm-{uuid.uuid4().hex[:12]}"
        self._ip_counter += 1
        sim_ip = f"10.200.0.{self._ip_counter}"

        self._vms[sim_id] = {
            "id": sim_id,
            "name": config.vm_name,
            "status": VMProviderState.PROVISIONING,
            "ip_address": sim_ip,
            "ssh_port": 22,
            "ssh_user": config.ssh_user,
            "cpu_cores": config.cpu_cores,
            "memory_mb": config.memory_mb,
            "disk_gb": config.disk_gb,
            "created_at": datetime.now(timezone.utc),
            "started_at": None,
            "cpu_usage": 0.0,
            "memory_usage": 0.0,
        }

        return VMResult(
            success=True,
            provider_vm_id=sim_id,
            provider_type=self.provider_type,
            status=VMProviderState.PROVISIONING,
            ip_address=sim_ip,
            ssh_port=22,
            ssh_user=config.ssh_user,
            is_ssh_ready=False,
            message=f"[SIMULATION] Provisioned virtual environment {sim_id}",
            is_simulated=True,
        )

    async def start_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        vm = self._vms.get(provider_vm_id)
        if not vm:
            raise RuntimeError(f"Simulated VM {provider_vm_id} not found.")

        vm["status"] = VMProviderState.RUNNING
        vm["started_at"] = datetime.now(timezone.utc)
        vm["cpu_usage"] = 2.5
        vm["memory_usage"] = 256.0

        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.RUNNING,
            ip_address=vm["ip_address"],
            ssh_port=vm["ssh_port"],
            ssh_user=vm["ssh_user"],
            is_ssh_ready=True,
            message=f"[SIMULATION] VM {provider_vm_id} started successfully",
            is_simulated=True,
        )

    async def stop_vm(self, provider_vm_id: str, node: Optional[str] = None, force: bool = False) -> VMResult:
        vm = self._vms.get(provider_vm_id)
        if not vm:
            raise RuntimeError(f"Simulated VM {provider_vm_id} not found.")

        vm["status"] = VMProviderState.STOPPED
        vm["cpu_usage"] = 0.0
        vm["memory_usage"] = 0.0

        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.STOPPED,
            ip_address=vm["ip_address"],
            ssh_port=vm["ssh_port"],
            ssh_user=vm["ssh_user"],
            is_ssh_ready=False,
            message=f"[SIMULATION] VM {provider_vm_id} stopped",
            is_simulated=True,
        )

    async def restart_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        vm = self._vms.get(provider_vm_id)
        if not vm:
            raise RuntimeError(f"Simulated VM {provider_vm_id} not found.")

        vm["status"] = VMProviderState.RUNNING
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.RUNNING,
            ip_address=vm["ip_address"],
            ssh_port=vm["ssh_port"],
            ssh_user=vm["ssh_user"],
            is_ssh_ready=True,
            message=f"[SIMULATION] VM {provider_vm_id} restarted",
            is_simulated=True,
        )

    async def get_vm_status(self, provider_vm_id: str, node: Optional[str] = None) -> VMStatusInfo:
        vm = self._vms.get(provider_vm_id)
        if not vm:
            return VMStatusInfo(
                provider_vm_id=provider_vm_id,
                status=VMProviderState.UNKNOWN,
                is_simulated=True,
                message="Simulated VM not found in active registry",
            )

        status = vm["status"]
        return VMStatusInfo(
            provider_vm_id=provider_vm_id,
            status=status,
            ip_address=vm.get("ip_address"),
            is_ssh_ready=(status == VMProviderState.RUNNING),
            is_simulated=True,
            message=f"[SIMULATION] Current status: {status.value}",
        )

    async def get_vm_ip(self, provider_vm_id: str, node: Optional[str] = None) -> Optional[str]:
        vm = self._vms.get(provider_vm_id)
        if not vm:
            return None
        return vm.get("ip_address")

    async def destroy_vm(self, provider_vm_id: str, node: Optional[str] = None) -> bool:
        if provider_vm_id in self._vms:
            del self._vms[provider_vm_id]
        return True

    async def get_vm_metrics(self, provider_vm_id: str, node: Optional[str] = None) -> VMMetrics:
        vm = self._vms.get(provider_vm_id)
        if not vm:
            return VMMetrics(provider_vm_id=provider_vm_id, is_running=False)

        is_running = (vm.get("status") == VMProviderState.RUNNING)
        return VMMetrics(
            provider_vm_id=provider_vm_id,
            cpu_usage_percent=vm.get("cpu_usage", 0.0) if is_running else 0.0,
            memory_usage_mb=vm.get("memory_usage", 0.0) if is_running else 0.0,
            storage_usage_mb=float(vm.get("disk_gb", 10) * 1024 * 0.15),
            uptime_seconds=60 if is_running else 0,
            is_running=is_running,
        )
