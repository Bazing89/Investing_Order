import argparse
import csv
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

import psycopg
from pgvector import Vector

from advanced import Candidate, hybrid_search, keyword_ranking, load_results
from baseline import QUERY_TASK, Result, question_vector, vector_search
from config import get_settings
from db import connect, missing_hashes, save_embeddings, text_hash
from embeddings import Embedder
from load import load_persona

RESULTS_DIR = Path(__file__).resolve().parent / "results"
GROUPS = ("answerable", "edge", "decline", "off_topic")

OFF_TOPIC = [
    "How do I reset my iPhone to factory settings?",
    "What is the capital of Australia?",
    "Can you recommend a good sci-fi novel?",
    "How do I train for a half marathon?",
    "What's the best way to learn Spanish quickly?",
    "Explain how a blockchain works.",
    "How do I fix a leaking kitchen faucet?",
]


@dataclass(frozen=True)
class TestQuestion:
    qid: str  # Q1-Q25 answerable, D1-D22 decline, E1-E8 edge, O1-O10 off-topic
    group: str  # answerable, decline, edge or off_topic
    text: str
    sources: tuple[str, ...] = ()  # expected files (answerable questions only)


def resolve(ref: str, paths: list[str]) -> list[str]:
    """Indexed files matching a guide reference such as 'QA_04', 'Email_16' or a full path."""
    key = ref.strip().removesuffix(".md").lower()
    return [p for p in paths if key in p.lower()]


def parse_guide(persona: str) -> tuple[list[TestQuestion], list[str]]:
    """Test questions from the persona's evaluation guide, plus warnings for unresolved sources."""
    settings = get_settings()
    guides = sorted((settings.data_dir / persona / "06_Evaluation").glob("*.md"))
    if len(guides) != 1:
        raise ValueError(f"{persona}: expected one evaluation guide, found {len(guides)}")
    text = guides[0].read_text(encoding="utf-8")
    paths = [f.path for f in load_persona(settings.data_dir / persona, settings.exclude_patterns)]
    questions, warnings = [], []

    for block in re.split(r"(?m)^(?=### Q\d+\.)", text)[1:]:
        head = re.match(r'### (Q\d+)\.\s*"(.+?)"\s*$', block, re.MULTILINE)
        found = re.search(r"\*\*Sources:\*\*(.+)", block)
        if not head or not found:
            warnings.append(f"skipped a block starting {block[:40]!r}")
            continue
        sources: set[str] = set()
        for ref in re.findall(r"`([^`]+)`", found[1]):
            matches = resolve(ref, paths)
            if not matches:
                warnings.append(f"{head[1]}: source {ref!r} matches no indexed file")
            sources.update(matches)
        questions.append(TestQuestion(head[1], "answerable", head[2], tuple(sorted(sources))))

    for qid, prompt in re.findall(r'^\|\s*\*\*(D\d+)\*\*\s*\|\s*"(.+?)"\s*\|', text, re.MULTILINE):
        first, alternative, _ = prompt.partition("? / ")  # "Question one? / Question two?"
        questions.append(TestQuestion(qid, "decline", first + "?" if alternative else prompt))

    edge = text.split("### 5.C", 1)[-1].split("\n---", 1)[0] if "### 5.C" in text else ""
    for i, prompt in enumerate(re.findall(r'^- "(.+?)"\s*→', edge, re.MULTILINE), 1):
        questions.append(TestQuestion(f"E{i}", "edge", prompt))

    questions += [TestQuestion(f"O{i}", "off_topic", q) for i, q in enumerate(OFF_TOPIC, 1)]
    return questions, warnings


def run_keyword(
    conn: psycopg.Connection, vector: Vector, question: str, persona: str, top_k: int
) -> list[Result]:
    """Keyword ranking alone, in the shared Result format."""
    rows = keyword_ranking(conn, question, persona)[:top_k]
    chosen = [Candidate(c, p, None, rank, 0.0) for rank, (c, p) in enumerate(rows, 1)]
    return load_results(conn, chosen, vector, "plain")


def run_vector(
    conn: psycopg.Connection, vector: Vector, question: str, persona: str, top_k: int
) -> list[Result]:
    """The baseline for S2-15."""
    return vector_search(conn, vector, persona, top_k)


def run_hybrid(
    conn: psycopg.Connection, vector: Vector, question: str, persona: str, top_k: int
) -> list[Result]:
    """Hybrid search and parent context, on plain vectors."""
    return hybrid_search(conn, vector, question, persona, top_k, "plain")[0]


def run_prototype(
    conn: psycopg.Connection, vector: Vector, question: str, persona: str, top_k: int
) -> list[Result]:
    """hybrid search an parent context, on header vectors."""
    return hybrid_search(conn, vector, question, persona, top_k, "header")[0]


METHODS = {
    "keyword": run_keyword,
    "vector": run_vector,
    "hybrid": run_hybrid,
    "prototype": run_prototype,
}


def embed_new_questions(
    conn: psycopg.Connection, embedder: Embedder, questions: list[TestQuestion]
) -> None:
    """Embed every question without a stored vector, in batches, and save them."""
    settings = get_settings()
    model, dim = settings.embed_model, settings.embed_dim
    by_hash = {text_hash(q.text): q.text for q in questions}
    missing = missing_hashes(conn, list(by_hash), QUERY_TASK, model, dim)
    todo = [h for h in by_hash if h in missing]
    if todo:
        print(f"Embedding {len(todo)} new questions...")
        vectors = embedder.embed_queries([by_hash[h] for h in todo])
        save_embeddings(conn, todo, vectors, QUERY_TASK, model, dim)


def position(r: Result) -> str:
    return f"{r.path}#{r.parent_ordinal}.{r.chunk_ordinal}"


def summarize(rows: list[dict], methods: list[str], top_k: int) -> list[str]:
    lines = []
    answerable = [r for r in rows if r["group"] == "answerable"]
    count = len({r["qid"] for r in answerable})
    lines.append(f"Retrieval on {count} answerable questions (top {top_k}):")
    hit_k = f"hit@{top_k}"
    lines.append(f"{'method':10} {'hit@1':>6} {hit_k:>6} {'MRR':>6} {'sources':>8} {'avg ms':>7}")
    for m in methods:
        mine = [r for r in answerable if r["method"] == m]
        ranks = [r["first_hit_rank"] for r in mine]
        hit1 = sum(rank == 1 for rank in ranks) / len(mine)
        hitk = sum(rank is not None for rank in ranks) / len(mine)
        mrr = sum(1 / rank for rank in ranks if rank) / len(mine)
        found = sum(r["sources_found"] for r in mine) / sum(r["sources_total"] for r in mine)
        ms = statistics.mean(r["ms"] for r in rows if r["method"] == m)
        lines.append(f"{m:10} {hit1:6.2f} {hitk:6.2f} {mrr:6.2f} {found:8.2f} {ms:7.1f}")
    lines.append("(sources = share of all expected source files found in the top results)")

    lines.append(f"\nMissed (no expected source in the top {top_k}):")
    for m in methods:
        missed = [r["qid"] for r in answerable if r["method"] == m and r["first_hit_rank"] is None]
        lines.append(f"  {m:10} {', '.join(missed) or 'none'}")

    lines.append("\nTop cosine score per question (cutoff preview):")
    lines.append(f"{'method':10} {'group':11} {'n':>3} {'min':>6} {'median':>7} {'max':>6}")
    for m in methods:
        mine = [r for r in rows if r["method"] == m]
        for group in GROUPS:
            scores = [r["top_score"] for r in mine if r["group"] == group]
            scores = [s for s in scores if s is not None]
            if scores:
                lines.append(
                    f"{m:10} {group:11} {len(scores):3} {min(scores):6.3f}"
                    f" {statistics.median(scores):7.3f} {max(scores):6.3f}"
                )
        # a question with no results counts as score 0, i.e. refused
        keep = [r["top_score"] or 0 for r in mine if r["group"] != "off_topic"]
        refuse = [r["top_score"] or 0 for r in mine if r["group"] == "off_topic"]
        if refuse and keep and max(refuse) < min(keep):
            lines.append(
                f"{m:10} any cutoff above {max(refuse):.3f} and up to {min(keep):.3f} keeps every"
                " on-topic question and refuses every off-topic one"
            )
        elif refuse and keep:
            lines.append(f"{m:10} no single cutoff separates on-topic from off-topic questions")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--persona", required=True)
    parser.add_argument("--top-k", type=int, default=get_settings().top_k)
    parser.add_argument("--methods", nargs="+", choices=list(METHODS), default=list(METHODS))
    args = parser.parse_args()

    questions, warnings = parse_guide(args.persona)
    for warning in warnings:
        print("warning:", warning)
    print(f"{args.persona}:", {g: sum(q.group == g for q in questions) for g in GROUPS})

    rows = []
    embedder = Embedder()
    with connect() as conn:
        embed_new_questions(conn, embedder, questions)
        for method in args.methods:
            for q in questions:
                vector = question_vector(conn, embedder, q.text)  # stored, so no API call
                began = time.perf_counter()
                results = METHODS[method](conn, vector, q.text, args.persona, args.top_k)
                ms = 1000 * (time.perf_counter() - began)
                if not results and q.group != "off_topic" and method != "keyword":
                    raise SystemExit(f"{method}: no results; is {args.persona} indexed for it?")
                retrieved = [r.path for r in results]
                rows.append(
                    {
                        "method": method,
                        "qid": q.qid,
                        "group": q.group,
                        "question": q.text,
                        "first_hit_rank": next(
                            (r.rank for r in results if r.path in q.sources), None
                        ),
                        "sources_found": len(set(retrieved) & set(q.sources)),
                        "sources_total": len(q.sources),
                        "top_score": max((r.score for r in results), default=None),
                        "ms": ms,
                        "expected": " | ".join(q.sources),
                        "missed_sources": " | ".join(s for s in q.sources if s not in retrieved),
                        "retrieved": " | ".join(position(r) for r in results),
                    }
                )

    RESULTS_DIR.mkdir(exist_ok=True)
    csv_path = RESULTS_DIR / f"{args.persona}_per_question.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = summarize(rows, args.methods, args.top_k)
    summary_path = RESULTS_DIR / f"{args.persona}_summary.txt"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines))
    print(f"\nSaved {summary_path.name} and {csv_path.name} in {RESULTS_DIR}")


if __name__ == "__main__":
    main()
