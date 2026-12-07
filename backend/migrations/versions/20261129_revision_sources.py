"""persona_revisions.source_document_ids: what a version was built from, and
personas.tree_read_at

Revision ID: 20261129_revision_sources
Revises: 20261128_persona_summaries

A generated draft quotes the documents it was built from, so each version keeps their ids. It
only goes live, and is only shown, to people who can open all of them: checked when it's
published, when the people who'd see it change, and when someone lists the versions. Existing
versions weren't generated, so they start with none.

tree_read_at is when the RAPTOR tree in place read the persona's sources (raptor.py): a rebuild
that read them earlier never replaces it, so newer material is never dropped.
"""

from alembic import op

revision = "20261129_revision_sources"
down_revision = "20261128_persona_summaries"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE public.persona_revisions
            ADD COLUMN source_document_ids bigint[] NOT NULL DEFAULT '{}';
        ALTER TABLE public.personas ADD COLUMN tree_read_at timestamptz;
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE public.personas DROP COLUMN tree_read_at;
        ALTER TABLE public.persona_revisions DROP COLUMN source_document_ids;
    """)
