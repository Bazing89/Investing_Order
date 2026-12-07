"""interviews: one row per interview, owned by a user

Revision ID: 20261105_interviews
Revises: 20261105_ingestion
"""

from alembic import op

revision = "20261105_interviews"
down_revision = "20261105_ingestion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # cascade: an interview belongs to its user, it goes when the account goes
    op.execute("""
        CREATE TABLE public.interviews (
            interview_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL REFERENCES public.users(user_id) ON DELETE CASCADE,
            transcript text,
            -- plain text for now, may become a link to employees once personas are designed
            target_persona text,
            subject text,
            role text,
            status text,
            created_at timestamptz NOT NULL DEFAULT now(),
            -- null while the interview is still going
            ended_at timestamptz,
            CONSTRAINT interviews_times_ordered CHECK (ended_at IS NULL OR ended_at >= created_at)
        )""")
    op.execute("CREATE INDEX interviews_user_id_idx ON public.interviews (user_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.interviews")
