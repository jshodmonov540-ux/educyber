import pytest
from unittest.mock import patch

from backend.app.core.config import settings
from backend.app.vm_engine.providers.base import VMConfig, VMProviderState
from backend.app.vm_engine.providers.simulation import SimulationVMProvider
from backend.app.vm_engine.providers.proxmox import ProxmoxVMProvider
from backend.app.vm_engine.providers.factory import get_vm_provider, reset_vm_provider


@pytest.mark.asyncio
async def test_simulation_provider_lifecycle():
    """Tests the complete simulated VM lifecycle without hypervisor dependencies."""
    provider = SimulationVMProvider()
    assert provider.provider_type == "simulation"
    assert provider.is_available is True

    cfg = VMConfig(
        vm_name="test-sim-vm-01",
        cpu_cores=2,
        memory_mb=2048,
        disk_gb=20,
        ssh_user="student",
    )

    # 1. Create
    res = await provider.create_vm(cfg)
    assert res.success is True
    assert res.provider_vm_id.startswith("sim-vm-")
    assert res.is_simulated is True
    assert res.status == VMProviderState.PROVISIONING
    assert res.ip_address.startswith("10.200.0.")

    # 2. Start
    start_res = await provider.start_vm(res.provider_vm_id)
    assert start_res.status == VMProviderState.RUNNING
    assert start_res.is_ssh_ready is True

    # 3. Status inspection
    status_info = await provider.get_vm_status(res.provider_vm_id)
    assert status_info.status == VMProviderState.RUNNING
    assert status_info.is_simulated is True
    assert status_info.is_ssh_ready is True

    # 4. Metrics
    metrics = await provider.get_vm_metrics(res.provider_vm_id)
    assert metrics.is_running is True
    assert metrics.cpu_usage_percent > 0

    # 5. Stop
    stop_res = await provider.stop_vm(res.provider_vm_id)
    assert stop_res.status == VMProviderState.STOPPED
    assert stop_res.is_ssh_ready is False

    # 6. Restart
    reboot_res = await provider.restart_vm(res.provider_vm_id)
    assert reboot_res.status == VMProviderState.RUNNING

    # 7. Destroy
    destroyed = await provider.destroy_vm(res.provider_vm_id)
    assert destroyed is True

    # After destruction, status is unknown
    after_status = await provider.get_vm_status(res.provider_vm_id)
    assert after_status.status == VMProviderState.UNKNOWN


def test_proxmox_provider_unconfigured_safety():
    """Verifies that ProxmoxVMProvider fails safely without exposing secrets when unconfigured."""
    pve = ProxmoxVMProvider(host=None, user=None, token_name=None, token_value=None)
    assert pve.is_available is False
    assert pve.provider_type == "proxmox"


def test_factory_production_simulation_rejection():
    """CRITICAL SAFETY TEST: Factory must strictly reject simulation provider in production mode."""
    reset_vm_provider()
    with patch.object(settings, "APP_ENV", "production"):
        with patch.object(settings, "VM_PROVIDER_TYPE", "simulation"):
            with pytest.raises(ValueError, match="SimulationVMProvider cannot be used in production"):
                get_vm_provider(force_refresh=True)
    reset_vm_provider()
