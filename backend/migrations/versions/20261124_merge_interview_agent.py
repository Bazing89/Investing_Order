"""Join the interview status/persona migrations and the interview-agent migration without
rewriting history.

Either branch may already be applied. Alembic applies its missing sibling before
recording this merge, so existing interview and persona data is kept.
"""

revision = "20261124_merge_interview_agent"
down_revision = ("20261118_interview_employee", "20261116_interview_agent")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
