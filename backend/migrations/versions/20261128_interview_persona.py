"""Link an interview to the persona it builds: which kind it feeds (the interviewee's own
persona or the one for their role), the persona it went into, and how that build went.

A role persona the builder creates is marked with the role it's for (personas.role_key), so an
interview only ever joins one of those, never a persona someone else made that happens to have
the role's name.

Revision ID: 20261128_interview_persona
Revises: 20261127_unified_analytics
"""

from alembic import op

revision = "20261128_interview_persona"
down_revision = "20261127_unified_analytics"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE TYPE public.interview_persona_target AS ENUM ('individual', 'role')")
    op.execute("""
        ALTER TABLE public.interviews
            ADD COLUMN persona_target public.interview_persona_target
                NOT NULL DEFAULT 'individual',
            ADD COLUMN persona_id bigint REFERENCES public.personas(id) ON DELETE SET NULL,
            -- null until the transcript is confirmed. building: queued or running. drafted: the
            -- persona has a draft with this interview in it. deferred: the persona had a version
            -- in review, it runs again once that's decided. failed: see persona_error
            ADD COLUMN persona_status text CONSTRAINT interviews_persona_status_check
                CHECK (persona_status IN ('building', 'drafted', 'deferred', 'failed')),
            ADD COLUMN persona_error text
    """)
    op.execute("CREATE INDEX interviews_persona_id_idx ON public.interviews (persona_id)")
    op.execute("ALTER TABLE public.personas ADD COLUMN role_key text")
    op.execute(
        "CREATE UNIQUE INDEX personas_role_key_idx ON public.personas (role_key) "
        "WHERE role_key IS NOT NULL"
    )


def downgrade():
    op.execute("DROP INDEX public.personas_role_key_idx")
    op.execute("ALTER TABLE public.personas DROP COLUMN role_key")
    op.execute("DROP INDEX public.interviews_persona_id_idx")
    op.execute("""
        ALTER TABLE public.interviews
            DROP COLUMN persona_error,
            DROP COLUMN persona_status,
            DROP COLUMN persona_id,
            DROP COLUMN persona_target
    """)
    op.execute("DROP TYPE public.interview_persona_target")
