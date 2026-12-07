"""Require recent client activity before starting an assessment."""

import sqlalchemy as sa
from alembic import op

revision = "20261206_coverage_activity"
down_revision = "20261205_capture_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("coverage_jobs", sa.Column("active_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("coverage_jobs", "active_until")
