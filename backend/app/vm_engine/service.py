import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.models.user import User, UserRole
from backend.app.models.vm import VirtualMachine, VMStatus, VMExecutionMode
from backend.app.vm_engine.providers.base import VMConfig, VMProviderState
from backend.app.vm_engine.providers.factory import get_vm_provider
from backend.app.vm_engine.state_machine import validate_transition, InvalidStateTransitionError
from backend.app.vm_engine.repository import VMRepository

logger = logging.getLogger("vm_engine.service")


class VMLabEngineService:
    """
    Core Domain Service for Virtual Machine Lifecycle, Quotas, and Access Management.
    Enforces security, ownership, and resource constraints before delegating to hypervisors.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def provision_vm(
        self,
        user: User,
        lab_id: Optional[uuid.UUID] = None,
        profile_name: str = "small",
        custom_timeout_minutes: int = 60,
    ) -> VirtualMachine:
        """
        Validates quotas atomically under advisory locks, reserves resources, and triggers VM provisioning.
        Idempotent: Reuses existing active VM for the same user and lab if present.
        """
        # 0. Acquire transaction-scoped advisory locks to prevent quota & idempotency race conditions
        await VMRepository.acquire_quota_locks(self.db, user.id)

        # 1. Idempotency check: if user already has an active VM for this lab
        if lab_id:
            existing = await VMRepository.get_active_vm_by_user_and_lab(self.db, user.id, lab_id)
            if existing:
                logger.info(f"User {user.id} already has active VM {existing.id} for lab {lab_id}")
                return existing

        # 2. Check per-student VM count quota (EntitlementService + global cap)
        from backend.app.monetization.entitlements import EntitlementService
        active_count = await VMRepository.count_active_vms_by_user(self.db, user.id)
        try:
            await EntitlementService(self.db).check_lab_launch_quota(user, active_count)
        except PermissionError as e:
            raise ValueError(str(e))
        if active_count >= settings.MAX_VMS_PER_STUDENT:
            raise ValueError(
                f"Sizning faol virtual mashinalar limitingiz ({settings.MAX_VMS_PER_STUDENT}) to'lgan. "
                "Yangi VM ochish uchun avvalgisini to'xtating yoki yakunlang."
            )

        # 3. Check global hypervisor capacity
        global_active = await VMRepository.count_global_active_vms(self.db)
        if global_active >= settings.MAX_GLOBAL_CONCURRENT_VMS:
            raise RuntimeError(
                "Tizimda barcha virtual resurslar band qilingan. Iltimos, keyinroq qayta urinib ko'ring."
            )

        # 4. Validate requested resource profile strictly against DB profiles
        profile = await VMRepository.get_profile_by_name(self.db, profile_name)
        if not profile:
            if profile_name == "small":
                cpu, ram, disk = 1, 1024, 10
            else:
                raise ValueError(f"Noto'g'ri yoki faol bo'lmagan resurs profili: '{profile_name}'")
        else:
            cpu = profile.cpu_cores
            ram = profile.memory_mb
            disk = profile.disk_gb

        provider = get_vm_provider()
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=custom_timeout_minutes)
        vm_name = f"pca-vm-{user.id.hex[:6]}-{uuid.uuid4().hex[:6]}"

        is_sim = provider.provider_type == "simulation"
        exec_mode = VMExecutionMode.SIMULATION.value if is_sim else VMExecutionMode.REAL_VM.value

        # 5. Create PENDING VM record in database
        vm = await VMRepository.create_vm(
            session=self.db,
            user_id=user.id,
            lab_id=lab_id,
            resource_profile_id=profile.id if profile else None,
            vm_name=vm_name,
            provider_type=provider.provider_type,
            resource_profile=profile_name,
            cpu_cores=cpu,
            memory_mb=ram,
            disk_gb=disk,
            expires_at=expires_at,
            is_simulated=is_sim,
            execution_mode=exec_mode,
        )

        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=None,
            to_status=VMStatus.PENDING.value,
            event_type="PROVISION_REQUESTED",
            message=f"VM provisioning requested by {user.email}",
        )

        # 6. Delegate to hypervisor provider
        validate_transition(vm.status, VMStatus.PROVISIONING.value)
        await VMRepository.update_vm_status(self.db, vm.id, VMStatus.PROVISIONING.value)
        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=VMStatus.PENDING.value,
            to_status=VMStatus.PROVISIONING.value,
            event_type="PROVISIONING_STARTED",
            message=f"Calling {provider.provider_type} hypervisor create_vm()",
        )

        created_provider_vm_id: Optional[str] = None
        try:
            config = VMConfig(
                vm_name=vm_name,
                cpu_cores=cpu,
                memory_mb=ram,
                disk_gb=disk,
                ssh_user="student",
            )
            res = await provider.create_vm(config)
            created_provider_vm_id = res.provider_vm_id

            # Automatically start VM after provisioning
            start_res = await provider.start_vm(res.provider_vm_id)

            validate_transition(VMStatus.PROVISIONING.value, VMStatus.RUNNING.value)
            vm = await VMRepository.update_vm_status(
                session=self.db,
                vm_id=vm.id,
                new_status=VMStatus.RUNNING.value,
                provider_vm_id=res.provider_vm_id,
                ip_address=res.ip_address,
                is_ssh_ready=start_res.is_ssh_ready,
                started_at=datetime.now(timezone.utc),
                connection_details={
                    "provider": provider.provider_type,
                    "ssh_user": res.ssh_user,
                    "ssh_port": res.ssh_port,
                    "is_simulated": res.is_simulated,
                },
            )
            await VMRepository.record_event(
                session=self.db,
                vm_id=vm.id,
                from_status=VMStatus.PROVISIONING.value,
                to_status=VMStatus.RUNNING.value,
                event_type="VM_RUNNING",
                message="VM successfully provisioned, started, and ready for SSH access.",
            )
            return vm

        except Exception as e:
            logger.error(f"Failed to provision VM {vm.id}: {type(e).__name__}")
            # Rollback / cleanup any partially created VM on provider to avoid orphans
            if created_provider_vm_id:
                try:
                    await provider.destroy_vm(created_provider_vm_id, node=vm.node)
                except Exception as cleanup_err:
                    logger.warning(f"Orphan rollback cleanup failed for {created_provider_vm_id}: {type(cleanup_err).__name__}")

            validate_transition(VMStatus.PROVISIONING.value, VMStatus.FAILED.value)
            vm = await VMRepository.update_vm_status(
                session=self.db,
                vm_id=vm.id,
                new_status=VMStatus.FAILED.value,
                failure_reason=str(e),
            )
            await VMRepository.record_event(
                session=self.db,
                vm_id=vm.id,
                from_status=VMStatus.PROVISIONING.value,
                to_status=VMStatus.FAILED.value,
                event_type="PROVISION_FAILED",
                message=f"Provisioning error: {str(e)}",
            )
            raise RuntimeError(f"VM yaratishda xatolik yuz berdi: {str(e)}")

    async def start_vm(self, vm_id: uuid.UUID, user: User) -> VirtualMachine:
        vm = await self._get_authorized_vm(vm_id, user)
        validate_transition(vm.status, VMStatus.STARTING.value)

        provider = get_vm_provider()
        await VMRepository.update_vm_status(self.db, vm.id, VMStatus.STARTING.value)
        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=vm.status,
            to_status=VMStatus.STARTING.value,
            event_type="START_REQUESTED",
        )

        try:
            if vm.provider_vm_id:
                res = await provider.start_vm(vm.provider_vm_id, node=vm.node)
                ip = res.ip_address or vm.ip_address
                ssh_ready = res.is_ssh_ready
            else:
                ip = vm.ip_address
                ssh_ready = True

            validate_transition(VMStatus.STARTING.value, VMStatus.RUNNING.value)
            vm = await VMRepository.update_vm_status(
                session=self.db,
                vm_id=vm.id,
                new_status=VMStatus.RUNNING.value,
                ip_address=ip,
                is_ssh_ready=ssh_ready,
                started_at=datetime.now(timezone.utc),
            )
            await VMRepository.record_event(
                session=self.db,
                vm_id=vm.id,
                from_status=VMStatus.STARTING.value,
                to_status=VMStatus.RUNNING.value,
                event_type="VM_RUNNING",
                message="VM resumed to RUNNING state.",
            )
            return vm
        except Exception as e:
            validate_transition(VMStatus.STARTING.value, VMStatus.FAILED.value)
            await VMRepository.update_vm_status(self.db, vm.id, VMStatus.FAILED.value, failure_reason=str(e))
            raise

    async def stop_vm(self, vm_id: uuid.UUID, user: User) -> VirtualMachine:
        vm = await self._get_authorized_vm(vm_id, user)
        validate_transition(vm.status, VMStatus.STOPPING.value)

        provider = get_vm_provider()
        await VMRepository.update_vm_status(self.db, vm.id, VMStatus.STOPPING.value)
        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=vm.status,
            to_status=VMStatus.STOPPING.value,
            event_type="STOP_REQUESTED",
        )

        try:
            if vm.provider_vm_id:
                await provider.stop_vm(vm.provider_vm_id, node=vm.node)

            validate_transition(VMStatus.STOPPING.value, VMStatus.STOPPED.value)
            vm = await VMRepository.update_vm_status(
                session=self.db,
                vm_id=vm.id,
                new_status=VMStatus.STOPPED.value,
                is_ssh_ready=False,
                stopped_at=datetime.now(timezone.utc),
            )
            await VMRepository.record_event(
                session=self.db,
                vm_id=vm.id,
                from_status=VMStatus.STOPPING.value,
                to_status=VMStatus.STOPPED.value,
                event_type="VM_STOPPED",
                message="VM stopped successfully.",
            )
            return vm
        except Exception as e:
            validate_transition(VMStatus.STOPPING.value, VMStatus.FAILED.value)
            await VMRepository.update_vm_status(self.db, vm.id, VMStatus.FAILED.value, failure_reason=str(e))
            raise

    async def restart_vm(self, vm_id: uuid.UUID, user: User) -> VirtualMachine:
        vm = await self._get_authorized_vm(vm_id, user)
        validate_transition(vm.status, VMStatus.RESTARTING.value)

        provider = get_vm_provider()
        await VMRepository.update_vm_status(self.db, vm.id, VMStatus.RESTARTING.value)
        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=vm.status,
            to_status=VMStatus.RESTARTING.value,
            event_type="REBOOT_REQUESTED",
        )

        try:
            if vm.provider_vm_id:
                await provider.restart_vm(vm.provider_vm_id, node=vm.node)

            validate_transition(VMStatus.RESTARTING.value, VMStatus.RUNNING.value)
            vm = await VMRepository.update_vm_status(
                session=self.db,
                vm_id=vm.id,
                new_status=VMStatus.RUNNING.value,
                is_ssh_ready=True,
            )
            await VMRepository.record_event(
                session=self.db,
                vm_id=vm.id,
                from_status=VMStatus.RESTARTING.value,
                to_status=VMStatus.RUNNING.value,
                event_type="VM_RUNNING",
                message="VM restarted successfully.",
            )
            return vm
        except Exception as e:
            validate_transition(VMStatus.RESTARTING.value, VMStatus.FAILED.value)
            await VMRepository.update_vm_status(self.db, vm.id, VMStatus.FAILED.value, failure_reason=str(e))
            raise

    async def terminate_vm(self, vm_id: uuid.UUID, user: User) -> VirtualMachine:
        vm = await self._get_authorized_vm(vm_id, user)
        if vm.status == VMStatus.TERMINATED.value:
            return vm

        validate_transition(vm.status, VMStatus.TERMINATING.value)
        provider = get_vm_provider()

        await VMRepository.update_vm_status(self.db, vm.id, VMStatus.TERMINATING.value)
        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=vm.status,
            to_status=VMStatus.TERMINATING.value,
            event_type="TERMINATE_REQUESTED",
        )

        try:
            if vm.provider_vm_id:
                await provider.destroy_vm(vm.provider_vm_id, node=vm.node)
        except Exception as e:
            logger.warning(f"Error destroying provider VM {vm.provider_vm_id}: {str(e)}")

        validate_transition(VMStatus.TERMINATING.value, VMStatus.TERMINATED.value)
        vm = await VMRepository.update_vm_status(
            session=self.db,
            vm_id=vm.id,
            new_status=VMStatus.TERMINATED.value,
            is_ssh_ready=False,
            terminated_at=datetime.now(timezone.utc),
        )
        await VMRepository.record_event(
            session=self.db,
            vm_id=vm.id,
            from_status=VMStatus.TERMINATING.value,
            to_status=VMStatus.TERMINATED.value,
            event_type="VM_TERMINATED",
            message="Virtual Machine destroyed and resources released.",
        )
        return vm

    async def _get_authorized_vm(self, vm_id: uuid.UUID, user: User) -> VirtualMachine:
        vm = await VMRepository.get_vm_by_id(self.db, vm_id)
        if not vm:
            raise ValueError(f"Virtual Machine {vm_id} topilmadi.")

        # Student can only access their own VM; Admin can access any
        if user.role != UserRole.ADMIN and vm.user_id != user.id:
            raise PermissionError("Ushbu virtual mashinani boshqarishga sizda ruxsat yo'q.")
        return vm
