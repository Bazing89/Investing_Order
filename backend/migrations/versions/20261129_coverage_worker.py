"""Durable coverage work and reusable, source-scoped evidence."""

from alembic import op

revision = "20261129_coverage_worker"
down_revision = "20261128_knowledge_coverage"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE document_evidence (
            document_id bigint NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            content_key char(64) NOT NULL,
            version char(64) NOT NULL,
            facts jsonb NOT NULL,
            PRIMARY KEY (document_id, content_key, version)
        );
        CREATE TABLE coverage_jobs (
            user_id uuid NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            scope_key text NOT NULL,
            focus_key char(64) NOT NULL,
            request jsonb NOT NULL,
            fingerprint char(64) NOT NULL,
            status text NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'running', 'complete', 'failed')),
            generation integer NOT NULL DEFAULT 1,
            attempts integer NOT NULL DEFAULT 0,
            analyzed integer NOT NULL DEFAULT 0,
            lease_token uuid,
            lease_until timestamptz,
            available_at timestamptz NOT NULL DEFAULT now(),
            requested_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (user_id, scope_key, focus_key)
        );
        CREATE INDEX coverage_jobs_pending ON coverage_jobs (available_at)
            WHERE status IN ('queued', 'running');
    """)


def downgrade():
    op.drop_table("coverage_jobs")
    op.drop_table("document_evidence")
