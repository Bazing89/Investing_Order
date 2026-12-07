"""Review, index and remove an interview through the public API."""

from langchain_core.embeddings import Embeddings

from app.api.deps import get_embeddings
from app.core.config import get_settings
from app.main import app
from app.models import EMBEDDING_DIM
from app.services import retrieval
from tests.test_chat_route import events, model_input  # noqa: F401 (pytest fixture)
from tests.test_chats import ask
from tests.test_documents import login
from tests.test_interviews import start, turn
from tests.test_upload_ingestion import Broken


def draft(client, headers):
    interview_id = start(client, headers).json()["interview_id"]
    result = turn(client, headers, interview_id, "What depth?", "Twelve feet.")
    path = f"/api/interviews/{interview_id}"
    client.post(path + "/complete", headers=headers).raise_for_status()
    answers = [{"id": result.json()["turns"][0]["id"], "answer": "Forty feet."}]
    return path, {"answers": answers}


class MatchingEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        return [1.0] * EMBEDDING_DIM


def test_confirmed_answer_reaches_chat_and_deletion_removes_it(
    client,
    sql,
    model_input,  # noqa: F811
    monkeypatch,
    tmp_path,
):
    settings = app.dependency_overrides[get_settings]().model_copy(
        update={"storage_root": str(tmp_path)}
    )
    app.dependency_overrides[get_settings] = lambda: settings
    embedding = MatchingEmbeddings()
    app.dependency_overrides[get_embeddings] = lambda: embedding
    app.dependency_overrides.pop(retrieval.get_search)
    monkeypatch.setattr(retrieval, "azure_embeddings", lambda _: embedding)
    owner = login(client, sql, "owner@example.com")
    other = login(client, sql, "other@example.com")
    path, body = draft(client, owner)
    question = "What depth?"
    assert events(ask(client, owner, question))[0]["sources"] == []
    assert client.post(path + "/confirm", headers=other, json=body).status_code == 404
    assert client.post(path + "/confirm", headers=owner, json={"answers": []}).status_code == 422
    response = client.post(path + "/confirm", headers=owner, json=body)
    response.raise_for_status()
    doc_id = response.json()["document_id"]
    assert client.get(f"/api/documents/{doc_id}", headers=owner).json()["status"] == "ready"
    sources = events(ask(client, owner, question))[0]["sources"]
    assert [(s["document_id"], s["section"]) for s in sources] == [(doc_id, question)]
    assert "Forty feet." in model_input[-1]["context"]
    assert "Twelve feet." not in model_input[-1]["context"]
    assert events(ask(client, other, question))[0]["sources"] == []
    assert client.post(path + "/confirm", headers=owner, json=body).json()["document_id"] == doc_id
    body["answers"][0]["answer"] = "Changed again"
    assert client.post(path + "/confirm", headers=owner, json=body).status_code == 409
    assert client.delete(path, headers=owner).status_code == 204
    assert not list(tmp_path.rglob("*.md"))
    assert client.get(f"/api/documents/{doc_id}", headers=owner).status_code == 404
    assert events(ask(client, owner, question))[0]["sources"] == []


def test_identical_transcripts_have_independent_lifetimes(client, sql, tmp_path):
    settings = get_settings().model_copy(update={"storage_root": str(tmp_path)})
    app.dependency_overrides[get_settings] = lambda: settings
    owner = login(client, sql, "owner@example.com")
    other = login(client, sql, "other@example.com")
    first, answers = draft(client, owner)
    one = client.post(first + "/confirm", headers=owner, json=answers).json()["document_id"]
    # one interview per person, so the identical transcript comes from someone else
    second, other_answers = draft(client, other)
    two = client.post(second + "/confirm", headers=other, json=other_answers).json()["document_id"]
    assert one != two
    assert client.delete(first, headers=owner).status_code == 204
    assert len(list(tmp_path.rglob("*.md"))) == 1
    assert client.get(f"/api/documents/{two}", headers=other).json()["status"] == "ready"


def test_the_transcript_goes_on_the_linked_employee_profile(client, sql, tmp_path):
    settings = get_settings().model_copy(update={"storage_root": str(tmp_path)})
    app.dependency_overrides[get_settings] = lambda: settings
    owner = login(client, sql, "owner@example.com")
    path, body = draft(client, owner)
    employee_id = client.get(path, headers=owner).json()["employee_id"]
    confirmed = client.post(path + "/confirm", headers=owner, json=body).json()
    document = sql("SELECT employee_id FROM documents WHERE id = :d", d=confirmed["document_id"])
    assert document.scalar_one() == employee_id == confirmed["employee_id"]


def test_an_old_interview_without_a_profile_is_linked_on_confirm(client, sql, tmp_path):
    settings = get_settings().model_copy(update={"storage_root": str(tmp_path)})
    app.dependency_overrides[get_settings] = lambda: settings
    owner = login(client, sql, "owner@example.com")
    path, body = draft(client, owner)
    # like an interview from before the link whose user had no profile to backfill from
    sql("UPDATE interviews SET employee_id = NULL")
    confirmed = client.post(path + "/confirm", headers=owner, json=body).json()
    document = sql("SELECT employee_id FROM documents WHERE id = :d", d=confirmed["document_id"])
    assert confirmed["employee_id"] is not None
    assert document.scalar_one() == confirmed["employee_id"]


def test_retry_failed_ingestion_keeps_the_confirmed_document(client, sql, tmp_path):
    settings = get_settings().model_copy(update={"storage_root": str(tmp_path)})
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_embeddings] = Broken
    owner = login(client, sql, "owner@example.com")
    path, body = draft(client, owner)
    confirmed = client.post(path + "/confirm", headers=owner, json=body).json()
    doc_path = f"/api/documents/{confirmed['document_id']}"
    assert client.get(doc_path, headers=owner).json()["status"] == "failed"
    app.dependency_overrides[get_embeddings] = MatchingEmbeddings
    assert client.post(path + "/retry", headers=owner).status_code == 202
    assert client.get(doc_path, headers=owner).json()["status"] == "ready"
    assert client.get(path, headers=owner).json()["confirmed_at"] == confirmed["confirmed_at"]


def test_a_transcript_deleted_from_documents_can_be_rebuilt(client, sql, tmp_path):
    settings = get_settings().model_copy(update={"storage_root": str(tmp_path)})
    app.dependency_overrides[get_settings] = lambda: settings
    owner = login(client, sql, "owner@example.com")
    path, body = draft(client, owner)
    first = client.post(path + "/confirm", headers=owner, json=body).json()
    assert client.delete(f"/api/documents/{first['document_id']}", headers=owner).status_code == 204

    # confirming the same answers again makes a new document instead of getting stuck
    again = client.post(path + "/confirm", headers=owner, json=body).json()
    assert again["document_id"] not in (None, first["document_id"])
    assert again["confirmed_at"] == first["confirmed_at"]
    rebuilt = client.get(f"/api/documents/{again['document_id']}", headers=owner).json()
    assert rebuilt["status"] == "ready"
    # the answers are still final
    body["answers"][0]["answer"] = "Changed"
    assert client.post(path + "/confirm", headers=owner, json=body).status_code == 409
