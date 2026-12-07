"""S2-15 baseline: vector-only search over one persona's plain chunk embeddings."""

import argparse
import time
from dataclasses import dataclass

import psycopg
from pgvector import Vector
from psycopg import sql
from psycopg.rows import dict_row

from config import get_settings
from db import connect, save_embeddings, text_hash
from embeddings import Embedder

QUERY_TASK = "RETRIEVAL_QUERY"
DOCUMENT_TASK = "RETRIEVAL_DOCUMENT"
HASH_COLUMNS = {"plain": "plain_hash", "header": "header_hash"}


@dataclass(frozen=True)
class Result:
    """One retrieved chunk. The advanced prototype returns the same fields."""

    rank: int
    score: float  # cosine similarity, 1 - cosine distance
    persona: str
    path: str  # source file, relative to the persona folder
    parent_ordinal: int  # position of the parent within the document
    section: str
    chunk_ordinal: int  # position within the parent
    text: str  # the chunk that matched
    parent_text: str  # what the LLM would receive


def question_vector(conn: psycopg.Connection, embedder: Embedder, question: str) -> Vector:
    """Embed a question, reusing a stored vector if the same question was asked before."""
    settings = get_settings()
    key = (text_hash(question), QUERY_TASK, settings.embed_model, settings.embed_dim)
    row = conn.execute(
        "SELECT embedding FROM embeddings"
        " WHERE text_hash = %s AND task_type = %s AND model = %s AND dim = %s",
        key,
    ).fetchone()
    if row:
        return row[0]
    values = embedder.embed_query(question)
    save_embeddings(conn, [key[0]], [values], *key[1:])
    return Vector(values)  # a plain list would be sent as an array, not a vector


def hash_column(variant: str) -> sql.Identifier:
    """The chunks column to join embeddings on: plain for the baseline, header for the
    prototype. sql.Identifier quotes it safely, unlike pasting it into the query text."""
    if variant not in HASH_COLUMNS:
        raise ValueError(f"Unknown variant: {variant}")
    return sql.Identifier(HASH_COLUMNS[variant])


def vector_search(
    conn: psycopg.Connection, vector: Vector, persona: str, top_k: int, variant: str = "plain"
) -> list[Result]:
    """The persona's top_k chunks by cosine similarity."""
    settings = get_settings()
    query = sql.SQL(
        """SELECT 1 - (e.embedding <=> %(q)s) AS score, d.persona, d.path,
                  p.ordinal AS parent_ordinal, p.section, c.ordinal AS chunk_ordinal,
                  c.text, p.text AS parent_text
           FROM chunks c
           JOIN embeddings e ON e.text_hash = c.{hash_column}
               AND e.task_type = %(task)s AND e.model = %(model)s AND e.dim = %(dim)s
           JOIN parents p ON p.id = c.parent_id
           JOIN documents d ON d.id = p.document_id
           WHERE c.persona = %(persona)s
           ORDER BY e.embedding <=> %(q)s
           LIMIT %(k)s"""
    ).format(hash_column=hash_column(variant))
    params = {
        "q": vector,
        "task": DOCUMENT_TASK,
        "model": settings.embed_model,
        "dim": settings.embed_dim,
        "persona": persona,
        "k": top_k,
    }
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(query, params).fetchall()
    return [Result(rank=i, **row) for i, row in enumerate(rows, 1)]


def print_results(results: list[Result]) -> None:
    for r in results:
        source = f"{r.persona}/{r.path}" + (f" > {r.section}" if r.section else "")
        position = f"part {r.parent_ordinal}, chunk {r.chunk_ordinal}"
        print(f"\n{r.rank}. {r.score:.4f}  {source}  ({position})")
        print("   " + " ".join(r.text.split())[:300])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--persona", required=True)
    parser.add_argument("--top-k", type=int, default=get_settings().top_k)
    args = parser.parse_args()

    with connect() as conn:
        began = time.perf_counter()
        vector = question_vector(conn, Embedder(), args.question)
        embedded = time.perf_counter()
        results = vector_search(conn, vector, args.persona, args.top_k)
        searched = time.perf_counter()
    if not results:
        print(
            f"No embedded chunks for {args.persona} with {get_settings().embed_model}."
            f" Run: uv run python index.py --persona {args.persona}"
        )
        return
    print_results(results)
    print(
        f"\nquestion embedding {1000 * (embedded - began):.0f} ms,"
        f" search {1000 * (searched - embedded):.0f} ms"
    )


if __name__ == "__main__":
    main()
