"""Create the receipts and receipt_events tables."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "receipts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("failure_reason", sa.Text()),
        sa.Column("vendor", sa.String(200)),
        sa.Column("total", sa.Numeric(12, 2)),
        sa.Column("purchased_on", sa.Date()),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_receipts_user_purchased", "receipts", ["user_id", "purchased_on"])
    op.create_table(
        "receipt_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "receipt_id",
            sa.Uuid(),
            sa.ForeignKey("receipts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("function", sa.String(32), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_receipt_events_receipt_id", "receipt_events", ["receipt_id"])


def downgrade() -> None:
    op.drop_table("receipt_events")
    op.drop_table("receipts")
