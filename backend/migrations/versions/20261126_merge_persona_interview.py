"""Join the persona API and interview employee/clock migration heads.

Keep both histories so databases upgraded through either branch retain their data.
"""

revision = "20261126_merge_persona_interview"
down_revision = ("20261124_merge_personas_projects", "20261125_merge_interview_clock")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
