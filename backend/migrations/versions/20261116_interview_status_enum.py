"""interviews.status becomes the interview_status enum instead of text + a CHECK

Revision ID: 20261116_interview_status_enum
Revises: 20261110_transcript_review
"""

from alembic import op

revision = "20261116_interview_status_enum"
down_revision = "20261110_transcript_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE public.interview_status AS ENUM ('in_progress', 'completed')")
    # the enum replaces interviews_status_valid. interviews_completed_has_end compares status
    # to text, so it's dropped while the type changes and added back against the enum
    op.execute("""
        ALTER TABLE public.interviews
            DROP CONSTRAINT interviews_status_valid,
            DROP CONSTRAINT interviews_completed_has_end,
            ALTER COLUMN status DROP DEFAULT,
            ALTER COLUMN status TYPE public.interview_status
                USING status::public.interview_status,
            ALTER COLUMN status SET DEFAULT 'in_progress',
            ADD CONSTRAINT interviews_completed_has_end
                CHECK ((status = 'completed') = (ended_at IS NOT NULL))
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE public.interviews
            DROP CONSTRAINT interviews_completed_has_end,
            ALTER COLUMN status DROP DEFAULT,
            ALTER COLUMN status TYPE text USING status::text,
            ALTER COLUMN status SET DEFAULT 'in_progress',
            ADD CONSTRAINT interviews_status_valid
                CHECK (status IN ('in_progress', 'completed')),
            ADD CONSTRAINT interviews_completed_has_end
                CHECK ((status = 'completed') = (ended_at IS NOT NULL))
    """)
    op.execute("DROP TYPE public.interview_status")
