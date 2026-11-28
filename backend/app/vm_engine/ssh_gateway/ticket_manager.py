import secrets
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.models.lab import LabSession, LabSessionStatus
from backend.app.models.vm import VirtualMachine, VMAccessTicket, VMStatus
from backend.app.vm_engine.repository import VMRepository
from sqlalchemy import select


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class VMTicketManager:
    """Manages short-lived, single-use access tickets for secure VM SSH WebSocket connections."""

    @staticmethod
    def _hash_ticket(raw_ticket: str) -> str:
        return hashlib.sha256(raw_ticket.encode("utf-8")).hexdigest()

    @classmethod
    async def create_ticket(
        cls,
        session: AsyncSession,
        vm: VirtualMachine,
        user_id: uuid.UUID,
        client_ip: Optional[str] = None,
        duration_seconds: Optional[int] = None,
    ) -> Tuple[str, VMAccessTicket]:
        # Enforce security conditions
        if vm.user_id != user_id:
            raise PermissionError("Ruxsat berilmagan: Ushbu VM sizga tegishli emas.")

        if vm.status != VMStatus.RUNNING.value:
            raise ValueError(f"Faqat RUNNING holatidagi VM ga ulanish mumkin. Hozirgi holat: '{vm.status}'")

        now = datetime.now(timezone.utc)
        if _ensure_utc(vm.expires_at) <= now:
            raise ValueError("VM sessiyasi muddati tugagan. SSH terminal ochilmaydi.")

        if vm.lab_session_id:
            res = await session.execute(select(LabSession).where(LabSession.id == vm.lab_session_id))
            lab_sess = res.scalar_one_or_none()
            if not lab_sess or lab_sess.status != LabSessionStatus.RUNNING.value or _ensure_utc(lab_sess.expires_at) <= now:
                raise ValueError("Bog'langan laboratoriya sessiyasi faol emas yoki muddati tugagan.")

        raw_ticket = f"vmt_{secrets.token_urlsafe(32)}"
        ticket_hash = cls._hash_ticket(raw_ticket)
        ttl = duration_seconds or settings.VM_TICKET_EXPIRE_SECONDS
        expires_at = now + timedelta(seconds=ttl)

        ticket_record = await VMRepository.create_access_ticket(
            session=session,
            vm_id=vm.id,
            user_id=user_id,
            ticket_hash=ticket_hash,
            expires_at=expires_at,
            client_ip=client_ip,
        )

        return raw_ticket, ticket_record

    @classmethod
    async def validate_and_consume_ticket(
        cls,
        session: AsyncSession,
        raw_ticket: str,
        client_ip: Optional[str] = None,
    ) -> VirtualMachine:
        """
        Atomically validates and consumes a single-use ticket (preventing race-condition replay),
        verifies ownership, VM status, VM expiration, and linked LabSession expiration.
        """
        if not raw_ticket or not raw_ticket.startswith("vmt_"):
            raise PermissionError("Bilet ko'rsatilmadi yoki noto'g'ri formatda.")

        ticket_hash = cls._hash_ticket(raw_ticket)
        ticket = await VMRepository.consume_valid_ticket_by_hash(session, ticket_hash)
        if not ticket:
            raise PermissionError("Bilet yaroqsiz, allaqachon ishlatilgan yoki muddati o'tgan.")

        vm = await VMRepository.get_vm_by_id(session, ticket.vm_id)
        if not vm:
            raise ValueError("Bog'langan virtual mashina topilmadi.")

        if vm.user_id != ticket.user_id:
            raise PermissionError("Bilet egasi va VM egasi mos kelmadi.")

        if vm.status != VMStatus.RUNNING.value:
            raise ValueError(f"VM hozirda faol emas. Joriy holat: '{vm.status}'")

        now = datetime.now(timezone.utc)
        if _ensure_utc(vm.expires_at) <= now:
            raise ValueError("VM sessiyasi muddati tugagan.")

        if vm.lab_session_id:
            res = await session.execute(select(LabSession).where(LabSession.id == vm.lab_session_id))
            lab_sess = res.scalar_one_or_none()
            if not lab_sess or lab_sess.status != LabSessionStatus.RUNNING.value or _ensure_utc(lab_sess.expires_at) <= now:
                raise ValueError("Bog'langan laboratoriya sessiyasi muddati tugagan.")

        return vm
