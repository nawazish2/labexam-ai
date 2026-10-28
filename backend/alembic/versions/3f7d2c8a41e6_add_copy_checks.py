"""add copy checks and similarity pairs

Revision ID: 3f7d2c8a41e6
Revises: 5e0f3c1a9b27
Create Date: 2026-10-28 20:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3f7d2c8a41e6"
down_revision: str | Sequence[str] | None = "5e0f3c1a9b27"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Autogenerate doesn't notice new enum values
    op.execute("ALTER TYPE job_kind ADD VALUE IF NOT EXISTS 'copy_check'")
    op.create_table(
        "copy_checks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("exam_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "running", "done", "failed", name="copy_check_status"),
            nullable=False,
        ),
        sa.Column("answers", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.JSON(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_copy_checks_exam_id"), "copy_checks", ["exam_id"], unique=True)
    op.create_table(
        "similarity_pairs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("check_id", sa.Integer(), nullable=False),
        sa.Column("first_id", sa.Integer(), nullable=False),
        sa.Column("second_id", sa.Integer(), nullable=False),
        sa.Column("similarity", sa.Float(), nullable=False),
        sa.Column("max_similarity", sa.Float(), nullable=False),
        sa.Column("matches", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["check_id"], ["copy_checks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["first_id"], ["exam_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["second_id"], ["exam_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_similarity_pairs_check_id"), "similarity_pairs", ["check_id"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_similarity_pairs_check_id"), table_name="similarity_pairs")
    op.drop_table("similarity_pairs")
    op.drop_index(op.f("ix_copy_checks_exam_id"), table_name="copy_checks")
    op.drop_table("copy_checks")
    sa.Enum(name="copy_check_status").drop(op.get_bind(), checkfirst=False)
    # Postgres can't remove a value from an enum, so job_kind keeps 'copy_check'
