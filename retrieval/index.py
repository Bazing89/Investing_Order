"""Store every persona's chunks, then embed the ones that have no stored vector yet."""

import argparse
import sys
import time

from chunking import all_chunks
from config import get_settings
from db import connect, embedded_text, missing_hashes, rebuild, save_embeddings, text_hash
from embeddings import Embedder, EmbeddingError

TASK_TYPE = "RETRIEVAL_DOCUMENT"


def parse_args(personas: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--persona",
        action="append",
        choices=personas,
        help="embed only this persona (repeatable); every persona's chunks are still stored",
    )
    parser.add_argument(
        "--variant",
        choices=["plain", "header", "both"],
        default="plain",
        help="plain for the baseline, header for the prototype (default: plain)",
    )
    return parser.parse_args()


def main() -> None:
    chunks = all_chunks()
    personas = sorted({c.parent.persona for c in chunks})
    args = parse_args(personas)
    settings = get_settings()
    model, dim = settings.embed_model, settings.embed_dim
    selected = [c for c in chunks if not args.persona or c.parent.persona in args.persona]
    variants = ["plain", "header"] if args.variant == "both" else [args.variant]

    with connect() as conn:
        rebuild(conn, chunks)
        print(f"Stored {len(chunks)} chunks for {len(personas)} personas.")
        embedder = Embedder()
        for variant in variants:
            texts = {}  # hash -> text, in chunk order; identical texts are embedded once
            for chunk in selected:
                text = embedded_text(chunk, variant)
                texts[text_hash(text)] = text
            missing = missing_hashes(conn, list(texts), TASK_TYPE, model, dim)
            todo = [h for h in texts if h in missing]
            print(
                f"{variant}: {len(texts)} texts, {len(texts) - len(todo)} already embedded,"
                f" {len(todo)} to embed with {model} ({dim} dimensions)"
            )
            began = time.perf_counter()
            # save each batch as soon as it returns, so a stopped run keeps its progress
            for start in range(0, len(todo), settings.embed_batch_size):
                batch = todo[start : start + settings.embed_batch_size]
                try:
                    vectors = embedder.embed_documents([texts[h] for h in batch])
                except EmbeddingError as error:
                    sys.exit(
                        f"Stopped: {error}\n{start} of {len(todo)} {variant} vectors were saved."
                        " Run the same command again to continue from there."
                    )
                save_embeddings(conn, batch, vectors, TASK_TYPE, model, dim)
                print(f"  saved {start + len(batch)}/{len(todo)}", flush=True)
            if todo:
                print(f"{variant}: done in {time.perf_counter() - began:.0f}s")


if __name__ == "__main__":
    main()
