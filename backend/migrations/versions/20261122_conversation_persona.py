"""Fix each chat to one persona: the one picked when the chat started."""

import sqlalchemy as sa
from alembic import op

revision = "20261122_conversation_persona"
down_revision = "20261122_chat_persona"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # null means no persona was picked ("All documents")
    op.add_column(
        "chat_conversations", sa.Column("persona", sa.Text(), nullable=True), schema="public"
    )
    # Use migration-local tables so future ORM changes cannot affect this backfill.
    chats = sa.table(
        "chat_conversations",
        sa.column("id", sa.Uuid()),
        sa.column("persona", sa.Text()),
        schema="public",
    )
    messages = sa.table(
        "chat_messages",
        sa.column("id", sa.BigInteger()),
        sa.column("conversation_id", sa.Uuid()),
        sa.column("persona", sa.Text()),
        schema="public",
    )
    first_persona = (
        sa.select(messages.c.persona)
        .where(messages.c.conversation_id == chats.c.id)
        .order_by(messages.c.id)
        .limit(1)
        .scalar_subquery()
    )
    op.execute(sa.update(chats).values(persona=first_persona))


def downgrade() -> None:
    op.drop_column("chat_conversations", "persona", schema="public")
