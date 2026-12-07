"""Join analytics history with the persona/interview foundation.

Legacy persona text columns remain for already-applied PR 52 databases.
Runtime identity and analytics use chat_conversations.persona_id exclusively.
"""

revision = "20261127_unified_analytics"
down_revision = ("20261126_merge_persona_interview", "20261124_merge_persona_projects")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
