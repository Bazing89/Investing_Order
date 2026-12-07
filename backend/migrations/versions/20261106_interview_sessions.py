"""interview sessions: configured topics, progress and completion state

Revision ID: 20261106_interview_sessions
Revises: 20261105_interviews
"""

from alembic import op

revision = "20261106_interview_sessions"
down_revision = "20261105_interviews"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # rows written before this had free-form status, they count as still going
    op.execute(
        "UPDATE public.interviews SET status = 'in_progress' "
        "WHERE status IS NULL OR status NOT IN ('in_progress', 'completed')"
    )
    op.execute("UPDATE public.interviews SET status = 'completed' WHERE ended_at IS NOT NULL")
    # completed rows without an end time would fail interviews_completed_has_end below
    op.execute(
        "UPDATE public.interviews SET ended_at = now() "
        "WHERE status = 'completed' AND ended_at IS NULL"
    )
    op.execute("""
        ALTER TABLE public.interviews
            -- the topics the interview is set up to cover, in order
            ADD COLUMN topics text[] NOT NULL DEFAULT '{}',
            -- progress: index into topics of the topic being covered now
            ADD COLUMN current_topic integer NOT NULL DEFAULT 0,
            -- last turn or state change, sorts the list for resuming
            ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(),
            ALTER COLUMN status SET DEFAULT 'in_progress',
            ALTER COLUMN status SET NOT NULL,
            ADD CONSTRAINT interviews_status_valid
                CHECK (status IN ('in_progress', 'completed')),
            -- completed and ended_at always agree
            ADD CONSTRAINT interviews_completed_has_end
                CHECK ((status = 'completed') = (ended_at IS NOT NULL)),
            ADD CONSTRAINT interviews_current_topic_valid
                CHECK (current_topic >= 0)
    """)
    op.execute("DROP INDEX IF EXISTS public.interviews_user_id_idx")
    op.execute(
        "CREATE INDEX interviews_user_updated_idx "
        "ON public.interviews (user_id, updated_at DESC, interview_id DESC)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.interviews_user_updated_idx")
    op.execute("CREATE INDEX interviews_user_id_idx ON public.interviews (user_id)")
    op.execute("""
        ALTER TABLE public.interviews
            DROP CONSTRAINT interviews_current_topic_valid,
            DROP CONSTRAINT interviews_completed_has_end,
            DROP CONSTRAINT interviews_status_valid,
            ALTER COLUMN status DROP NOT NULL,
            ALTER COLUMN status DROP DEFAULT,
            DROP COLUMN updated_at,
            DROP COLUMN current_topic,
            DROP COLUMN topics
    """)
