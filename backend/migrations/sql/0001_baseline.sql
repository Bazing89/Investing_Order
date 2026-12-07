-- Extensions
create extension if not exists vector;

CREATE SCHEMA IF NOT EXISTS workspace;

-- USERS
create table if not exists public.users (
  user_id         uuid primary key default gen_random_uuid(),
  email           text not null unique,
  name            text,
  hashed_password text not null,
  consent         boolean not null default false,
  discipline      text,
  role            text,
  date_created    timestamptz not null default now()
);

-- DOCUMENTS
create table workspace.documents (
  doc_id       uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.users(user_id) on delete cascade,
  title        text not null,
  project_no   integer,
  type         text,
  privacy      text not null default 'private'
               check (privacy in ('private', 'public')),
  storage_url  text,
  status       text not null default 'pending',
  date_created timestamptz not null default now()
);

-- SECTIONS
create table workspace.sections (
  section_id uuid primary key default gen_random_uuid(),
  doc_id     uuid not null references workspace.documents(doc_id) on delete cascade,
  heading    text,
  pages      integer,
  content    text
);

-- CHUNKS
create table workspace.chunks (
  chunk_id       uuid primary key default gen_random_uuid(),
  section_id     uuid not null references workspace.sections(section_id) on delete cascade,
  user_id        uuid not null references public.users(user_id) on delete cascade,
  context_header text,
  content        text not null,
  embedding      vector(1536),  -- match your embedding model's dimension
  tsv            tsvector generated always as (
                   to_tsvector('english', coalesce(context_header, '') || ' ' || content)
                 ) stored
);

-- INDEXES
create index on workspace.documents (user_id);
create index on workspace.sections  (doc_id);
create index on workspace.chunks    (section_id);
create index on workspace.chunks    (user_id);
create index on workspace.chunks using gin (tsv);
create index on workspace.chunks using hnsw (embedding vector_cosine_ops);