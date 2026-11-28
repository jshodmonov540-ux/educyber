"""Add Docker Lab Engine models: LabSession extensions, LabSessionEvent, and LabWorker

Revision ID: 0008_docker_lab_engine_models
Revises: 0007_lab_builder_models
Create Date: 2026-11-21 19:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0008_docker_lab_engine_models'
down_revision: Union[str, None] = '0007_lab_builder_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new columns to lab_sessions table
    op.add_column('lab_sessions', sa.Column('lab_version', sa.Integer(), nullable=False, server_default='1'))
    op.add_column('lab_sessions', sa.Column('worker_id', sa.String(length=100), nullable=True))
    op.add_column('lab_sessions', sa.Column('docker_container_id', sa.String(length=128), nullable=True))
    op.add_column('lab_sessions', sa.Column('docker_network_id', sa.String(length=128), nullable=True))
    op.add_column('lab_sessions', sa.Column('cpu_usage_percent', sa.Float(), nullable=True))
    op.add_column('lab_sessions', sa.Column('memory_usage_mb', sa.Float(), nullable=True))
    op.add_column('lab_sessions', sa.Column('storage_usage_mb', sa.Float(), nullable=True))
    op.add_column('lab_sessions', sa.Column('failure_reason', sa.Text(), nullable=True))
    op.add_column('lab_sessions', sa.Column('configuration_snapshot', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")))
    op.add_column('lab_sessions', sa.Column('access_token', sa.String(length=255), nullable=True))
    op.add_column('lab_sessions', sa.Column('access_url', sa.String(length=255), nullable=True))
    op.add_column('lab_sessions', sa.Column('started_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('lab_sessions', sa.Column('stopped_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('lab_sessions', sa.Column('last_heartbeat_at', sa.DateTime(timezone=True), nullable=True))

    op.create_index(op.f('ix_lab_sessions_worker_id'), 'lab_sessions', ['worker_id'], unique=False)
    op.create_index(op.f('ix_lab_sessions_docker_container_id'), 'lab_sessions', ['docker_container_id'], unique=False)

    # 2. Create lab_session_events table
    op.create_table(
        'lab_session_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('lab_sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('from_status', sa.String(length=50), nullable=True),
        sa.Column('to_status', sa.String(length=50), nullable=False),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_lab_session_events_id'), 'lab_session_events', ['id'], unique=False)
    op.create_index(op.f('ix_lab_session_events_session_id'), 'lab_session_events', ['session_id'], unique=False)
    op.create_index(op.f('ix_lab_session_events_to_status'), 'lab_session_events', ['to_status'], unique=False)
    op.create_index(op.f('ix_lab_session_events_event_type'), 'lab_session_events', ['event_type'], unique=False)

    # 3. Create lab_workers table
    op.create_table(
        'lab_workers',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('worker_id', sa.String(length=100), nullable=False),
        sa.Column('hostname', sa.String(length=255), nullable=False),
        sa.Column('ip_address', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('docker_version', sa.String(length=100), nullable=True),
        sa.Column('daemon_connected', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('max_concurrent_sessions', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('current_sessions_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_cpu_cores', sa.Float(), nullable=True),
        sa.Column('total_memory_mb', sa.Float(), nullable=True),
        sa.Column('available_memory_mb', sa.Float(), nullable=True),
        sa.Column('last_heartbeat_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('metadata_json', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_lab_workers_id'), 'lab_workers', ['id'], unique=False)
    op.create_index(op.f('ix_lab_workers_worker_id'), 'lab_workers', ['worker_id'], unique=True)
    op.create_index(op.f('ix_lab_workers_status'), 'lab_workers', ['status'], unique=False)
    op.create_index(op.f('ix_lab_workers_last_heartbeat_at'), 'lab_workers', ['last_heartbeat_at'], unique=False)


def downgrade() -> None:
    op.drop_table('lab_workers')
    op.drop_table('lab_session_events')

    op.drop_index(op.f('ix_lab_sessions_docker_container_id'), table_name='lab_sessions')
    op.drop_index(op.f('ix_lab_sessions_worker_id'), table_name='lab_sessions')

    op.drop_column('lab_sessions', 'last_heartbeat_at')
    op.drop_column('lab_sessions', 'stopped_at')
    op.drop_column('lab_sessions', 'started_at')
    op.drop_column('lab_sessions', 'access_url')
    op.drop_column('lab_sessions', 'access_token')
    op.drop_column('lab_sessions', 'configuration_snapshot')
    op.drop_column('lab_sessions', 'failure_reason')
    op.drop_column('lab_sessions', 'storage_usage_mb')
    op.drop_column('lab_sessions', 'memory_usage_mb')
    op.drop_column('lab_sessions', 'cpu_usage_percent')
    op.drop_column('lab_sessions', 'docker_network_id')
    op.drop_column('lab_sessions', 'docker_container_id')
    op.drop_column('lab_sessions', 'worker_id')
    op.drop_column('lab_sessions', 'lab_version')
