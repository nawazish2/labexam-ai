"""add data files and output checkers

Revision ID: 5e0f3c1a9b27
Revises: 1496314aa707
Create Date: 2026-10-28 19:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5e0f3c1a9b27"
down_revision: str | Sequence[str] | None = "1496314aa707"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "data_files",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("problem_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("problem_id", "name"),
    )
    op.add_column(
        "problems",
        sa.Column("checker", sa.String(length=10), server_default="exact", nullable=False),
    )
    op.add_column(
        "problems", sa.Column("tolerance", sa.Float(), server_default="0", nullable=False)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("problems", "tolerance")
    op.drop_column("problems", "checker")
    op.drop_table("data_files")
