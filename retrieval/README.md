# Retrieval (S2-15 to S2-17)

Standalone retrieval experiments, kept as a record of the S2 work. The app doesn't use
this folder: `backend/app/services/ingestion/` and `backend/app/services/retrieval.py`
replaced it. It has its own `retrieval_lab` database, separate from the app's.

## Setup

```bash
cd retrieval
cp .env.example .env    # add your embedding API key
uv sync
```

## Run

```bash
uv run python load.py       # files per persona after exclusions (expect 156)
uv run python chunking.py   # chunks per persona and type (expect 1,731)
```

Evaluation guides, metadata and Karen's CANON_reference.md are not indexed.