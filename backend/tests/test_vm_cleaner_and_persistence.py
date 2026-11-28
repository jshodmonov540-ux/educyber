import uuid
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.vm import VirtualMachine, VMResourceProfile, VMStatus
from backend.app.vm_engine.service import VMLabEngineService
from backend.app.vm_engine.cleaner import VMCleaner
from backend.app.vm_engine.repository import VMRepository


@pytest.fixture
def pg_session_factory():
    engine = create_async_engine(settings.async_database_url, echo=False, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory


@pytest.mark.asyncio
async def test_vm_cleaner_sweeps_expired(pg_session_factory):
    """Verifies that the automated cleaner sweep terminates expired VMs."""
    async with pg_session_factory() as session:
        user = User(
            email=f"expire_{uuid.uuid4().hex[:6]}@cyberacademy.uz",
            full_name="Expire User",
            hashed_password=hash_password("Pass2026!"),
            role=UserRole.STUDENT,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        svc = VMLabEngineService(session)
        # Provision VM
        vm = await svc.provision_vm(user=user, profile_name="small")

        # Manually force expiration in database
        past_time = datetime.now(timezone.utc) - timedelta(minutes=15)
        vm.expires_at = past_time
        await session.commit()

        # Run sweep
        sweep_res = await VMCleaner.sweep_expired_vms(session)
        assert sweep_res["terminated_count"] >= 1

        # Verify VM in DB is now TERMINATED
        refreshed_vm = await VMRepository.get_vm_by_id(session, vm.id)
        assert refreshed_vm.status == VMStatus.TERMINATED.value
        assert refreshed_vm.terminated_at is not None


@pytest.mark.asyncio
async def test_vm_schema_integrity_in_pg(pg_session_factory):
    """Verifies that all Phase 8 tables and default resource profiles exist in PostgreSQL."""
    async with pg_session_factory() as session:
        # Check tables
        tables_res = await session.execute(
            text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('vm_resource_profiles', 'virtual_machines', 'vm_workers', 'vm_access_tickets', 'vm_events')
                ORDER BY table_name;
            """)
        )
        found_tables = [row[0] for row in tables_res.fetchall()]
        assert "virtual_machines" in found_tables
        assert "vm_resource_profiles" in found_tables
        assert "vm_workers" in found_tables
        assert "vm_access_tickets" in found_tables
        assert "vm_events" in found_tables

        # Check default seeded profiles
        profiles_res = await session.execute(
            select(VMResourceProfile).order_by(VMResourceProfile.cpu_cores)
        )
        profiles = list(profiles_res.scalars().all())
        names = [p.name for p in profiles]
        assert "small" in names
        assert "medium" in names
        assert "large" in names
