"""persona_summaries: each persona's RAPTOR tree, summaries of its sources' chunks

Revision ID: 20261128_persona_summaries
Revises: 20261127_unified_analytics

Level 1 summarizes clusters of chunks, level 2 clusters of level 1 summaries, and so on up to
one root. document_ids lists every document a summary is built from: search only shows a summary
to someone who can read all of them.
"""

from alembic import op

revision = "20261128_persona_summaries"
down_revision = "20261127_unified_analytics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE public.persona_summaries (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            persona_id bigint NOT NULL REFERENCES public.personas(id) ON DELETE CASCADE,
            level integer NOT NULL CHECK (level >= 1),
            content text NOT NULL,
            document_ids bigint[] NOT NULL CHECK (cardinality(document_ids) > 0),
            embedding vector(1536) NOT NULL,
            embedding_model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX persona_summaries_persona_id_idx ON public.persona_summaries (persona_id)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE public.persona_summaries")
