"""Add Phase 9 Advanced Labs models

Revision ID: 0010_advanced_labs_models
Revises: 0009_vm_infrastructure_models
Create Date: 2026-11-25 07:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0010_advanced_labs_models'
down_revision: Union[str, None] = '0009_vm_infrastructure_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. advanced_labs
    op.create_table(
        'advanced_labs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('scenario', sa.Text(), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('difficulty', sa.String(length=50), nullable=False, server_default='medium'),
        sa.Column('estimated_minutes', sa.Integer(), nullable=False, server_default='60'),
        sa.Column('learning_objectives', sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column('prerequisites', sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column('environment_type', sa.String(length=50), nullable=False, server_default='docker'),
        sa.Column('linked_lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('labs.id', ondelete='SET NULL'), nullable=True),
        sa.Column('max_score', sa.Integer(), nullable=False, server_default='500'),
        sa.Column('completion_bonus', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('max_flag_attempts_per_task', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('incorrect_attempt_penalty', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_advanced_labs_id'), 'advanced_labs', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_labs_slug'), 'advanced_labs', ['slug'], unique=True)
    op.create_index(op.f('ix_advanced_labs_category'), 'advanced_labs', ['category'], unique=False)
    op.create_index(op.f('ix_advanced_labs_difficulty'), 'advanced_labs', ['difficulty'], unique=False)
    op.create_index(op.f('ix_advanced_labs_is_active'), 'advanced_labs', ['is_active'], unique=False)
    op.create_index(op.f('ix_advanced_labs_linked_lab_id'), 'advanced_labs', ['linked_lab_id'], unique=False)
    op.create_index(op.f('ix_advanced_labs_created_by'), 'advanced_labs', ['created_by'], unique=False)

    # 2. advanced_lab_stages
    op.create_table(
        'advanced_lab_stages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_labs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('order_index', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('stage_completion_bonus', sa.Integer(), nullable=False, server_default='20'),
        sa.Column('requires_previous_stage', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('lab_id', 'order_index', name='uq_adv_lab_stage_order'),
    )
    op.create_index(op.f('ix_advanced_lab_stages_id'), 'advanced_lab_stages', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_stages_lab_id'), 'advanced_lab_stages', ['lab_id'], unique=False)

    # 3. advanced_lab_tasks
    op.create_table(
        'advanced_lab_tasks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('stage_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_stages.id', ondelete='CASCADE'), nullable=False),
        sa.Column('order_index', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('points', sa.Integer(), nullable=False, server_default='100'),
        sa.Column('flag_hash', sa.String(length=128), nullable=False),
        sa.Column('case_insensitive', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('flag_format_hint', sa.String(length=64), nullable=False, server_default='PCA{...}'),
        sa.Column('is_required', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_advanced_lab_tasks_id'), 'advanced_lab_tasks', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_tasks_stage_id'), 'advanced_lab_tasks', ['stage_id'], unique=False)

    # 4. advanced_lab_hints
    op.create_table(
        'advanced_lab_hints',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('order_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('point_penalty', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('requires_previous_hint', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_advanced_lab_hints_id'), 'advanced_lab_hints', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_hints_task_id'), 'advanced_lab_hints', ['task_id'], unique=False)

    # 5. advanced_lab_progress
    op.create_table(
        'advanced_lab_progress',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_labs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('lab_session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('lab_sessions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('vm_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('virtual_machines.id', ondelete='SET NULL'), nullable=True),
        sa.Column('current_stage_order', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('score', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='in_progress'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('user_id', 'lab_id', name='uq_adv_lab_user_progress'),
    )
    op.create_index(op.f('ix_advanced_lab_progress_id'), 'advanced_lab_progress', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_progress_user_id'), 'advanced_lab_progress', ['user_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_progress_lab_id'), 'advanced_lab_progress', ['lab_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_progress_status'), 'advanced_lab_progress', ['status'], unique=False)

    # 6. advanced_lab_attempts
    op.create_table(
        'advanced_lab_attempts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('progress_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_progress.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('submitted_hash', sa.String(length=128), nullable=False),
        sa.Column('is_correct', sa.Boolean(), nullable=False),
        sa.Column('points_delta', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_advanced_lab_attempts_id'), 'advanced_lab_attempts', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_attempts_progress_id'), 'advanced_lab_attempts', ['progress_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_attempts_user_id'), 'advanced_lab_attempts', ['user_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_attempts_task_id'), 'advanced_lab_attempts', ['task_id'], unique=False)

    # 7. advanced_lab_hint_unlocks
    op.create_table(
        'advanced_lab_hint_unlocks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('progress_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_progress.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('hint_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_hints.id', ondelete='CASCADE'), nullable=False),
        sa.Column('penalty_applied', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('user_id', 'hint_id', name='uq_adv_lab_user_hint'),
    )
    op.create_index(op.f('ix_advanced_lab_hint_unlocks_id'), 'advanced_lab_hint_unlocks', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_hint_unlocks_progress_id'), 'advanced_lab_hint_unlocks', ['progress_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_hint_unlocks_user_id'), 'advanced_lab_hint_unlocks', ['user_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_hint_unlocks_hint_id'), 'advanced_lab_hint_unlocks', ['hint_id'], unique=False)

    # 8. advanced_lab_task_completions
    op.create_table(
        'advanced_lab_task_completions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('progress_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_progress.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('advanced_lab_tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('points_awarded', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('user_id', 'task_id', name='uq_adv_lab_user_task_completion'),
    )
    op.create_index(op.f('ix_advanced_lab_task_completions_id'), 'advanced_lab_task_completions', ['id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_task_completions_progress_id'), 'advanced_lab_task_completions', ['progress_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_task_completions_user_id'), 'advanced_lab_task_completions', ['user_id'], unique=False)
    op.create_index(op.f('ix_advanced_lab_task_completions_task_id'), 'advanced_lab_task_completions', ['task_id'], unique=False)


def downgrade() -> None:
    op.drop_table('advanced_lab_task_completions')
    op.drop_table('advanced_lab_hint_unlocks')
    op.drop_table('advanced_lab_attempts')
    op.drop_table('advanced_lab_progress')
    op.drop_table('advanced_lab_hints')
    op.drop_table('advanced_lab_tasks')
    op.drop_table('advanced_lab_stages')
    op.drop_table('advanced_labs')
