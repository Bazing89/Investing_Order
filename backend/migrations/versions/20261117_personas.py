"""personas: who colleagues chat with, the employees behind them, their approved sources,
reviewed revisions, named grants, and which persona a chat was with

Revision ID: 20261117_personas
Revises: 20261116_interview_status_enum

No backfill: personas get created when a draft is built, and older chats keep a null
persona_id rather than a guessed one.
"""

from alembic import op

revision = "20261117_personas"
down_revision = "20261116_interview_status_enum"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE public.persona_kind AS ENUM ('individual', 'team')")
    op.execute("CREATE TYPE public.persona_visibility AS ENUM ('private', 'public')")
    # draft: being edited. in_review: sent to the contributors. approved: may be published.
    # rejected: sent back, the next edit starts a new draft
    op.execute(
        "CREATE TYPE public.persona_review_status "
        "AS ENUM ('draft', 'in_review', 'approved', 'rejected')"
    )

    op.execute("""
        CREATE TABLE public.personas (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name text NOT NULL CONSTRAINT personas_name_not_blank CHECK (btrim(name) <> ''),
            kind public.persona_kind NOT NULL DEFAULT 'individual',
            description text,
            -- who manages it (sharing, publishing). the person themselves for an individual
            owner_id uuid REFERENCES public.users(user_id) ON DELETE SET NULL,
            -- public: every signed-in colleague. private: only people with a grant
            visibility public.persona_visibility NOT NULL DEFAULT 'private',
            -- the revision colleagues chat with. null while it's still a draft
            published_revision_id bigint,
            published_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT personas_published_has_revision
                CHECK ((published_revision_id IS NULL) = (published_at IS NULL))
        )
    """)
    op.execute("CREATE INDEX personas_owner_id_idx ON public.personas (owner_id)")

    # the employees a persona is built from, two or more for a team persona
    op.execute("""
        CREATE TABLE public.persona_contributors (
            persona_id bigint NOT NULL REFERENCES public.personas(id) ON DELETE CASCADE,
            employee_id bigint NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
            PRIMARY KEY (persona_id, employee_id)
        )
    """)
    op.execute(
        "CREATE INDEX persona_contributors_employee_id_idx "
        "ON public.persona_contributors (employee_id)"
    )

    # the approved documents a persona answers from. the primary key keeps each one to
    # once per persona, and deleting a document takes it out of every persona
    op.execute("""
        CREATE TABLE public.persona_sources (
            persona_id bigint NOT NULL REFERENCES public.personas(id) ON DELETE CASCADE,
            document_id bigint NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
            PRIMARY KEY (persona_id, document_id)
        )
    """)
    op.execute(
        "CREATE INDEX persona_sources_document_id_idx ON public.persona_sources (document_id)"
    )

    # every version of a persona's profile, numbered 1, 2, 3... per persona. old ones are
    # kept so the published one never changes under an edit
    op.execute("""
        CREATE TABLE public.persona_revisions (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            persona_id bigint NOT NULL REFERENCES public.personas(id) ON DELETE CASCADE,
            number integer NOT NULL CONSTRAINT persona_revisions_number_positive
                CHECK (number >= 1),
            status public.persona_review_status NOT NULL DEFAULT 'draft',
            -- what the persona answers as: its instructions and summary of the person
            profile text NOT NULL DEFAULT '',
            created_by uuid REFERENCES public.users(user_id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            submitted_at timestamptz,
            reviewed_by uuid REFERENCES public.users(user_id) ON DELETE SET NULL,
            reviewed_at timestamptz,
            review_note text,
            CONSTRAINT persona_revisions_number_unique UNIQUE (persona_id, number),
            -- target of personas_published_revision_fkey, so the published revision is
            -- always one of the persona's own
            CONSTRAINT persona_revisions_persona_id_id_key UNIQUE (persona_id, id),
            -- a decision has a time, and only decided revisions have one
            CONSTRAINT persona_revisions_reviewed_has_time
                CHECK ((status IN ('approved', 'rejected')) = (reviewed_at IS NOT NULL)),
            CONSTRAINT persona_revisions_submitted_has_time
                CHECK (status = 'draft' OR submitted_at IS NOT NULL)
        )
    """)
    # one revision being worked on at a time, so two editors can't fork the draft
    op.execute(
        "CREATE UNIQUE INDEX persona_revisions_one_open_idx ON public.persona_revisions "
        "(persona_id) WHERE status IN ('draft', 'in_review')"
    )
    op.execute("""
        ALTER TABLE public.personas
            ADD CONSTRAINT personas_published_revision_fkey
                FOREIGN KEY (id, published_revision_id)
                REFERENCES public.persona_revisions (persona_id, id)
    """)

    # named colleagues allowed to chat with a private persona. revoking is deleting the row.
    # a grant never opens the documents behind the persona, those keep their own rules
    op.execute("""
        CREATE TABLE public.persona_grants (
            persona_id bigint NOT NULL REFERENCES public.personas(id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES public.users(user_id) ON DELETE CASCADE,
            granted_by uuid REFERENCES public.users(user_id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (persona_id, user_id)
        )
    """)
    op.execute("CREATE INDEX persona_grants_user_id_idx ON public.persona_grants (user_id)")

    # the persona a chat was with. null for chats from before this and chats with no persona.
    # deleting a persona keeps its chats, they're the user's history
    op.execute("""
        ALTER TABLE public.chat_conversations
            ADD COLUMN persona_id bigint REFERENCES public.personas(id) ON DELETE SET NULL
    """)
    op.execute(
        "CREATE INDEX chat_conversations_persona_id_idx ON public.chat_conversations (persona_id)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE public.chat_conversations DROP COLUMN persona_id")
    op.execute("DROP TABLE public.persona_grants")
    op.execute("ALTER TABLE public.personas DROP CONSTRAINT personas_published_revision_fkey")
    op.execute("DROP TABLE public.persona_revisions")
    op.execute("DROP TABLE public.persona_sources")
    op.execute("DROP TABLE public.persona_contributors")
    op.execute("DROP TABLE public.personas")
    op.execute("DROP TYPE public.persona_review_status")
    op.execute("DROP TYPE public.persona_visibility")
    op.execute("DROP TYPE public.persona_kind")
