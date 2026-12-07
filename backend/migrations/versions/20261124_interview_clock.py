"""Persist active interview time and pauses."""

from alembic import op

revision = "20261124_interview_clock"
down_revision = "20261123_merge_projects_agent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE interviews ADD COLUMN elapsed_ms bigint NOT NULL DEFAULT 0,
        ADD COLUMN active_since timestamptz DEFAULT now();
        UPDATE interviews SET active_since = created_at WHERE status = 'in_progress';
        UPDATE interviews SET active_since = NULL,
        elapsed_ms = greatest(0, extract(epoch FROM (ended_at - created_at)) * 1000)
        WHERE status = 'completed';
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE interviews DROP COLUMN active_since, DROP COLUMN elapsed_ms")
