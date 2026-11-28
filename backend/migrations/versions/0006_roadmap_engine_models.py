"""Add Roadmap Engine models: topics, resources, prerequisites, enrollments, completions, and roadmap attributes

Revision ID: 0006_roadmap_engine_models
Revises: 0005_education_system_models
Create Date: 2026-11-21 17:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0006_roadmap_engine_models'
down_revision: Union[str, None] = '0005_education_system_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new columns to roadmaps table
    op.add_column('roadmaps', sa.Column('category', sa.String(length=100), nullable=False, server_default='SOC Analyst'))
    op.add_column('roadmaps', sa.Column('difficulty', sa.String(length=50), nullable=False, server_default='beginner'))
    op.add_column('roadmaps', sa.Column('estimated_hours', sa.Integer(), nullable=False, server_default='40'))
    op.add_column('roadmaps', sa.Column('required_knowledge', sa.Text(), nullable=True))
    op.add_column('roadmaps', sa.Column('learning_objectives', sa.JSON(), nullable=True))
    op.add_column('roadmaps', sa.Column('skills_to_acquire', sa.JSON(), nullable=True))
    op.add_column('roadmaps', sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True))
    op.add_column('roadmaps', sa.Column('is_archived', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('roadmaps', sa.Column('version', sa.Integer(), nullable=False, server_default='1'))

    op.create_index(op.f('ix_roadmaps_category'), 'roadmaps', ['category'], unique=False)
    op.create_index(op.f('ix_roadmaps_created_by'), 'roadmaps', ['created_by'], unique=False)
    op.create_index(op.f('ix_roadmaps_is_archived'), 'roadmaps', ['is_archived'], unique=False)

    # 2. Create roadmap_topics table
    op.create_table(
        'roadmap_topics',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('stage_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roadmap_stages.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('learning_objectives', sa.JSON(), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estimated_minutes', sa.Integer(), nullable=False, server_default='30'),
        sa.Column('is_published', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('stage_id', 'slug', name='uq_stage_topic_slug'),
    )
    op.create_index(op.f('ix_roadmap_topics_id'), 'roadmap_topics', ['id'], unique=False)
    op.create_index(op.f('ix_roadmap_topics_stage_id'), 'roadmap_topics', ['stage_id'], unique=False)
    op.create_index(op.f('ix_roadmap_topics_slug'), 'roadmap_topics', ['slug'], unique=False)
    op.create_index(op.f('ix_roadmap_topics_is_published'), 'roadmap_topics', ['is_published'], unique=False)

    # 3. Create roadmap_resources table
    op.create_table(
        'roadmap_resources',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('topic_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roadmap_topics.id', ondelete='CASCADE'), nullable=False),
        sa.Column('resource_type', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('url', sa.String(length=500), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('course_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('courses.id', ondelete='SET NULL'), nullable=True),
        sa.Column('lesson_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('lessons.id', ondelete='SET NULL'), nullable=True),
        sa.Column('lab_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('labs.id', ondelete='SET NULL'), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index(op.f('ix_roadmap_resources_id'), 'roadmap_resources', ['id'], unique=False)
    op.create_index(op.f('ix_roadmap_resources_topic_id'), 'roadmap_resources', ['topic_id'], unique=False)
    op.create_index(op.f('ix_roadmap_resources_course_id'), 'roadmap_resources', ['course_id'], unique=False)
    op.create_index(op.f('ix_roadmap_resources_lesson_id'), 'roadmap_resources', ['lesson_id'], unique=False)
    op.create_index(op.f('ix_roadmap_resources_lab_id'), 'roadmap_resources', ['lab_id'], unique=False)

    # 4. Create roadmap_prerequisites table
    op.create_table(
        'roadmap_prerequisites',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('topic_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roadmap_topics.id', ondelete='CASCADE'), nullable=False),
        sa.Column('prerequisite_topic_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roadmap_topics.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('topic_id', 'prerequisite_topic_id', name='uq_topic_prerequisite'),
    )
    op.create_index(op.f('ix_roadmap_prerequisites_id'), 'roadmap_prerequisites', ['id'], unique=False)
    op.create_index(op.f('ix_roadmap_prerequisites_topic_id'), 'roadmap_prerequisites', ['topic_id'], unique=False)
    op.create_index(op.f('ix_roadmap_prerequisites_prerequisite_topic_id'), 'roadmap_prerequisites', ['prerequisite_topic_id'], unique=False)

    # 5. Create user_roadmap_enrollments table
    op.create_table(
        'user_roadmap_enrollments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('roadmap_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roadmaps.id', ondelete='CASCADE'), nullable=False),
        sa.Column('enrolled_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('is_completed', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('user_id', 'roadmap_id', name='uq_user_roadmap_enrollment'),
    )
    op.create_index(op.f('ix_user_roadmap_enrollments_id'), 'user_roadmap_enrollments', ['id'], unique=False)
    op.create_index(op.f('ix_user_roadmap_enrollments_user_id'), 'user_roadmap_enrollments', ['user_id'], unique=False)
    op.create_index(op.f('ix_user_roadmap_enrollments_roadmap_id'), 'user_roadmap_enrollments', ['roadmap_id'], unique=False)

    # 6. Create topic_completions table
    op.create_table(
        'topic_completions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('topic_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roadmap_topics.id', ondelete='CASCADE'), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.UniqueConstraint('user_id', 'topic_id', name='uq_user_topic_completion'),
    )
    op.create_index(op.f('ix_topic_completions_id'), 'topic_completions', ['id'], unique=False)
    op.create_index(op.f('ix_topic_completions_user_id'), 'topic_completions', ['user_id'], unique=False)
    op.create_index(op.f('ix_topic_completions_topic_id'), 'topic_completions', ['topic_id'], unique=False)


def downgrade() -> None:
    op.drop_table('topic_completions')
    op.drop_table('user_roadmap_enrollments')
    op.drop_table('roadmap_prerequisites')
    op.drop_table('roadmap_resources')
    op.drop_table('roadmap_topics')

    op.drop_index(op.f('ix_roadmaps_is_archived'), table_name='roadmaps')
    op.drop_index(op.f('ix_roadmaps_created_by'), table_name='roadmaps')
    op.drop_index(op.f('ix_roadmaps_category'), table_name='roadmaps')

    op.drop_column('roadmaps', 'version')
    op.drop_column('roadmaps', 'is_archived')
    op.drop_column('roadmaps', 'created_by')
    op.drop_column('roadmaps', 'skills_to_acquire')
    op.drop_column('roadmaps', 'learning_objectives')
    op.drop_column('roadmaps', 'required_knowledge')
    op.drop_column('roadmaps', 'estimated_hours')
    op.drop_column('roadmaps', 'difficulty')
    op.drop_column('roadmaps', 'category')
