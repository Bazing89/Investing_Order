"""Link confirmed interview transcripts to their indexed documents."""

from alembic import op

revision = "20261110_transcript_review"
down_revision = "20261107_interview_turns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE public.interviews
        ADD COLUMN confirmed_at timestamptz,
        ADD COLUMN document_id bigint UNIQUE REFERENCES public.documents(id) ON DELETE SET NULL
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE public.interviews DROP COLUMN document_id, DROP COLUMN confirmed_at")
