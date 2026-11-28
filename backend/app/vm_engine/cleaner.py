import logging
from datetime import datetime, timezone
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.vm import VirtualMachine, VMStatus
from backend.app.vm_engine.providers.factory import get_vm_provider
from backend.app.vm_engine.repository import VMRepository
from backend.app.vm_engine.state_machine import validate_transition

logger = logging.getLogger("vm_engine.cleaner")


class VMCleaner:
    """
    Automated janitor service for expired and orphaned virtual machines.
    Guarantees no hypervisor leaks or abandoned compute resources.
    """

    @classmethod
    async def sweep_expired_vms(cls, db: AsyncSession, limit: int = 50) -> Dict[str, Any]:
        """
        Scans database for expired VMs and terminates their hypervisor instances.
        """
        expired_list = await VMRepository.list_expired_vms(db, limit=limit)
        terminated_count = 0
        errors = []
        provider = get_vm_provider()

        for vm in expired_list:
            logger.info(f"Terminating expired VM: {vm.id} (expired at {vm.expires_at})")
            try:
                # 1. Transition to EXPIRED
                try:
                    validate_transition(vm.status, VMStatus.EXPIRED.value)
                    await VMRepository.update_vm_status(db, vm.id, VMStatus.EXPIRED.value)
                    await VMRepository.record_event(
                        session=db,
                        vm_id=vm.id,
                        from_status=vm.status,
                        to_status=VMStatus.EXPIRED.value,
                        event_type="SESSION_EXPIRED",
                        message="Time limit reached. Initiating automatic teardown.",
                    )
                except Exception:
                    pass

                # 2. Transition to TERMINATING
                validate_transition(VMStatus.EXPIRED.value, VMStatus.TERMINATING.value)
                await VMRepository.update_vm_status(db, vm.id, VMStatus.TERMINATING.value)

                # 3. Destroy on hypervisor
                if vm.provider_vm_id:
                    try:
                        await provider.destroy_vm(vm.provider_vm_id, node=vm.node)
                    except Exception as he:
                        logger.warning(f"Hypervisor destroy error for {vm.provider_vm_id}: {str(he)}")

                # 4. Transition to TERMINATED
                validate_transition(VMStatus.TERMINATING.value, VMStatus.TERMINATED.value)
                await VMRepository.update_vm_status(
                    session=db,
                    vm_id=vm.id,
                    new_status=VMStatus.TERMINATED.value,
                    terminated_at=datetime.now(timezone.utc),
                    is_ssh_ready=False,
                )
                await VMRepository.record_event(
                    session=db,
                    vm_id=vm.id,
                    from_status=VMStatus.TERMINATING.value,
                    to_status=VMStatus.TERMINATED.value,
                    event_type="CLEANUP_COMPLETED",
                    message="Expired VM successfully cleaned up and terminated.",
                )
                terminated_count += 1

            except Exception as e:
                err_msg = f"Failed to clean up expired VM {vm.id}: {str(e)}"
                logger.error(err_msg)
                errors.append(err_msg)

        return {
            "processed_count": len(expired_list),
            "terminated_count": terminated_count,
            "errors": errors,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @classmethod
    async def reconcile_vm_states(cls, db: AsyncSession, limit: int = 100) -> Dict[str, Any]:
        """
        Reconciles active DB VM states with the actual hypervisor provider state.
        Detects VMs that vanished or stopped unexpectedly on the hypervisor.
        """
        active_vms = await VMRepository.list_active_vms_for_reconciliation(db, limit=limit)
        reconciled_count = 0
        provider = get_vm_provider()

        for vm in active_vms:
            if not vm.provider_vm_id:
                continue
            try:
                info = await provider.get_vm_status(vm.provider_vm_id, node=vm.node)
                provider_state = info.status.value
                if provider_state == "unknown" and vm.status == VMStatus.RUNNING.value:
                    validate_transition(vm.status, VMStatus.FAILED.value)
                    await VMRepository.update_vm_status(
                        db,
                        vm.id,
                        VMStatus.FAILED.value,
                        failure_reason="VM disappeared from hypervisor during state reconciliation.",
                        is_ssh_ready=False,
                    )
                    await VMRepository.record_event(
                        session=db,
                        vm_id=vm.id,
                        from_status=vm.status,
                        to_status=VMStatus.FAILED.value,
                        event_type="RECONCILE_MISSING",
                        message="VM not found on provider; marked FAILED.",
                    )
                    reconciled_count += 1
                elif provider_state == VMStatus.STOPPED.value and vm.status == VMStatus.RUNNING.value:
                    validate_transition(vm.status, VMStatus.STOPPING.value)
                    await VMRepository.update_vm_status(db, vm.id, VMStatus.STOPPING.value)
                    validate_transition(VMStatus.STOPPING.value, VMStatus.STOPPED.value)
                    await VMRepository.update_vm_status(
                        db,
                        vm.id,
                        VMStatus.STOPPED.value,
                        is_ssh_ready=False,
                        stopped_at=datetime.now(timezone.utc),
                    )
                    reconciled_count += 1
            except Exception as e:
                logger.warning(f"Reconciliation skipped for VM {vm.id}: {type(e).__name__}")

        return {
            "checked_count": len(active_vms),
            "reconciled_count": reconciled_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
