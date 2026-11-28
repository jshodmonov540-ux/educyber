from datetime import datetime, timezone
from typing import Optional, List, Tuple
import uuid
import zlib
from sqlalchemy import select, update, func, desc, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.vm import (
    VirtualMachine,
    VMResourceProfile,
    VMWorker,
    VMAccessTicket,
    VMEvent,
    VMStatus,
)


class VMRepository:
    """Async repository for VM Infrastructure persistence."""

    @staticmethod
    async def get_vm_by_id(session: AsyncSession, vm_id: uuid.UUID) -> Optional[VirtualMachine]:
        stmt = select(VirtualMachine).where(VirtualMachine.id == vm_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_active_vm_by_user_and_lab(
        session: AsyncSession, user_id: uuid.UUID, lab_id: uuid.UUID
    ) -> Optional[VirtualMachine]:
        terminal_statuses = [VMStatus.TERMINATED.value, VMStatus.EXPIRED.value, VMStatus.FAILED.value]
        stmt = select(VirtualMachine).where(
            VirtualMachine.user_id == user_id,
            VirtualMachine.lab_id == lab_id,
            VirtualMachine.status.not_in(terminal_statuses)
        ).order_by(desc(VirtualMachine.created_at)).limit(1)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def count_active_vms_by_user(session: AsyncSession, user_id: uuid.UUID) -> int:
        terminal_statuses = [VMStatus.TERMINATED.value, VMStatus.EXPIRED.value, VMStatus.FAILED.value]
        stmt = select(func.count(VirtualMachine.id)).where(
            VirtualMachine.user_id == user_id,
            VirtualMachine.status.not_in(terminal_statuses)
        )
        result = await session.execute(stmt)
        return result.scalar() or 0

    @staticmethod
    async def count_global_active_vms(session: AsyncSession) -> int:
        terminal_statuses = [VMStatus.TERMINATED.value, VMStatus.EXPIRED.value, VMStatus.FAILED.value]
        stmt = select(func.count(VirtualMachine.id)).where(
            VirtualMachine.status.not_in(terminal_statuses)
        )
        result = await session.execute(stmt)
        return result.scalar() or 0

    @staticmethod
    async def create_vm(
        session: AsyncSession,
        user_id: uuid.UUID,
        vm_name: str,
        provider_type: str,
        resource_profile: str,
        cpu_cores: int,
        memory_mb: int,
        disk_gb: int,
        expires_at: datetime,
        lab_id: Optional[uuid.UUID] = None,
        lab_session_id: Optional[uuid.UUID] = None,
        resource_profile_id: Optional[uuid.UUID] = None,
        node: str = "pve",
        is_simulated: bool = False,
        execution_mode: str = "SIMULATION",
    ) -> VirtualMachine:
        vm = VirtualMachine(
            user_id=user_id,
            lab_id=lab_id,
            lab_session_id=lab_session_id,
            resource_profile_id=resource_profile_id,
            vm_name=vm_name,
            provider_type=provider_type,
            resource_profile=resource_profile,
            cpu_cores=cpu_cores,
            memory_mb=memory_mb,
            disk_gb=disk_gb,
            node=node,
            status=VMStatus.PENDING.value,
            expires_at=expires_at,
            is_simulated=is_simulated,
            execution_mode=execution_mode,
        )
        session.add(vm)
        await session.commit()
        await session.refresh(vm)
        return vm

    @staticmethod
    async def update_vm_status(
        session: AsyncSession,
        vm_id: uuid.UUID,
        new_status: str,
        failure_reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        provider_vm_id: Optional[str] = None,
        is_ssh_ready: Optional[bool] = None,
        started_at: Optional[datetime] = None,
        stopped_at: Optional[datetime] = None,
        terminated_at: Optional[datetime] = None,
        connection_details: Optional[dict] = None,
    ) -> Optional[VirtualMachine]:
        vm = await VMRepository.get_vm_by_id(session, vm_id)
        if not vm:
            return None

        vm.status = new_status
        if failure_reason is not None:
            vm.failure_reason = failure_reason
        if ip_address is not None:
            vm.ip_address = ip_address
        if provider_vm_id is not None:
            vm.provider_vm_id = provider_vm_id
        if is_ssh_ready is not None:
            vm.is_ssh_ready = is_ssh_ready
        if started_at is not None:
            vm.started_at = started_at
        if stopped_at is not None:
            vm.stopped_at = stopped_at
        if terminated_at is not None:
            vm.terminated_at = terminated_at
        if connection_details is not None:
            vm.connection_details = connection_details

        await session.commit()
        await session.refresh(vm)
        return vm

    @staticmethod
    async def record_event(
        session: AsyncSession,
        vm_id: uuid.UUID,
        to_status: str,
        event_type: str,
        from_status: Optional[str] = None,
        message: Optional[str] = None,
        metadata_json: Optional[dict] = None,
    ) -> VMEvent:
        event = VMEvent(
            vm_id=vm_id,
            from_status=from_status,
            to_status=to_status,
            event_type=event_type,
            message=message,
            metadata_json=metadata_json or {},
        )
        session.add(event)
        await session.commit()
        await session.refresh(event)
        return event

    @staticmethod
    async def list_expired_vms(session: AsyncSession, limit: int = 50) -> List[VirtualMachine]:
        now = datetime.now(timezone.utc)
        non_terminal = [VMStatus.TERMINATED.value, VMStatus.TERMINATING.value]
        stmt = select(VirtualMachine).where(
            VirtualMachine.expires_at <= now,
            VirtualMachine.status.not_in(non_terminal)
        ).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # Resource Profiles
    @staticmethod
    async def get_profile_by_name(session: AsyncSession, name: str) -> Optional[VMResourceProfile]:
        stmt = select(VMResourceProfile).where(
            VMResourceProfile.name == name.lower(),
            VMResourceProfile.is_active == True  # noqa: E712
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_profiles(session: AsyncSession) -> List[VMResourceProfile]:
        stmt = select(VMResourceProfile).where(VMResourceProfile.is_active == True).order_by(VMResourceProfile.cpu_cores)  # noqa: E712
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # Access Tickets
    @staticmethod
    async def create_access_ticket(
        session: AsyncSession,
        vm_id: uuid.UUID,
        user_id: uuid.UUID,
        ticket_hash: str,
        expires_at: datetime,
        client_ip: Optional[str] = None,
    ) -> VMAccessTicket:
        ticket = VMAccessTicket(
            vm_id=vm_id,
            user_id=user_id,
            ticket_hash=ticket_hash,
            expires_at=expires_at,
            client_ip=client_ip,
            is_used=False,
        )
        session.add(ticket)
        await session.commit()
        await session.refresh(ticket)
        return ticket

    @staticmethod
    async def acquire_quota_locks(session: AsyncSession, user_id: uuid.UUID) -> None:
        """
        Acquires transaction-scoped PostgreSQL advisory locks in a strict canonical order
        (global lock -> user lock) to prevent deadlocks and serialize concurrent provisioning.
        """
        dialect = session.bind.dialect.name if session.bind else ""
        if dialect == "postgresql":
            user_lock_key = zlib.crc32(user_id.bytes) & 0x7FFFFFFF
            global_lock_key = 99887766
            await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": global_lock_key})
            await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": user_lock_key})

    @staticmethod
    async def acquire_vm_lock(session: AsyncSession, vm_id: uuid.UUID) -> None:
        """
        Acquires a transaction-scoped advisory lock for a specific VM ID to serialize
        concurrent provisioning vs teardown/termination operations.
        """
        dialect = session.bind.dialect.name if session.bind else ""
        if dialect == "postgresql":
            vm_lock_key = (zlib.crc32(vm_id.bytes) & 0x3FFFFFFF) + 100000000
            await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": vm_lock_key})

    @staticmethod
    async def list_active_vms_for_reconciliation(session: AsyncSession, limit: int = 100) -> List[VirtualMachine]:
        active_statuses = [
            VMStatus.PROVISIONING.value,
            VMStatus.STARTING.value,
            VMStatus.RUNNING.value,
            VMStatus.STOPPING.value,
            VMStatus.RESTARTING.value,
        ]
        stmt = select(VirtualMachine).where(
            VirtualMachine.status.in_(active_statuses)
        ).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def consume_valid_ticket_by_hash(session: AsyncSession, ticket_hash: str) -> Optional[VMAccessTicket]:
        """
        Atomically consumes a single-use ticket using UPDATE ... WHERE is_used=False RETURNING.
        Prevents TOCTOU race conditions under concurrent WebSocket requests.
        """
        now = datetime.now(timezone.utc)
        stmt = (
            update(VMAccessTicket)
            .where(
                VMAccessTicket.ticket_hash == ticket_hash,
                VMAccessTicket.is_used == False,  # noqa: E712
                VMAccessTicket.expires_at > now,
            )
            .values(is_used=True, used_at=now)
            .returning(VMAccessTicket)
        )
        result = await session.execute(stmt)
        ticket = result.scalar_one_or_none()
        await session.commit()
        return ticket

    @staticmethod
    async def get_valid_ticket_by_hash(session: AsyncSession, ticket_hash: str) -> Optional[VMAccessTicket]:
        now = datetime.now(timezone.utc)
        stmt = select(VMAccessTicket).where(
            VMAccessTicket.ticket_hash == ticket_hash,
            VMAccessTicket.is_used == False,  # noqa: E712
            VMAccessTicket.expires_at > now
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def mark_ticket_used(session: AsyncSession, ticket_id: uuid.UUID) -> None:
        now = datetime.now(timezone.utc)
        stmt = update(VMAccessTicket).where(VMAccessTicket.id == ticket_id).values(
            is_used=True,
            used_at=now
        )
        await session.execute(stmt)
        await session.commit()

    # Worker Heartbeats
    @staticmethod
    async def upsert_worker_heartbeat(
        session: AsyncSession,
        worker_id: str,
        hostname: str,
        ip_address: str,
        provider_type: str,
        status: str,
        max_concurrent_vms: int,
        current_vms_count: int,
        total_cpu_cores: Optional[float] = None,
        total_memory_mb: Optional[float] = None,
        available_memory_mb: Optional[float] = None,
        metadata_json: Optional[dict] = None,
    ) -> VMWorker:
        stmt = select(VMWorker).where(VMWorker.worker_id == worker_id)
        result = await session.execute(stmt)
        worker = result.scalar_one_or_none()
        now = datetime.now(timezone.utc)

        if not worker:
            worker = VMWorker(
                worker_id=worker_id,
                hostname=hostname,
                ip_address=ip_address,
                provider_type=provider_type,
                status=status,
                max_concurrent_vms=max_concurrent_vms,
                current_vms_count=current_vms_count,
                total_cpu_cores=total_cpu_cores,
                total_memory_mb=total_memory_mb,
                available_memory_mb=available_memory_mb,
                last_heartbeat_at=now,
                metadata_json=metadata_json or {},
            )
            session.add(worker)
        else:
            worker.hostname = hostname
            worker.ip_address = ip_address
            worker.provider_type = provider_type
            worker.status = status
            worker.max_concurrent_vms = max_concurrent_vms
            worker.current_vms_count = current_vms_count
            worker.total_cpu_cores = total_cpu_cores
            worker.total_memory_mb = total_memory_mb
            worker.available_memory_mb = available_memory_mb
            worker.last_heartbeat_at = now
            if metadata_json:
                worker.metadata_json = metadata_json

        await session.commit()
        await session.refresh(worker)
        return worker

    @staticmethod
    async def list_workers(session: AsyncSession) -> List[VMWorker]:
        stmt = select(VMWorker).order_by(desc(VMWorker.last_heartbeat_at))
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def list_vms_paginated(
        session: AsyncSession,
        status: Optional[str] = None,
        user_id: Optional[uuid.UUID] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[VirtualMachine], int]:
        query = select(VirtualMachine)
        count_query = select(func.count(VirtualMachine.id))

        if status:
            query = query.where(VirtualMachine.status == status)
            count_query = count_query.where(VirtualMachine.status == status)
        if user_id:
            query = query.where(VirtualMachine.user_id == user_id)
            count_query = count_query.where(VirtualMachine.user_id == user_id)

        query = query.order_by(desc(VirtualMachine.created_at)).offset(skip).limit(limit)

        items_res = await session.execute(query)
        count_res = await session.execute(count_query)

        return list(items_res.scalars().all()), (count_res.scalar() or 0)
