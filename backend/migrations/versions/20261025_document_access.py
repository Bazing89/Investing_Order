"""Create read grants when the employee ingestion schema is installed."""

from alembic import op

revision = "20261025_access"
down_revision = "20261025_workspace"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema='public' AND table_name='documents' AND column_name='id') THEN
            CREATE TABLE IF NOT EXISTS public.document_access (
                document_id bigint NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
                user_id uuid NOT NULL,
                PRIMARY KEY (document_id, user_id)
            );

-- Earlier individual imports used placeholder embeddings. Require reingestion.
UPDATE chunks c SET embedding = NULL
FROM sections s, documents d
WHERE c.section_id = s.id AND s.document_id = d.id
  AND d.source_system = 'local import' AND d.embedding_model IS NULL;
UPDATE documents SET status = 'cleaned', indexed_at = NULL,
    error = 'Reupload required: previous import used placeholder embeddings'
WHERE source_system = 'local import' AND embedding_model IS NULL AND status = 'indexed';
        END IF;
    END $$""")


def downgrade():
    op.execute("DROP TABLE IF EXISTS public.document_access")
