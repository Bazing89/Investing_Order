"""ingestion persistence: pgvector at 1536 dims, ingestion job history, processing failures

Revision ID: 20261105_ingestion
Revises: 20261103_chat_storage
"""

from alembic import op

revision = "20261105_ingestion"
down_revision = "20261103_chat_storage"
branch_labels = None
depends_on = None

# embedding size agreed with Geetha, matches gemini-embedding-001 in retrieval/.env.example
EMBED_DIM = 1536

# same as the view in sql/0002_ingestion_schema.sql, it has to be dropped and rebuilt
# because postgres won't change the type of a column a view depends on
SEARCHABLE_CHUNKS_VIEW = """
    CREATE VIEW public.searchable_chunks AS
    SELECT c.id AS chunk_id, c.section_id, s.document_id, d.employee_id,
           c.context_header, c.content AS chunk_content, c.embedding, c.tsv,
           c.page_start AS chunk_page_start, c.page_end AS chunk_page_end,
           s.heading, s.content AS section_content,
           s.page_start AS section_page_start, s.page_end AS section_page_end,
           d.title, d.project_no, d.raw_path, d.confidentiality,
           e.full_name, e.discipline
    FROM public.chunks AS c
    JOIN public.sections AS s ON s.id = c.section_id
    JOIN public.documents AS d ON d.id = s.document_id
    JOIN public.employees AS e ON e.id = d.employee_id
    WHERE d.status = 'indexed'"""


def upgrade() -> None:
    # --- pgvector: fixed dimension + HNSW index ---
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # vectors of any other size can't be cast, clear them and send their documents back
    # to be re-embedded (same approach as 20261025_access used for placeholder embeddings)
    op.execute(f"""
        UPDATE public.documents d SET status = 'cleaned', indexed_at = NULL,
            error = 'Reindex required: embeddings must be {EMBED_DIM} dimensions'
        WHERE d.status = 'indexed' AND EXISTS (
            SELECT 1 FROM public.chunks c JOIN public.sections s ON s.id = c.section_id
            WHERE s.document_id = d.id AND c.embedding IS NOT NULL
              AND vector_dims(c.embedding) <> {EMBED_DIM})""")
    op.execute(
        f"UPDATE public.chunks SET embedding = NULL "
        f"WHERE embedding IS NOT NULL AND vector_dims(embedding) <> {EMBED_DIM}"
    )

    op.execute("DROP VIEW IF EXISTS public.searchable_chunks")
    op.execute(
        f"ALTER TABLE public.chunks ALTER COLUMN embedding TYPE vector({EMBED_DIM}) "
        f"USING embedding::vector({EMBED_DIM})"
    )
    op.execute(SEARCHABLE_CHUNKS_VIEW)
    # cosine, retrieval orders by embedding <=> query
    op.execute(
        "CREATE INDEX chunks_embedding_hnsw_idx ON public.chunks "
        "USING hnsw (embedding vector_cosine_ops)"
    )

    # --- ingestion jobs: one row per processing run of a document ---
    op.execute("""
        CREATE TABLE public.ingestion_jobs (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            document_id bigint NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
            -- pipeline step this run covers, e.g. extract, clean, enrich, embed
            step text NOT NULL CHECK (btrim(step) <> ''),
            status text NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
            attempt integer NOT NULL DEFAULT 1 CHECK (attempt >= 1),
            pipeline_version text,
            embedding_model text,
            created_at timestamptz NOT NULL DEFAULT now(),
            started_at timestamptz,
            finished_at timestamptz,
            CONSTRAINT ingestion_jobs_times_ordered CHECK (
                finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at
            ),
            UNIQUE (document_id, step, attempt)
        )""")
    op.execute(
        "CREATE INDEX ingestion_jobs_document_idx "
        "ON public.ingestion_jobs (document_id, created_at DESC)"
    )
    # a document can't have two live runs of the same step at once
    op.execute(
        "CREATE UNIQUE INDEX ingestion_jobs_one_active_idx ON public.ingestion_jobs "
        "(document_id, step) WHERE status IN ('queued', 'running')"
    )
    # lets a worker find waiting / stuck jobs without scanning finished ones
    op.execute(
        "CREATE INDEX ingestion_jobs_active_idx ON public.ingestion_jobs (status, created_at) "
        "WHERE status IN ('queued', 'running')"
    )

    # --- processing failures: kept as history, documents.error only holds the latest ---
    op.execute("""
        CREATE TABLE public.ingestion_failures (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            -- null when the failure happened outside a job (e.g. during upload)
            job_id bigint REFERENCES public.ingestion_jobs(id) ON DELETE CASCADE,
            document_id bigint NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
            step text NOT NULL CHECK (btrim(step) <> ''),
            error text NOT NULL CHECK (btrim(error) <> ''),
            -- exception type, traceback, page number, anything useful for debugging
            details jsonb NOT NULL DEFAULT '{}',
            created_at timestamptz NOT NULL DEFAULT now()
        )""")
    op.execute(
        "CREATE INDEX ingestion_failures_document_idx "
        "ON public.ingestion_failures (document_id, created_at DESC)"
    )
    op.execute("CREATE INDEX ingestion_failures_job_idx ON public.ingestion_failures (job_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.ingestion_failures")
    op.execute("DROP TABLE IF EXISTS public.ingestion_jobs")
    op.execute("DROP INDEX IF EXISTS public.chunks_embedding_hnsw_idx")
    op.execute("DROP VIEW IF EXISTS public.searchable_chunks")
    op.execute("ALTER TABLE public.chunks ALTER COLUMN embedding TYPE vector")
    op.execute(SEARCHABLE_CHUNKS_VIEW)
