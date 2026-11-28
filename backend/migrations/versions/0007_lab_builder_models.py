"""Add Lab Builder models: Lab extensions, LabTemplate, LabVersion, and LabAuditLog

Revision ID: 0007_lab_builder_models
Revises: 0006_roadmap_engine_models
Create Date: 2026-11-21 18:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0007_lab_builder_models'
down_revision: Union[str, None] = '0006_roadmap_engine_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new columns to labs table
    op.add_column('labs', sa.Column('category', sa.String(length=50), nullable=False, server_default='general'))
    op.add_column('labs', sa.Column('status', sa.String(length=50), nullable=False, server_default='draft'))
    op.add_column('labs', sa.Column('is_archived', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('labs', sa.Column('version', sa.Integer(), nullable=False, server_default='1'))
    op.add_column('labs', sa.Column('config', sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")))
    op.add_column('labs', sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True))

    op.create_index(op.f('ix_labs_category'), 'labs', ['category'], unique=False)
    op.create_index(op.f('ix_labs_status'), 'labs', ['status'], unique=False)
    op.create_index(op.f('ix_labs_is_archived'), 'labs', ['is_archived'], unique=False)
    op.create_index(op.f('ix_labs_created_by'), 'labs', ['created_by'], unique=False)

    # 2. Create lab_templates table
    op.create_table(
        'lab_templates',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('lab_type', sa.String(length=50), nullable=False),
        sa.Column('difficulty', sa.String(length=50), nullable=False, server_default='easy'),
        sa.Column('category', sa.String(length=50), nullable=False, server_default='general'),
        sa.Column('config', sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column('is_system', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_lab_templates_id'), 'lab_templates', ['id'], unique=False)
    op.create_index(op.f('ix_lab_templates_slug'), 'lab_templates', ['slug'], unique=True)
    op.create_index(op.f('ix_lab_templates_lab_type'), 'lab_templates', ['lab_type'], unique=False)
    op.create_index(op.f('ix_lab_templates_category'), 'lab_templates', ['category'], unique=False)
    op.create_index(op.f('ix_lab_templates_is_system'), 'lab_templates', ['is_system'], unique=False)
    op.create_index(op.f('ix_lab_templates_created_by'), 'lab_templates', ['created_by'], unique=False)

    # 3. Create lab_versions table
    op.create_table(
        'lab_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('labs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('config', sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column('changelog', sa.Text(), nullable=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_lab_versions_id'), 'lab_versions', ['id'], unique=False)
    op.create_index(op.f('ix_lab_versions_lab_id'), 'lab_versions', ['lab_id'], unique=False)
    op.create_index(op.f('ix_lab_versions_created_by'), 'lab_versions', ['created_by'], unique=False)

    # 4. Create lab_audit_logs table
    op.create_table(
        'lab_audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('labs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('details', sa.JSON(), nullable=True, server_default=sa.text("'{}'::json")),
        sa.Column('ip_address', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_lab_audit_logs_id'), 'lab_audit_logs', ['id'], unique=False)
    op.create_index(op.f('ix_lab_audit_logs_lab_id'), 'lab_audit_logs', ['lab_id'], unique=False)
    op.create_index(op.f('ix_lab_audit_logs_user_id'), 'lab_audit_logs', ['user_id'], unique=False)
    op.create_index(op.f('ix_lab_audit_logs_action'), 'lab_audit_logs', ['action'], unique=False)


def downgrade() -> None:
    op.drop_table('lab_audit_logs')
    op.drop_table('lab_versions')
    op.drop_table('lab_templates')

    op.drop_index(op.f('ix_labs_created_by'), table_name='labs')
    op.drop_index(op.f('ix_labs_is_archived'), table_name='labs')
    op.drop_index(op.f('ix_labs_status'), table_name='labs')
    op.drop_index(op.f('ix_labs_category'), table_name='labs')

    op.drop_column('labs', 'created_by')
    op.drop_column('labs', 'config')
    op.drop_column('labs', 'version')
    op.drop_column('labs', 'is_archived')
    op.drop_column('labs', 'status')
    op.drop_column('labs', 'category')
