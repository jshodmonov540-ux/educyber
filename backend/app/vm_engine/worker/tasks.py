import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Any

from backend.app.core.celery_app import celery_app
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.vm import VMStatus
from backend.app.vm_engine.schemas import VMProvisionJobPayload, VMTeardownJobPayload
from backend.app.vm_engine.providers.base import VMConfig
from backend.app.vm_engine.providers.factory import get_vm_provider
from backend.app.vm_engine.repository import VMRepository
from backend.app.vm_engine.state_machine import validate_transition
from backend.app.vm_engine.cleaner import VMCleaner

logger = logging.getLogger("vm_engine.worker")


def _run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError("Closed loop")
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


@celery_app.task(
    name="vm_engine.provision_vm",
    queue="vm_labs",
    bind=True,
    max_retries=2,
    soft_time_limit=180,
)
def provision_vm_job(self, payload_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Isolated VM Worker task to provision a VM using strict Pydantic schema validation.
    No arbitrary shell commands or user-supplied hypervisor endpoints are accepted.
    """
    payload = VMProvisionJobPayload.model_validate(payload_dict)

    async def _execute():
        async with AsyncSessionLocal() as db:
            await VMRepository.acquire_vm_lock(db, payload.vm_id)
            vm = await VMRepository.get_vm_by_id(db, payload.vm_id)
            if not vm:
                return {"status": "skipped", "reason": "VM record not found"}

            # Idempotency: do not duplicate if already provisioned/running or terminated
            if vm.status in [VMStatus.RUNNING.value, VMStatus.TERMINATED.value, VMStatus.TERMINATING.value]:
                return {"status": "skipped", "reason": f"VM already in state {vm.status}"}

            provider = get_vm_provider()
            created_provider_id = None
            try:
                config = VMConfig(
                    vm_name=payload.vm_name,
                    template_id=payload.template_id,
                    node=payload.node,
                    cpu_cores=payload.cpu_cores,
                    memory_mb=payload.memory_mb,
                    disk_gb=payload.disk_gb,
                    ssh_user=payload.ssh_user,
                )
                res = await provider.create_vm(config)
                created_provider_id = res.provider_vm_id
                start_res = await provider.start_vm(res.provider_vm_id, node=payload.node)

                validate_transition(vm.status, VMStatus.RUNNING.value)
                await VMRepository.update_vm_status(
                    session=db,
                    vm_id=vm.id,
                    new_status=VMStatus.RUNNING.value,
                    provider_vm_id=res.provider_vm_id,
                    ip_address=res.ip_address,
                    is_ssh_ready=start_res.is_ssh_ready,
                    started_at=datetime.now(timezone.utc),
                )
                return {"status": "running", "vm_id": str(vm.id)}
            except Exception as e:
                if created_provider_id:
                    try:
                        await provider.destroy_vm(created_provider_id, node=payload.node)
                    except Exception:
                        pass
                await VMRepository.update_vm_status(
                    session=db,
                    vm_id=vm.id,
                    new_status=VMStatus.FAILED.value,
                    failure_reason=str(e),
                )
                raise

    return _run_async(_execute())


@celery_app.task(
    name="vm_engine.teardown_vm",
    queue="vm_labs",
    bind=True,
    max_retries=2,
    soft_time_limit=120,
)
def teardown_vm_job(self, payload_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Isolated VM Worker task to destroy a VM and release hypervisor resources."""
    payload = VMTeardownJobPayload.model_validate(payload_dict)

    async def _execute():
        async with AsyncSessionLocal() as db:
            await VMRepository.acquire_vm_lock(db, payload.vm_id)
            vm = await VMRepository.get_vm_by_id(db, payload.vm_id)
            if not vm or vm.status == VMStatus.TERMINATED.value:
                return {"status": "already_terminated"}

            validate_transition(vm.status, VMStatus.TERMINATING.value)
            await VMRepository.update_vm_status(db, vm.id, VMStatus.TERMINATING.value)

            provider = get_vm_provider()
            target_provider_id = payload.provider_vm_id or vm.provider_vm_id
            if target_provider_id:
                await provider.destroy_vm(target_provider_id, node=payload.node)

            validate_transition(VMStatus.TERMINATING.value, VMStatus.TERMINATED.value)
            await VMRepository.update_vm_status(
                session=db,
                vm_id=vm.id,
                new_status=VMStatus.TERMINATED.value,
                is_ssh_ready=False,
                terminated_at=datetime.now(timezone.utc),
            )
            return {"status": "terminated", "vm_id": str(vm.id)}

    return _run_async(_execute())


@celery_app.task(name="vm_engine.reconcile_and_sweep", queue="vm_labs")
def reconcile_and_sweep_vms_job() -> Dict[str, Any]:
    """Periodic worker task to sweep expired VMs and reconcile DB vs provider state."""
    async def _execute():
        async with AsyncSessionLocal() as db:
            sweep = await VMCleaner.sweep_expired_vms(db)
            reconcile = await VMCleaner.reconcile_vm_states(db)
            return {"sweep": sweep, "reconcile": reconcile}

    return _run_async(_execute())
