"""chat storage: each user's saved conversations and messages, which analytics reads from

Revision ID: 20261103_chat_storage
Revises: 20261030_ingestion
"""

from alembic import op

revision = "20261103_chat_storage"
down_revision = "20261030_ingestion"
branch_labels = None
depends_on = None

# an earlier version of this branch had separate analytics tables, now replaced by these
OLD_ANALYTICS = "analytics_chat_personas, analytics_chat_sources, analytics_chat_turns"


def upgrade() -> None:
    op.execute(f"DROP TABLE IF EXISTS {OLD_ANALYTICS}")
    # cascade: the full chat text is private, so it goes when the account goes
    op.execute("""
        CREATE TABLE public.chat_conversations (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES public.users(user_id) ON DELETE CASCADE,
            title text NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
            model text,
            message_count integer NOT NULL DEFAULT 0,
            -- total time spent in this chat, the sum of chat_messages.usage_ms
            usage_ms bigint NOT NULL DEFAULT 0,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )""")
    op.execute(
        "CREATE INDEX chat_conversations_user_updated_idx "
        "ON public.chat_conversations (user_id, updated_at DESC, id DESC)"
    )
    # no foreign keys to documents: deleting a file must not delete or block chat history
    op.execute("""
        CREATE TABLE public.chat_messages (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            conversation_id uuid NOT NULL
                REFERENCES public.chat_conversations(id) ON DELETE CASCADE,
            message_id uuid UNIQUE,
            role text NOT NULL CHECK (role IN ('user', 'assistant')),
            content text NOT NULL,
            status text NOT NULL
                CHECK (status IN ('complete', 'no_answer', 'error', 'cancelled')),
            model text,
            -- user rows: documents attached. assistant rows: documents the answer used
            document_ids bigint[] NOT NULL DEFAULT '{}',
            sources jsonb NOT NULL DEFAULT '[]',
            -- user rows: keyword topic for the analytics page
            topic text,
            -- assistant rows: how long the reply took, and the time this turn counts as usage
            duration_ms integer,
            usage_ms integer,
            created_at timestamptz NOT NULL DEFAULT now()
        )""")
    op.execute(
        "CREATE INDEX chat_messages_conversation_idx ON public.chat_messages (conversation_id, id)"
    )
    # the analytics page filters messages by date
    op.execute("CREATE INDEX chat_messages_created_at_idx ON public.chat_messages (created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.chat_messages")
    op.execute("DROP TABLE IF EXISTS public.chat_conversations")
