"""joins the two migration branches again: the persona tables and dev's chat projects and
interview clock. it changes nothing itself"""

revision = "20261124_merge_personas_projects"
down_revision = ("20261123_merge_personas", "20261124_interview_clock")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
