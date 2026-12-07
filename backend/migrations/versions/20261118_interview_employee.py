"""interviews.employee_id: the employee profile an interview captures knowledge from

Revision ID: 20261118_interview_employee
Revises: 20261117_personas

Documents already point at employees.id, so this lets a person's interview be combined with
their documents for the knowledge base. target_persona stays as free text.

Backfill: the person interviewed is the user who ran the interview, so existing interviews get
that user's employee profile. Users with no profile yet keep a null employee_id; confirming the
interview makes the profile and fills it in. A deleted employee leaves the interview with a null
employee_id, the same as documents losing their uploader.
"""

from alembic import op

revision = "20261118_interview_employee"
down_revision = "20261117_personas"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE public.interviews
            ADD COLUMN employee_id bigint REFERENCES public.employees(id) ON DELETE SET NULL
    """)
    op.execute("CREATE INDEX interviews_employee_id_idx ON public.interviews (employee_id)")
    op.execute("""
        UPDATE public.interviews AS i
        SET employee_id = e.id
        FROM public.employees AS e
        WHERE e.user_id = i.user_id
    """)


def downgrade() -> None:
    op.execute("DROP INDEX public.interviews_employee_id_idx")
    op.execute("ALTER TABLE public.interviews DROP COLUMN employee_id")
