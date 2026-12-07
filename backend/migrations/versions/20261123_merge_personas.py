"""joins the two migration branches that both start at 20261110_transcript_review: dev's
interview agent and the persona tables. it changes nothing itself"""

revision = "20261123_merge_personas"
down_revision = ("20261116_interview_agent", "20261117_personas")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
