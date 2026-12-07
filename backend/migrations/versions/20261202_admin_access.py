"""Roles, who granted document access, paused personas, and the access log

Revision ID: 20261202_admin_access
Revises: 20261202_merge_embedding_dev

users.role becomes one of admin, executive or user (services/roles.py). Accounts without one,
or with anything else, become regular users; existing admins stay admins.

document_access records who gave each grant and when, now that admins give them on the admin
page. Grants made before this have neither: nobody knows who gave them or when, so both stay
empty instead of showing the day this migration ran.

personas.paused_at marks a published persona that can't answer after an access change
(services/access_changes.py).

access_log keeps every change of access for the admin page (services/access_log.py).
"""

from alembic import op

revision = "20261202_admin_access"
down_revision = "20261202_merge_embedding_dev"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE public.users SET role = 'user'
            WHERE role IS NULL OR role NOT IN ('admin', 'executive', 'user');
        ALTER TABLE public.users ALTER COLUMN role SET DEFAULT 'user';
        ALTER TABLE public.users ALTER COLUMN role SET NOT NULL;
        ALTER TABLE public.users ADD CONSTRAINT users_role_check
            CHECK (role IN ('admin', 'executive', 'user'));

        ALTER TABLE public.document_access
            ADD COLUMN granted_by uuid REFERENCES public.users(user_id) ON DELETE SET NULL,
            ADD COLUMN created_at timestamptz;
        ALTER TABLE public.document_access ALTER COLUMN created_at SET DEFAULT now();

        ALTER TABLE public.personas ADD COLUMN paused_at timestamptz;

        CREATE TABLE public.access_log (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            created_at timestamptz NOT NULL DEFAULT now(),
            actor_id uuid,
            actor text NOT NULL,
            action text NOT NULL,
            target_user_id uuid,
            document_id bigint,
            persona_id bigint,
            summary text NOT NULL,
            details jsonb NOT NULL DEFAULT '{}'
        );
        CREATE INDEX access_log_target_user_id_idx ON public.access_log (target_user_id);
        CREATE INDEX access_log_document_id_idx ON public.access_log (document_id);
        CREATE INDEX access_log_persona_id_idx ON public.access_log (persona_id);
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE public.access_log;
        ALTER TABLE public.personas DROP COLUMN paused_at;
        ALTER TABLE public.document_access DROP COLUMN created_at, DROP COLUMN granted_by;
        ALTER TABLE public.users DROP CONSTRAINT users_role_check;
        ALTER TABLE public.users ALTER COLUMN role DROP NOT NULL;
        ALTER TABLE public.users ALTER COLUMN role DROP DEFAULT;
        UPDATE public.users SET role = NULL WHERE role = 'user';
    """)
