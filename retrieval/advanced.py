import argparse
import time
from dataclasses import dataclass

import psycopg
from pgvector import Vector
from psycopg import sql
from psycopg.rows import dict_row

from baseline import (
    DOCUMENT_TASK,
    HASH_COLUMNS,
    Result,
    hash_column,
    print_results,
    question_vector,
)
from config import get_settings
from db import connect
from embeddings import Embedder

CANDIDATES = 50
RRF_K = 60
OR_QUERY = sql.SQL("replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery")


@dataclass(frozen=True)
class Candidate:
    chunk_id: int  # only valid within this run; never stored in results
    parent_id: int
    vector_rank: int | None  # None: not in the vector list
    keyword_rank: int | None  # None: not in the keyword list
    rrf: float


def vector_ranking(
    conn: psycopg.Connection, vector: Vector, persona: str, variant: str
) -> list[tuple[int, int]]:
    """(chunk id, parent id) of the persona's closest chunks, best first."""
    settings = get_settings()
    query = sql.SQL(
        """SELECT c.id, c.parent_id FROM chunks c
           JOIN embeddings e ON e.text_hash = c.{hash_column}
               AND e.task_type = %(task)s AND e.model = %(model)s AND e.dim = %(dim)s
           WHERE c.persona = %(persona)s
           ORDER BY e.embedding <=> %(q)s
           LIMIT %(n)s"""
    ).format(hash_column=hash_column(variant))
    params = {
        "q": vector,
        "task": DOCUMENT_TASK,
        "model": settings.embed_model,
        "dim": settings.embed_dim,
        "persona": persona,
        "n": CANDIDATES,
    }
    return conn.execute(query, params).fetchall()


def keyword_ranking(conn: psycopg.Connection, question: str, persona: str) -> list[tuple[int, int]]:
    """(chunk id, parent id) of the persona's chunks that share words with the question,
    most matching first."""
    query = sql.SQL(
        """SELECT id, parent_id FROM chunks
           WHERE persona = %(persona)s AND tsv @@ {or_query}
           ORDER BY ts_rank(tsv, {or_query}) DESC, id
           LIMIT %(n)s"""
    ).format(or_query=OR_QUERY)
    params = {"question": question, "persona": persona, "n": CANDIDATES}
    return conn.execute(query, params).fetchall()


def fuse(
    vector_rows: list[tuple[int, int]], keyword_rows: list[tuple[int, int]]
) -> list[Candidate]:
    """Reciprocal rank fusion: each list adds 1 / (RRF_K + rank) for every chunk it contains."""
    vector_ranks = {chunk_id: rank for rank, (chunk_id, _) in enumerate(vector_rows, 1)}
    keyword_ranks = {chunk_id: rank for rank, (chunk_id, _) in enumerate(keyword_rows, 1)}
    parent_of = dict(vector_rows) | dict(keyword_rows)  # chunk id -> parent id, both lists
    candidates = []
    for chunk_id, parent_id in parent_of.items():
        v, k = vector_ranks.get(chunk_id), keyword_ranks.get(chunk_id)
        rrf = sum(1 / (RRF_K + rank) for rank in (v, k) if rank is not None)
        candidates.append(Candidate(chunk_id, parent_id, v, k, rrf))
    return sorted(candidates, key=lambda c: c.rrf, reverse=True)


def best_per_parent(candidates: list[Candidate], top_k: int) -> list[Candidate]:
    """Keep the highest-ranked chunk of each parent, up to top_k parents."""
    seen, chosen = set(), []
    for candidate in candidates:
        if candidate.parent_id not in seen:
            seen.add(candidate.parent_id)
            chosen.append(candidate)
        if len(chosen) == top_k:
            break
    return chosen


def load_results(
    conn: psycopg.Connection, chosen: list[Candidate], vector: Vector, variant: str
) -> list[Result]:
    """Turn chosen candidates into Results. score is still the cosine similarity, so the same
    cutoff applies as for the baseline; the order comes from the fusion."""
    settings = get_settings()
    query = sql.SQL(
        """SELECT c.id AS chunk_id, 1 - (e.embedding <=> %(q)s) AS score, d.persona, d.path,
                  p.ordinal AS parent_ordinal, p.section, c.ordinal AS chunk_ordinal,
                  c.text, p.text AS parent_text
           FROM chunks c
           JOIN embeddings e ON e.text_hash = c.{hash_column}
               AND e.task_type = %(task)s AND e.model = %(model)s AND e.dim = %(dim)s
           JOIN parents p ON p.id = c.parent_id
           JOIN documents d ON d.id = p.document_id
           WHERE c.id = ANY(%(ids)s)"""
    ).format(hash_column=hash_column(variant))
    params = {
        "q": vector,
        "task": DOCUMENT_TASK,
        "model": settings.embed_model,
        "dim": settings.embed_dim,
        "ids": [c.chunk_id for c in chosen],
    }
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(query, params).fetchall()
    by_id = {row.pop("chunk_id"): row for row in rows}
    return [Result(rank=i, **by_id[c.chunk_id]) for i, c in enumerate(chosen, 1)]


def hybrid_search(
    conn: psycopg.Connection,
    vector: Vector,
    question: str,
    persona: str,
    top_k: int,
    variant: str = "plain",
) -> tuple[list[Result], list[Candidate]]:
    """Results in the baseline's format, plus the candidates that explain each rank."""
    vector_rows = vector_ranking(conn, vector, persona, variant)
    if not vector_rows:  # no embeddings for this persona and variant yet
        return [], []
    chosen = best_per_parent(fuse(vector_rows, keyword_ranking(conn, question, persona)), top_k)
    return load_results(conn, chosen, vector, variant), chosen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--persona", required=True)
    parser.add_argument("--top-k", type=int, default=get_settings().top_k)
    parser.add_argument(
        "--variant",
        choices=list(HASH_COLUMNS),
        default="plain",
        help="which chunk embeddings the vector side searches (default: plain)",
    )
    args = parser.parse_args()

    with connect() as conn:
        began = time.perf_counter()
        vector = question_vector(conn, Embedder(), args.question)
        embedded = time.perf_counter()
        results, chosen = hybrid_search(
            conn, vector, args.question, args.persona, args.top_k, args.variant
        )
        searched = time.perf_counter()
    if not results:
        print(
            f"No {args.variant} embeddings for {args.persona}. Run: uv run python index.py"
            f" --persona {args.persona} --variant {args.variant}"
        )
        return
    print_results(results)
    print("\nwhy each result ranked where it did:")
    for r, c in zip(results, chosen, strict=True):
        found = [
            f"{name} #{rank}"
            for name, rank in (("vector", c.vector_rank), ("keyword", c.keyword_rank))
            if rank
        ]
        print(f"  {r.rank}. {' + '.join(found):24} fused {c.rrf:.4f}")
    print(
        f"\nquestion embedding {1000 * (embedded - began):.0f} ms,"
        f" search {1000 * (searched - embedded):.0f} ms"
    )


if __name__ == "__main__":
    main()
