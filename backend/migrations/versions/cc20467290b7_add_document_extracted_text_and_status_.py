"""add document extracted text and status check

Revision ID: cc20467290b7
Revises: 378d3c27dc48
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "cc20467290b7"
down_revision: str | Sequence[str] | None = "378d3c27dc48"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# add extracted text, error message, last-updated time, and limit status to four values
def upgrade() -> None:
    # A database may already have applied dev's original public-table baseline.
    op.execute("CREATE SCHEMA IF NOT EXISTS workspace")
    columns = (
        sa.inspect(op.get_bind()).get_columns("documents", schema="public")
        if (sa.inspect(op.get_bind()).has_table("documents", schema="public"))
        else []
    )
    if any(column["name"] == "doc_id" for column in columns):
        for table in ("documents", "sections", "chunks"):
            op.execute(f"ALTER TABLE public.{table} SET SCHEMA workspace")
    op.add_column(
        "documents", sa.Column("extracted_text", sa.Text(), nullable=True), schema="workspace"
    )
    op.add_column(
        "documents", sa.Column("error_message", sa.Text(), nullable=True), schema="workspace"
    )
    op.add_column(
        "documents",
        sa.Column(
            "date_updated",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        schema="workspace",
    )
    op.create_check_constraint(
        "documents_status_check",
        "documents",
        "status IN ('pending', 'processing', 'completed', 'failed')",
        schema="workspace",
    )


# undo upgrade in reverse order
def downgrade() -> None:
    op.drop_constraint("documents_status_check", "documents", type_="check", schema="workspace")
    op.drop_column("documents", "date_updated", schema="workspace")
    op.drop_column("documents", "error_message", schema="workspace")
    op.drop_column("documents", "extracted_text", schema="workspace")
