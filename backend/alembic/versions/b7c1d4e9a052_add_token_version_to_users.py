"""add token version to users

Revision ID: b7c1d4e9a052
Revises: 9a4e6b1d2c73
Create Date: 2026-11-15 11:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c1d4e9a052"
down_revision: str | Sequence[str] | None = "9a4e6b1d2c73"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("users", "token_version")
