-- ingestion tables (copied from database/init/001_schema.sql so alembic can build them).
-- only runs on databases that do not have them yet, see 20261030_ingestion_schema.py
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE employees (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name text NOT NULL CHECK (btrim(full_name) <> ''),
    discipline text,
    discipline_status text CHECK (discipline_status IN ('pending','processing','complete','not_found','failed')),
    discipline_error text,
    discipline_model text,
    discipline_source_sha text,
    folder_name text,
    title text,
    office text,
    consent boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE FUNCTION enforce_employee_consent()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.consent := true;
    RETURN NEW;
END;
$$;

CREATE TRIGGER employees_consent_always_true
BEFORE INSERT OR UPDATE ON employees
FOR EACH ROW EXECUTE FUNCTION enforce_employee_consent();

CREATE TABLE documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id bigint NOT NULL REFERENCES employees(id),
    filename text NOT NULL CHECK (btrim(filename) <> ''),
    title text NOT NULL CHECK (btrim(title) <> ''),
    project_no text,
    sha256 char(64),
    source_path text,
    silver_uri text,
    doc_type text,
    doc_date date,
    searchable boolean NOT NULL DEFAULT true,
    fields jsonb NOT NULL DEFAULT '{}',
    metadata jsonb NOT NULL DEFAULT '{}',
    embedding_model text,
    pipeline_version text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    source_system text,
    raw_path text NOT NULL CHECK (btrim(raw_path) <> ''),
    confidentiality text NOT NULL DEFAULT 'internal',
    status text NOT NULL DEFAULT 'uploaded'
        CHECK (status IN ('uploaded','registered','on_hold','excluded','processing','cleaned','enriched','indexed','failed')),
    uploaded_at timestamptz NOT NULL DEFAULT now(),
    indexed_at timestamptz,
    error text
);

CREATE INDEX documents_employee_id_idx ON documents(employee_id);
CREATE INDEX documents_project_no_idx ON documents(project_no);

CREATE TABLE sections (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id bigint NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    heading text NOT NULL CHECK (btrim(heading) <> ''),
    page_start integer CHECK (page_start > 0),
    page_end integer CHECK (page_end > 0),
    content text NOT NULL CHECK (btrim(content) <> ''),
    CONSTRAINT sections_pages_ordered CHECK (
        (page_start IS NULL AND page_end IS NULL)
        OR (page_start IS NOT NULL AND page_end IS NOT NULL AND page_end >= page_start)
    ),
    UNIQUE (document_id, ordinal)
);

CREATE INDEX sections_document_id_idx ON sections(document_id);

CREATE TABLE chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    section_id bigint NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    page_start integer CHECK (page_start > 0),
    page_end integer CHECK (page_end > 0),
    context_header text NOT NULL CHECK (btrim(context_header) <> ''),
    content text NOT NULL CHECK (btrim(content) <> ''),
    embedding vector,
    tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('english'::regconfig, context_header || ' ' || content)
    ) STORED,
    CONSTRAINT chunks_pages_ordered CHECK (
        (page_start IS NULL AND page_end IS NULL)
        OR (page_start IS NOT NULL AND page_end IS NOT NULL AND page_end >= page_start)
    ),
    UNIQUE (section_id, ordinal)
);

CREATE INDEX chunks_section_id_idx ON chunks(section_id);
CREATE INDEX chunks_tsv_idx ON chunks USING gin(tsv);

-- Only indexed sample documents appear in this view. Application
-- authorization for confidentiality levels still needs a policy decision.
CREATE VIEW searchable_chunks AS
SELECT c.id AS chunk_id, c.section_id, s.document_id, d.employee_id,
       c.context_header, c.content AS chunk_content, c.embedding, c.tsv,
       c.page_start AS chunk_page_start, c.page_end AS chunk_page_end,
       s.heading, s.content AS section_content,
       s.page_start AS section_page_start, s.page_end AS section_page_end,
       d.title, d.project_no, d.raw_path, d.confidentiality,
       e.full_name, e.discipline
FROM chunks AS c
JOIN sections AS s ON s.id = c.section_id
JOIN documents AS d ON d.id = s.document_id
JOIN employees AS e ON e.id = d.employee_id
WHERE d.status = 'indexed';

CREATE UNIQUE INDEX employees_folder_name_idx ON employees(folder_name) WHERE folder_name IS NOT NULL;
CREATE UNIQUE INDEX documents_employee_sha_idx ON documents(employee_id,sha256) WHERE sha256 IS NOT NULL;
CREATE INDEX documents_type_status_idx ON documents(employee_id,doc_type,status);
-- Explicit read grants. Employee/project filters cannot substitute for these grants.
-- Accounts and roles are managed in public.users by the backend auth schema.
CREATE TABLE IF NOT EXISTS document_access (
    document_id bigint NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id uuid NOT NULL,
    PRIMARY KEY (document_id, user_id)
);
