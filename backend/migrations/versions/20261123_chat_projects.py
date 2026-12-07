"""Private folders for saved conversations."""

import sqlalchemy as sa
from alembic import op

revision = "20261123_chat_projects"
down_revision = "20261110_transcript_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_projects",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "user_id", sa.Uuid, sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.Text, nullable=False),
    )
    op.create_index("ix_chat_projects_user_id", "chat_projects", ["user_id"])
    op.add_column(
        "chat_conversations",
        sa.Column("project_id", sa.Uuid, sa.ForeignKey("chat_projects.id", ondelete="SET NULL")),
    )
    op.create_index("ix_chat_conversations_project_id", "chat_conversations", ["project_id"])


def downgrade() -> None:
    op.drop_column("chat_conversations", "project_id")
    op.drop_table("chat_projects")
