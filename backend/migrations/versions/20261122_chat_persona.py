"""Store the persona picked in chat on each saved message, for persona analytics."""

import sqlalchemy as sa
from alembic import op

revision = "20261122_chat_persona"
down_revision = "20261110_transcript_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # null means no persona was picked ("All documents")
    op.add_column("chat_messages", sa.Column("persona", sa.Text(), nullable=True), schema="public")


def downgrade() -> None:
    op.drop_column("chat_messages", "persona", schema="public")
