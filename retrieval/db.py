"""Database access for the retrieval experiments: schema, chunk rebuilds and stored embeddings."""

import hashlib
from pathlib import Path

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from chunking import Chunk
from config import get_settings

SCHEMA = (Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8")


def connect() -> psycopg.Connection:
    """Open a connection and make sure the tables exist. Each statement commits on its own
    unless it runs inside `with conn.transaction():`."""
    conn = psycopg.connect(get_settings().database_url, autocommit=True)
    conn.execute(SCHEMA)  # creates the vector type, which register_vector needs
    register_vector(conn)
    return conn


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def embedded_text(chunk: Chunk, variant: str) -> str:
    """The exact text sent to the embedding model: 'plain' for the baseline, 'header' for the
    prototype. Hashes and embeddings must both come from this function."""
    if variant == "plain":
        return chunk.text
    if variant == "header":
        return f"{chunk.header}\n\n{chunk.text}"
    raise ValueError(f"Unknown variant: {variant}")


def rebuild(conn: psycopg.Connection, chunks: list[Chunk]) -> None:
    """Replace documents, parents and chunks with this run's chunks, in one transaction.
    The embeddings table is not touched."""
    document_ids: dict[tuple[str, str], int] = {}
    parent_ids: dict[object, int] = {}
    with conn.transaction():
        conn.execute("TRUNCATE documents RESTART IDENTITY CASCADE")
        for chunk in chunks:
            parent = chunk.parent
            key = (parent.persona, parent.path)
            if key not in document_ids:
                document_ids[key] = conn.execute(
                    "INSERT INTO documents (persona, path, doc_type, title)"
                    " VALUES (%s, %s, %s, %s) RETURNING id",
                    (parent.persona, parent.path, parent.doc_type, parent.title),
                ).fetchone()[0]
            if parent not in parent_ids:
                parent_ids[parent] = conn.execute(
                    "INSERT INTO parents (document_id, ordinal, section, text)"
                    " VALUES (%s, %s, %s, %s) RETURNING id",
                    (document_ids[key], parent.ordinal, parent.section, parent.text),
                ).fetchone()[0]
            conn.execute(
                "INSERT INTO chunks"
                " (parent_id, persona, ordinal, header, text, plain_hash, header_hash)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    parent_ids[parent],
                    parent.persona,
                    chunk.ordinal,
                    chunk.header,
                    chunk.text,
                    text_hash(embedded_text(chunk, "plain")),
                    text_hash(embedded_text(chunk, "header")),
                ),
            )


def missing_hashes(
    conn: psycopg.Connection, hashes: list[str], task_type: str, model: str, dim: int
) -> set[str]:
    """The hashes that have no stored vector yet for this task type, model and size."""
    found = conn.execute(
        "SELECT text_hash FROM embeddings"
        " WHERE text_hash = ANY(%s) AND task_type = %s AND model = %s AND dim = %s",
        (list(hashes), task_type, model, dim),
    ).fetchall()
    return set(hashes) - {row[0] for row in found}


def save_embeddings(
    conn: psycopg.Connection,
    hashes: list[str],
    vectors: list[list[float]],
    task_type: str,
    model: str,
    dim: int,
) -> None:
    """Store vectors in one transaction. A vector that already exists is left as it is."""
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO embeddings (text_hash, task_type, model, dim, embedding)"
            " VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            [(h, task_type, model, dim, Vector(v)) for h, v in zip(hashes, vectors, strict=True)],
        )


if __name__ == "__main__":
    with connect() as conn:
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM documents), (SELECT count(*) FROM parents),"
            " (SELECT count(*) FROM chunks), (SELECT count(*) FROM embeddings)"
        ).fetchone()
    print("documents {}, parents {}, chunks {}, embeddings {}".format(*counts))
