"""Upload to answer, end to end: synthetic persona files go through the upload API and the
ingestion pipeline, then questions go through /api/chat and the real search. Only the chat
model and the embeddings are fake. WordOverlap vectors have meaning (texts that share words
are similar), so search, the cutoff and the citations work like they would with a real
model, with no API key.

The full evaluation over every persona is marked eval and is skipped by default:
    uv run pytest -m eval -s

The live one uses the real Azure embeddings (the key in backend/.env) instead of WordOverlap,
and prints each question's top search score, to set SIMILARITY_CUTOFF from:
    uv run pytest -m live -s
"""

import json
import math
import re
import zlib
from pathlib import Path

import pytest
from langchain_core.embeddings import Embeddings

from app.api.deps import get_embeddings
from app.api.routes import cloud_chat
from app.core.config import Settings, get_settings
from app.main import app
from app.models import EMBEDDING_DIM
from app.services import llm, retrieval
from app.services.retrieval import get_search
from tests.eval_questions import ANSWERABLE, OFF_TOPIC
from tests.test_chats import add_employee, ask
from tests.test_documents import login, upload

SYNTHETIC = Path(__file__).resolve().parents[2] / "sample-data" / "synthetic"
ANSWER_KEYS = ("06_Evaluation", "07_Metadata", "CANON_reference")  # about the corpus, not in it
CUTOFF = 0.2  # word overlap scores lower than real embeddings
STOP = set(
    "what when where which with that this have from your about would there were they".split()
)


class WordOverlap(Embeddings):
    """Each word adds 1 to one slot of the vector, so texts that share words point the same way."""

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"[a-z]{4,}", text.lower()):
            if word not in STOP:
                vector[zlib.crc32(word.encode()) % EMBEDDING_DIM] += 1
        length = math.hypot(*vector) or 1.0
        return [x / length for x in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]


@pytest.fixture
def admin(client, sql, reply, tmp_path, monkeypatch) -> dict:
    """An admin's login, with uploads, ingestion and search all running on WordOverlap."""
    settings = Settings(_env_file=None, storage_root=str(tmp_path), similarity_cutoff=CUTOFF)
    app.dependency_overrides[get_settings] = lambda: settings
    words = WordOverlap()
    app.dependency_overrides[get_embeddings] = lambda: words
    app.dependency_overrides.pop(get_search)  # the real search, with WordOverlap for questions
    monkeypatch.setattr(retrieval, "azure_embeddings", lambda settings: words)
    return login(client, sql, "admin@example.com", role="admin")


@pytest.fixture
def live_admin(client, sql, reply, tmp_path) -> dict:
    """An admin's login, with uploads, ingestion and search on the real Azure embeddings. The
    cutoff is 0 so every question returns its sources and scores. The reply stays fake."""
    settings = Settings(storage_root=str(tmp_path), similarity_cutoff=0.0)
    if llm.azure_key(settings) is None:
        pytest.skip("needs AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY in backend/.env")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides.pop(get_embeddings)  # uploads embed with Azure
    app.dependency_overrides.pop(get_search)  # and so does the search
    return login(client, sql, "admin@example.com", role="admin")


@pytest.fixture
def sent(monkeypatch) -> list:
    """The document text the model is given, one entry per call."""
    contexts, fake = [], cloud_chat.chat

    async def spy(body, settings):
        contexts.append(body.context)
        return await fake(body, settings)

    monkeypatch.setattr(cloud_chat, "chat", spy)
    return contexts


def add_persona(client, sql, admin, folder: str, only: set[str] | None = None) -> tuple:
    """Upload a persona's synthetic files on their own profile; returns (employee id, docs)."""
    employee = add_employee(sql, folder.replace("_", " "))
    files = [
        f
        for f in sorted((SYNTHETIC / folder).rglob("*.md"))
        if not any(key in f.as_posix() for key in ANSWER_KEYS) and (not only or f.name in only)
    ]
    docs = []
    for start in range(0, len(files), 20):  # the most files one upload takes
        batch = [(f.name, f.read_bytes(), "text/markdown") for f in files[start : start + 20]]
        docs += upload(client, admin, *batch, employee_id=str(employee)).json()
    return employee, docs


def chat(client, admin, question: str, employee: int) -> dict:
    """The first event of the reply: whether it was answered, and its sources."""
    response = ask(client, admin, question, employee_id=employee)
    return json.loads(response.text.split("\n", 1)[0].removeprefix("data: "))


def statuses(client, admin, docs: list[dict]) -> list[str]:
    return [client.get(f"/api/documents/{d['id']}", headers=admin).json()["status"] for d in docs]


def test_answers_cite_only_the_chosen_persona(client, sql, admin, sent) -> None:
    story = "Harborline_Terminal_C_Capture_Retrospective.md"
    blanks = "email_04_2020-01-28_blank_discipline_mentoring.md"
    bob, bob_docs = add_persona(client, sql, admin, "Bob_Reynolds", {story})
    sarah, sarah_docs = add_persona(client, sql, admin, "Sarah_Mitchell", {blanks})
    assert statuses(client, admin, bob_docs + sarah_docs) == ["ready", "ready"]
    question = "Tell me the Harborline Terminal C story."

    answer = chat(client, admin, question, bob)
    assert answer["answered"] and {s["filename"] for s in answer["sources"]} == {story}
    assert "Employee: Bob Reynolds" in sent[-1] and f"Source: {story}" in sent[-1]

    # the same question for Sarah never reaches Bob's documents
    answer = chat(client, admin, question, sarah)
    assert all(s["filename"] == blanks for s in answer["sources"])
    assert not chat(client, admin, OFF_TOPIC[0], bob)["answered"]


@pytest.mark.eval
def test_synthetic_evaluation(client, sql, admin) -> None:
    owner, employees, docs = {}, {}, []
    for folder in ANSWERABLE:
        employees[folder], uploaded = add_persona(client, sql, admin, folder)
        owner |= {d["id"]: folder for d in uploaded}
        docs += uploaded
    ready = statuses(client, admin, docs).count("ready")

    first_ranks, own_answered, other_answered, leaks, asked = [], 0, 0, 0, 0
    for folder, questions in ANSWERABLE.items():
        for question, expected in questions:
            for persona, employee in employees.items():
                answer = chat(client, admin, question, employee)
                leaks += any(owner[s["document_id"]] != persona for s in answer["sources"])
                if persona != folder:
                    other_answered += answer["answered"]
                    continue
                asked += 1
                own_answered += answer["answered"]
                ranks = [s["rank"] for s in answer["sources"] if s["filename"] in expected]
                first_ranks.append(min(ranks, default=None))
    off_topic = sum(
        chat(client, admin, q, e)["answered"] for q in OFF_TOPIC for e in employees.values()
    )

    hits = [r for r in first_ranks if r]
    results = {
        "documents ready": f"{ready} of {len(docs)}",
        "own persona answered": f"{own_answered} of {asked}",
        "expected file is the top source": f"{sum(r == 1 for r in hits)} of {asked}",
        "expected file in the top 5": f"{len(hits)} of {asked}",
        "MRR": f"{sum(1 / r for r in hits) / asked:.2f}",
        "answered when asked as another persona": f"{other_answered} of {asked * 4}",
        "off-topic questions answered": f"{off_topic} of {len(OFF_TOPIC) * len(employees)}",
        "replies citing another persona's file": str(leaks),
    }
    print("\n" + "\n".join(f"{k:52} {v}" for k, v in results.items()))
    # word overlap can't tell weak matches from off-topic ones, so only these must always hold
    assert ready == len(docs) and leaks == 0


@pytest.mark.live
def test_live_search_scores(client, sql, live_admin) -> None:
    employees, docs = {}, []
    for folder in ANSWERABLE:
        employees[folder], uploaded = add_persona(client, sql, live_admin, folder)
        docs += uploaded
    ready = statuses(client, live_admin, docs).count("ready")

    def sources(question: str, employee: int) -> list[dict]:
        return chat(client, live_admin, question, employee)["sources"]

    def top(found: list[dict]) -> float:
        return max((s["score"] for s in found), default=0.0)

    answerable, found_expected = [], 0
    for folder, questions in ANSWERABLE.items():
        for question, expected in questions:
            found = sources(question, employees[folder])
            answerable.append(top(found))
            found_expected += any(s["filename"] in expected for s in found)
    off_topic = [top(sources(q, e)) for q in OFF_TOPIC for e in employees.values()]

    print(f"\ndocuments ready: {ready} of {len(docs)}")
    print(f"expected file in the top 5: {found_expected} of {len(answerable)}")
    print("top score, answerable:", " ".join(f"{x:.3f}" for x in sorted(answerable)))
    print("top score, off-topic: ", " ".join(f"{x:.3f}" for x in sorted(off_topic)))
    assert ready == len(docs)
