"""Join persona analytics and interview-agent migrations without rewriting history.

Either branch may already be deployed. Alembic applies its missing sibling before
recording this merge, preserving existing persona and interview data.
"""

revision = "20261123_merge_persona_agent"
down_revision = ("20261122_conversation_persona", "20261116_interview_agent")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
