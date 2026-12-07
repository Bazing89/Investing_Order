-- Retrieval experiment schema (S2-15 to S2-17), in its own retrieval_lab database.
-- Separate from the app's database (backend/migrations). Safe to run more than once.
CREATE EXTENSION IF NOT EXISTS vector;

-- documents, parents and chunks are rebuilt on every indexing run.
CREATE TABLE IF NOT EXISTS documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    persona text NOT NULL,
    path text NOT NULL,  -- relative to the persona folder
    doc_type text NOT NULL,
    title text NOT NULL,
    UNIQUE (persona, path)
);

CREATE TABLE IF NOT EXISTS parents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id bigint NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    ordinal integer NOT NULL,  -- position in the document
    section text NOT NULL,  -- heading path, '' for the part before any heading
    text text NOT NULL,  -- what the LLM receives and citations point to
    UNIQUE (document_id, ordinal)
);

CREATE TABLE IF NOT EXISTS chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_id bigint NOT NULL REFERENCES parents (id) ON DELETE CASCADE,
    persona text NOT NULL,  -- copied from documents so every search can filter on it directly
    ordinal integer NOT NULL,  -- position in the parent
    header text NOT NULL,  -- [Persona | Document | Section]
    text text NOT NULL,
    plain_hash text NOT NULL,  -- sha256 of text: what the baseline embeds
    header_hash text NOT NULL,  -- sha256 of header + text: what the prototype embeds
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', header || ' ' || text)) STORED,
    UNIQUE (parent_id, ordinal)
);

CREATE INDEX IF NOT EXISTS chunks_persona_idx ON chunks (persona);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);  -- keyword search

-- Kept across runs: each text is embedded once per task type and model.
CREATE TABLE IF NOT EXISTS embeddings (
    text_hash text NOT NULL,
    task_type text NOT NULL,  -- RETRIEVAL_DOCUMENT or RETRIEVAL_QUERY
    model text NOT NULL,
    dim integer NOT NULL,
    embedding vector NOT NULL,  -- no fixed size and no vector index this sprint
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (text_hash, task_type, model, dim)
);
