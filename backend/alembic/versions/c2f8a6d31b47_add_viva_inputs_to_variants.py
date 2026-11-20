"""add viva inputs to variants

Revision ID: c2f8a6d31b47
Revises: b7c1d4e9a052
Create Date: 2026-11-15 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c2f8a6d31b47"
down_revision: str | Sequence[str] | None = "b7c1d4e9a052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "variants", sa.Column("viva_inputs", sa.JSON(), server_default="[]", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("variants", "viva_inputs")
