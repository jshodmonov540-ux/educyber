"""Add VM/SSH Infrastructure models: VirtualMachine, VMResourceProfile, VMWorker, VMAccessTicket, VMEvent

Revision ID: 0009_vm_infrastructure_models
Revises: 0008_docker_lab_engine_models
Create Date: 2026-11-22 21:30:00.000000

"""
from typing import Sequence, Union
import uuid
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0009_vm_infrastructure_models'
down_revision: Union[str, None] = '0008_docker_lab_engine_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create vm_resource_profiles table
    op.create_table(
        'vm_resource_profiles',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('name', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=False),
        sa.Column('cpu_cores', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('memory_mb', sa.Integer(), nullable=False, server_default='1024'),
        sa.Column('disk_gb', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('max_vms_per_student', sa.Integer(), nullable=False, server_default='2'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_vm_resource_profiles_id'), 'vm_resource_profiles', ['id'], unique=False)
    op.create_index(op.f('ix_vm_resource_profiles_name'), 'vm_resource_profiles', ['name'], unique=True)
    op.create_index(op.f('ix_vm_resource_profiles_is_active'), 'vm_resource_profiles', ['is_active'], unique=False)

    # 2. Create virtual_machines table
    op.create_table(
        'virtual_machines',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('lab_session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('lab_sessions.id', ondelete='CASCADE'), nullable=True),
        sa.Column('lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('labs.id', ondelete='SET NULL'), nullable=True),
        sa.Column('resource_profile_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('vm_resource_profiles.id', ondelete='SET NULL'), nullable=True),
        sa.Column('vm_name', sa.String(length=150), nullable=False),
        sa.Column('provider_type', sa.String(length=50), nullable=False, server_default='simulation'),
        sa.Column('provider_vm_id', sa.String(length=128), nullable=True),
        sa.Column('node', sa.String(length=100), nullable=False, server_default='pve'),
        sa.Column('resource_profile', sa.String(length=50), nullable=False, server_default='small'),
        sa.Column('cpu_cores', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('memory_mb', sa.Integer(), nullable=False, server_default='1024'),
        sa.Column('disk_gb', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('ip_address', sa.String(length=64), nullable=True),
        sa.Column('ssh_port', sa.Integer(), nullable=False, server_default='22'),
        sa.Column('ssh_user', sa.String(length=64), nullable=False, server_default='student'),
        sa.Column('is_ssh_ready', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('stopped_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('terminated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('failure_reason', sa.Text(), nullable=True),
        sa.Column('connection_details', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")),
        sa.Column('is_simulated', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('execution_mode', sa.String(length=50), nullable=False, server_default='SIMULATION'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_virtual_machines_id'), 'virtual_machines', ['id'], unique=False)
    op.create_index(op.f('ix_virtual_machines_user_id'), 'virtual_machines', ['user_id'], unique=False)
    op.create_index(op.f('ix_virtual_machines_lab_session_id'), 'virtual_machines', ['lab_session_id'], unique=False)
    op.create_index(op.f('ix_virtual_machines_lab_id'), 'virtual_machines', ['lab_id'], unique=False)
    op.create_index(op.f('ix_virtual_machines_vm_name'), 'virtual_machines', ['vm_name'], unique=False)
    op.create_index(op.f('ix_virtual_machines_provider_type'), 'virtual_machines', ['provider_type'], unique=False)
    op.create_index(op.f('ix_virtual_machines_provider_vm_id'), 'virtual_machines', ['provider_vm_id'], unique=False)
    op.create_index(op.f('ix_virtual_machines_status'), 'virtual_machines', ['status'], unique=False)
    op.create_index(op.f('ix_virtual_machines_is_simulated'), 'virtual_machines', ['is_simulated'], unique=False)
    op.create_index(op.f('ix_virtual_machines_expires_at'), 'virtual_machines', ['expires_at'], unique=False)

    # 3. Create vm_workers table
    op.create_table(
        'vm_workers',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('worker_id', sa.String(length=100), nullable=False),
        sa.Column('hostname', sa.String(length=255), nullable=False),
        sa.Column('ip_address', sa.String(length=64), nullable=False),
        sa.Column('provider_type', sa.String(length=50), nullable=False, server_default='simulation'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('max_concurrent_vms', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('current_vms_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_cpu_cores', sa.Float(), nullable=True),
        sa.Column('total_memory_mb', sa.Float(), nullable=True),
        sa.Column('available_memory_mb', sa.Float(), nullable=True),
        sa.Column('last_heartbeat_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('metadata_json', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_vm_workers_id'), 'vm_workers', ['id'], unique=False)
    op.create_index(op.f('ix_vm_workers_worker_id'), 'vm_workers', ['worker_id'], unique=True)
    op.create_index(op.f('ix_vm_workers_status'), 'vm_workers', ['status'], unique=False)
    op.create_index(op.f('ix_vm_workers_last_heartbeat_at'), 'vm_workers', ['last_heartbeat_at'], unique=False)

    # 4. Create vm_access_tickets table
    op.create_table(
        'vm_access_tickets',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('vm_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('virtual_machines.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('ticket_hash', sa.String(length=128), nullable=False),
        sa.Column('is_used', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('client_ip', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_vm_access_tickets_id'), 'vm_access_tickets', ['id'], unique=False)
    op.create_index(op.f('ix_vm_access_tickets_vm_id'), 'vm_access_tickets', ['vm_id'], unique=False)
    op.create_index(op.f('ix_vm_access_tickets_user_id'), 'vm_access_tickets', ['user_id'], unique=False)
    op.create_index(op.f('ix_vm_access_tickets_ticket_hash'), 'vm_access_tickets', ['ticket_hash'], unique=True)
    op.create_index(op.f('ix_vm_access_tickets_is_used'), 'vm_access_tickets', ['is_used'], unique=False)
    op.create_index(op.f('ix_vm_access_tickets_expires_at'), 'vm_access_tickets', ['expires_at'], unique=False)

    # 5. Create vm_events table
    op.create_table(
        'vm_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('vm_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('virtual_machines.id', ondelete='CASCADE'), nullable=False),
        sa.Column('from_status', sa.String(length=50), nullable=True),
        sa.Column('to_status', sa.String(length=50), nullable=False),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_vm_events_id'), 'vm_events', ['id'], unique=False)
    op.create_index(op.f('ix_vm_events_vm_id'), 'vm_events', ['vm_id'], unique=False)
    op.create_index(op.f('ix_vm_events_to_status'), 'vm_events', ['to_status'], unique=False)
    op.create_index(op.f('ix_vm_events_event_type'), 'vm_events', ['event_type'], unique=False)

    # 6. Seed default resource profiles
    op.execute(
        """
        INSERT INTO vm_resource_profiles (id, name, description, cpu_cores, memory_mb, disk_gb, max_vms_per_student, is_active, created_at, updated_at)
        VALUES 
            (uuid_generate_v4(), 'small', 'Small Profile: 1 vCPU, 1 GB RAM, 10 GB Disk (Default lab setup)', 1, 1024, 10, 2, true, now(), now()),
            (uuid_generate_v4(), 'medium', 'Medium Profile: 2 vCPU, 2 GB RAM, 20 GB Disk (Advanced tooling)', 2, 2048, 20, 2, true, now(), now()),
            (uuid_generate_v4(), 'large', 'Large Profile: 2 vCPU, 4 GB RAM, 30 GB Disk (Heavy workloads / CTF targets)', 2, 4096, 30, 1, true, now(), now())
        ON CONFLICT (name) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.drop_table('vm_events')
    op.drop_table('vm_access_tickets')
    op.drop_table('vm_workers')
    op.drop_table('virtual_machines')
    op.drop_table('vm_resource_profiles')
