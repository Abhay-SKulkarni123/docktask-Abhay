"""add deliverables table and document analysis fields

Revision ID: 20260823_000000
Revises: e01bd4c9c1ee
Create Date: 2026-08-23

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260823_000000"
down_revision: Union[str, None] = "e01bd4c9c1ee"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new analysis fields to documents table
    op.add_column(
        "documents",
        sa.Column("key_entities", sa.JSON(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("claims", sa.JSON(), nullable=True),
    )

    # Create deliverables table
    op.create_table(
        "deliverables",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("run_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("evidence_links", sa.JSON(), nullable=True),
        sa.Column("conflicts", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_deliverables_run_id",
        "deliverables",
        ["run_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_deliverables_run_id", table_name="deliverables")
    op.drop_table("deliverables")
    op.drop_column("documents", "claims")
    op.drop_column("documents", "key_entities")
