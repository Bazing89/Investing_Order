"""Cache advisory coverage per viewer, scope and assessment focus."""

from alembic import op

revision = "20261128_knowledge_coverage"
down_revision = "20261127_unified_analytics"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE knowledge_assessments (
            user_id uuid NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            scope_key text NOT NULL,
            focus_key char(64) NOT NULL,
            fingerprint char(64) NOT NULL,
            result jsonb NOT NULL,
            PRIMARY KEY (user_id, scope_key, focus_key)
        )
    """)


def downgrade():
    op.drop_table("knowledge_assessments")
