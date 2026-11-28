"""Add education system enhancements: course pricing, objectives, archiving, preview counts, lesson attachments, and offline groups

Revision ID: 0005_education_system_models
Revises: 0004_dashboard_core_models
Create Date: 2026-11-21 17:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0005_education_system_models'
down_revision: Union[str, None] = '0004_dashboard_core_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new columns to courses table
    op.add_column('courses', sa.Column('price', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('courses', sa.Column('free_preview_lessons_count', sa.Integer(), nullable=False, server_default='2'))
    op.add_column('courses', sa.Column('learning_objectives', sa.JSON(), nullable=True))
    op.add_column('courses', sa.Column('is_archived', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.create_index(op.f('ix_courses_is_archived'), 'courses', ['is_archived'], unique=False)

    # 2. Add new columns to lessons table
    op.add_column('lessons', sa.Column('file_attachment_url', sa.String(length=500), nullable=True))
    op.add_column('lessons', sa.Column('is_published', sa.Boolean(), nullable=False, server_default=sa.text('true')))
    op.create_index(op.f('ix_lessons_is_published'), 'lessons', ['is_published'], unique=False)

    # 3. Create offline_groups table
    op.create_table(
        'offline_groups',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('course_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('courses.id', ondelete='CASCADE'), nullable=False),
        sa.Column('instructor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('schedule_info', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_offline_groups_id'), 'offline_groups', ['id'], unique=False)
    op.create_index(op.f('ix_offline_groups_course_id'), 'offline_groups', ['course_id'], unique=False)
    op.create_index(op.f('ix_offline_groups_instructor_id'), 'offline_groups', ['instructor_id'], unique=False)

    # 4. Create offline_students table
    op.create_table(
        'offline_students',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('group_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('offline_groups.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('enrolled_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('group_id', 'user_id', name='uq_group_user_offline'),
    )
    op.create_index(op.f('ix_offline_students_id'), 'offline_students', ['id'], unique=False)
    op.create_index(op.f('ix_offline_students_group_id'), 'offline_students', ['group_id'], unique=False)
    op.create_index(op.f('ix_offline_students_user_id'), 'offline_students', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('offline_students')
    op.drop_table('offline_groups')
    op.drop_index(op.f('ix_lessons_is_published'), table_name='lessons')
    op.drop_column('lessons', 'is_published')
    op.drop_column('lessons', 'file_attachment_url')
    op.drop_index(op.f('ix_courses_is_archived'), table_name='courses')
    op.drop_column('courses', 'is_archived')
    op.drop_column('courses', 'learning_objectives')
    op.drop_column('courses', 'free_preview_lessons_count')
    op.drop_column('courses', 'price')
