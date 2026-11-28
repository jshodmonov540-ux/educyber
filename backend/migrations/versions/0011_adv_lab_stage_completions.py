"""Add advanced_lab_stage_completions for one-time stage bonus accounting

Revision ID: 0011_adv_lab_stage_completions
Revises: 0010_advanced_labs_models
Create Date: 2026-11-25 07:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0011_adv_lab_stage_completions'
down_revision: Union[str, None] = '0010_advanced_labs_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'advanced_lab_stage_completions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('progress_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_progress.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('stage_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_stages.id', ondelete='CASCADE'), nullable=False),
        sa.Column('bonus_awarded', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('user_id', 'stage_id', name='uq_adv_lab_user_stage_completion'),
    )
    op.create_index(op.f('ix_advanced_lab_stage_completions_id'), 'advanced_lab_stage_completions', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_stage_completions_progress_id'), 'advanced_lab_stage_completions', ['progress_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_stage_completions_user_id'), 'advanced_lab_stage_completions', ['user_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_stage_completions_stage_id'), 'advanced_lab_stage_completions', ['stage_id'], unique=False)


def downgrade() -> None:
    op.drop_table('advanced_lab_stage_completions')
