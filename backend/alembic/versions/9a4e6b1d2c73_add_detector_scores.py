"""add detector scores

Revision ID: 9a4e6b1d2c73
Revises: 3f7d2c8a41e6
Create Date: 2026-10-28 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9a4e6b1d2c73"
down_revision: str | Sequence[str] | None = "3f7d2c8a41e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Autogenerate doesn't notice new enum values
    op.execute("ALTER TYPE job_kind ADD VALUE IF NOT EXISTS 'detect'")
    op.create_table(
        "detector_scores",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["submission_id"], ["submissions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_detector_scores_submission_id"), "detector_scores", ["submission_id"], unique=True
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_detector_scores_submission_id"), table_name="detector_scores")
    op.drop_table("detector_scores")
    # Postgres can't remove a value from an enum, so job_kind keeps 'detect'
