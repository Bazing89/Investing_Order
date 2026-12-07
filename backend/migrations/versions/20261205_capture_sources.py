"""Persist the supporting sources selected during each contribution."""

from alembic import op

revision = "20261205_capture_sources"
down_revision = "20261204_account_exit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE contribution_collections (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            interview_id uuid UNIQUE REFERENCES interviews(interview_id) ON DELETE CASCADE,
            document_ids bigint[] NOT NULL DEFAULT '{}'
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX contribution_draft_owner ON contribution_collections(user_id)
        WHERE interview_id IS NULL
    """)
    op.execute("CREATE INDEX contribution_source_ids "
               "ON contribution_collections USING gin(document_ids)")
    # Older interviews have no upload history linking individual batches. Only infer
    # supporting files for an unambiguous, single interview on the employee profile.
    op.execute("""
        INSERT INTO contribution_collections (id, user_id, interview_id, document_ids)
        SELECT i.interview_id, i.user_id, i.interview_id, ARRAY(
            SELECT d.id FROM documents d WHERE d.employee_id = i.employee_id
            AND d.uploaded_by = i.user_id AND d.source_system = 'upload'
            AND NOT EXISTS (SELECT 1 FROM interviews other
                WHERE other.employee_id = i.employee_id AND other.interview_id <> i.interview_id)
            ORDER BY d.id
        ) FROM interviews i
    """)


def downgrade() -> None:
    op.drop_table("contribution_collections")
