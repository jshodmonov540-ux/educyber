"""monetization audit log and refund states

Revision ID: 0013_monetization_audit
Revises: 0012_monetization_models
Create Date: 2026-11-25 08:20:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0013_monetization_audit"
down_revision = "0012_monetization_models"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Drop single-refund-per-payment constraint to support partial refunds & retry after failed refund
    op.drop_constraint("uq_refund_per_payment", "refunds", type_="unique")
    op.add_column("refunds", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.add_column("refunds", sa.Column("is_provider_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index("ix_refunds_idempotency_key", "refunds", ["idempotency_key"], unique=True)
    op.create_index("ix_refunds_status", "refunds", ["status"], unique=False)

    # Create immutable financial audit logs table
    op.create_table(
        "financial_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("admin_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("target_user_id", sa.Uuid(), nullable=True),
        sa.Column("before_state", sa.JSON(), nullable=False),
        sa.Column("after_state", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_financial_audit_logs_admin_id", "financial_audit_logs", ["admin_id"])
    op.create_index("ix_financial_audit_logs_action", "financial_audit_logs", ["action"])
    op.create_index("ix_financial_audit_logs_target_type", "financial_audit_logs", ["target_type"])
    op.create_index("ix_financial_audit_logs_target_id", "financial_audit_logs", ["target_id"])
    op.create_index("ix_financial_audit_logs_target_user_id", "financial_audit_logs", ["target_user_id"])
    op.create_index("ix_financial_audit_logs_correlation_id", "financial_audit_logs", ["correlation_id"])


def downgrade() -> None:
    op.drop_table("financial_audit_logs")
    op.drop_index("ix_refunds_status", table_name="refunds")
    op.drop_index("ix_refunds_idempotency_key", table_name="refunds")
    op.drop_column("refunds", "is_provider_confirmed")
    op.drop_column("refunds", "idempotency_key")
    op.create_unique_constraint("uq_refund_per_payment", "refunds", ["payment_id"])
