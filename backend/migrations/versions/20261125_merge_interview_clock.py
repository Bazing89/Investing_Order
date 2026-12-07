"""Join the interview status/persona migrations and dev's project and interview-clock
migrations without rewriting history.

Either branch may already be applied. Alembic applies its missing sibling before
recording this merge, so existing interview, persona and project data is kept.
"""

revision = "20261125_merge_interview_clock"
down_revision = ("20261124_merge_interview_agent", "20261124_interview_clock")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
