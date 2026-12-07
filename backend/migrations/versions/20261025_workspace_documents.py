"""Separate dev document persistence from integer-ID employee ingestion tables."""

from alembic import op

revision = "20261025_workspace"
down_revision = "cc20467290b7"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS workspace")
    bind = op.get_bind()
    # Fresh installations create these in workspace in the baseline migration.
    from sqlalchemy import text

    legacy = bind.execute(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name='documents' AND column_name='doc_id'"
        )
    ).scalar()
    if legacy:
        for table in ("documents", "sections", "chunks"):
            op.execute(f"ALTER TABLE public.{table} SET SCHEMA workspace")


def downgrade():
    # Keep document data in its isolated schema; older migration downgrades handle it.
    pass
