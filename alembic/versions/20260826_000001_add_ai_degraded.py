"""add ai_degraded flag to runs

Revision ID: 20260826_000001
Revises: 20260823_000002
Create Date: 2026-08-26

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260826_000001"
down_revision: Union[str, None] = "20260823_000002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "runs",
        sa.Column("ai_degraded", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("runs", "ai_degraded")
