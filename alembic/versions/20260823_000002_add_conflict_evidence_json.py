"""add conflict evidence_json traceability column

Revision ID: 20260823_000002
Revises: 20260823_000001
Create Date: 2026-08-23

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260823_000002"
down_revision: Union[str, None] = "20260823_000001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conflicts",
        sa.Column("evidence_json", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("conflicts", "evidence_json")