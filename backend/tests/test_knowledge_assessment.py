"""Automatic coverage, incremental API usage, access boundaries and recovery."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.main import app
from app.schemas.knowledge_assessment import QuickSuggestions
from app.services import coverage_analysis, coverage_jobs
from app.services.coverage_passages import DOCUMENT_BUDGET
from app.services.ingestion import pipeline
from app.services.InterviewStorage.topics import ROLE_TOPICS
from tests.test_documents import login, upload
from tests.test_personas import add_persona


class Model:
    def __init__(self):
        self.calls = 0
        self.inputs = []
        self.failure = False
        self.finish_reason = "stop"
        self.readiness = "more_information"
        self.signal_status = "supported"
        self.after_call = None

    def with_structured_output(self, schema, **kwargs):
        owner = self

        class Response:
            async def ainvoke(self, messages):
                owner.calls += 1
                owner.inputs.append(json.loads(messages[-1][1]))
                if owner.after_call:
                    owner.after_call()
                    owner.after_call = None
                if owner.failure:
                    raise TimeoutError("private provider details")
                return {"parsed": QuickSuggestions(
                    signals={key: {"status": owner.signal_status,
                                   "explanation": "Specific source detail."}
                             for key in ("experience", "reasoning", "outcomes")},
                    readiness=owner.readiness, readiness_reason="Assessment based on the excerpts.",
                    suggestions=[] if owner.readiness == "enough" else [{
                    "topic": "Decisions", "gap": "Outcomes not found in reviewed excerpts.",
                    "document_type": "Project retrospective", "information": "Explain the outcome.",
                }]), "parsing_error": None,
                    "raw": SimpleNamespace(response_metadata={"finish_reason": owner.finish_reason},
                                            usage_metadata={"input_tokens": 100,
                                                          "output_tokens": 50})}

        return Response()


@pytest.fixture
def setup(client, sql, tmp_path, monkeypatch):
    settings = Settings(_env_file=None, storage_root=str(tmp_path))
    app.dependency_overrides[get_settings] = lambda: settings
    model = Model()
    monkeypatch.setattr(coverage_analysis.llm, "chat_model", lambda *args, **kwargs: model)
    user = login(client, sql, "coverage@example.com")
    return user, model, settings


def notes(number):
    body = "\n\n".join(
        f"## Project {number} section {i}\n" + (
            "We chose piles because clay was weak. Settlement improved after this decision. " * 12
        ) for i in range(12)
    )
    return (f"decision-{number}.md", body.encode(), "text/markdown")


def current(client, user, **body):
    response = client.post("/api/knowledge-assessments/current", headers=user, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def work(client, sql, settings, count=1):
    sessions = app.dependency_overrides[get_sessionmaker]()

    async def once():
        job = await coverage_jobs.claim(sessions, settings)
        if job:
            await coverage_jobs.perform(sessions, settings, job)
        return job

    for _ in range(count):
        sql("UPDATE coverage_jobs SET available_at = now() WHERE status = 'queued'")
        client.portal.call(once)


def test_large_nine_file_collection_waits_for_one_complete_bounded_assessment(client, sql, setup):
    user, model, settings = setup
    assert upload(client, user, *(notes(i) for i in range(9))).status_code == 201
    state = current(client, user)
    assert state["result"] is None and model.calls == 0
    work(client, sql, settings)
    assert current(client, user)["result"]["mode"] == "ai"
    assert model.calls == 1
    excerpts = model.inputs[0]["excerpts"]
    assert len(excerpts) == 9
    assert sum(len(e["text"]) for e in excerpts) <= DOCUMENT_BUDGET
    for _ in range(3):
        current(client, user)
        work(client, sql, settings)
    assert model.calls == 1
    upload(client, user, notes(10))
    assert current(client, user)["result"] is None
    work(client, sql, settings)
    assert model.calls == 2


def test_contribution_reviews_documents_and_saved_turns_before_confirmation(client, sql, setup):
    user, model, settings = setup
    assert upload(client, user, notes(1), contribution="true").status_code == 201
    assert upload(client, user, notes(2)).status_code == 201  # unrelated upload by the same user
    assert current(client, user, contribution=True)["eligible"] == 1
    work(client, sql, settings, count=4)
    original = current(client, user, contribution=True)["result"]
    role, topics = next(iter(ROLE_TOPICS.items()))
    started = client.post("/api/interviews", headers=user, json={
        "subject": "Handover", "role": role, "topics": topics, "target_persona": "Contributor",
    })
    assert started.status_code == 201, started.text
    interview_id = started.json()["interview_id"]
    scope = {"contribution": True, "interview_id": interview_id}
    assert current(client, user, **scope)["result"] == original
    assert client.post(f"/api/interviews/{interview_id}/turns", headers=user, json={
        "question": "Which decision mattered?", "answer": "We surveyed the obstruction.",
        "current_topic": 0,
    }).status_code == 200
    sql("UPDATE interviews SET status='completed', ended_at=now() WHERE interview_id=:i",
        i=interview_id)
    review = dict(scope, combined=True)
    assert current(client, user, **review)["state"] == "queued"
    model.failure = True
    work(client, sql, settings, count=4)
    assert current(client, user, **review)["state"] == "failed"
    model.failure = False
    calls = model.calls
    assert client.post("/api/knowledge-assessments/retry", headers=user, json=review).is_success
    work(client, sql, settings, count=3)
    assert model.calls == calls + 1
    assert model.inputs[-1]["context"]["answers"][0][1] == "We surveyed the obstruction."
    assert "document_assessment" in model.inputs[-1]["excerpts"][0]
    assert current(client, user, **review)["result"]["preliminary"] is False
    calls = model.calls
    sql("UPDATE interview_turns SET answer='We reviewed the survey.' WHERE interview_id=:i",
        i=interview_id)
    assert current(client, user, **review)["state"] == "queued"
    work(client, sql, settings, count=2)
    assert model.calls == calls + 1
    assert model.inputs[-1]["context"]["answers"][0][1] == "We reviewed the survey."
    assert current(client, user, **scope)["result"] == original
    stranger = login(client, sql, "different@example.com")
    assert client.post("/api/knowledge-assessments/current", headers=stranger,
                       json=review).status_code == 404


def test_ai_failure_reports_unavailable_without_retries_or_blocking_interview(client, sql, setup):
    user, model, settings = setup
    upload(client, user, notes(1))
    model.failure = True
    current(client, user)
    work(client, sql, settings, count=3)
    state = current(client, user)
    assert state["state"] == "failed" and state["result"] is None
    assert model.calls == 1 and "private provider" not in str(state)
    role, topics = next(iter(ROLE_TOPICS.items()))
    response = client.post("/api/interviews", headers=user, json={
        "subject": "Project knowledge transfer",
        "target_persona": "Coverage test contributor",
        "role": role,
        "topics": topics,
    })
    assert response.status_code == 201, response.text


def test_pending_ingestion_waits_and_changed_sources_cannot_publish_old_suggestions(
    client, sql, setup,
):
    user, model, settings = setup
    docs = upload(client, user, notes(1), notes(2)).json()
    sql("UPDATE documents SET status = 'processing', updated_at = now() WHERE id = :d",
        d=docs[1]["id"])
    assert current(client, user)["result"] is None
    work(client, sql, settings)
    assert model.calls == 0
    sql("UPDATE documents SET status = 'failed', updated_at = now() WHERE id = :d",
        d=docs[1]["id"])
    assert current(client, user)["result"] is None
    model.after_call = lambda: sql(
        "UPDATE documents SET updated_at = now() WHERE id = :d", d=docs[0]["id"]
    )
    work(client, sql, settings)
    assert current(client, user)["result"] is None
    work(client, sql, settings)
    assert current(client, user)["result"]["mode"] == "ai"


def test_revoked_source_access_hides_cached_results(client, sql, setup):
    owner, model, settings = setup
    doc = upload(client, owner, notes(1)).json()[0]
    current(client, owner)
    work(client, sql, settings)
    viewer = login(client, sql, "viewer@example.com")
    persona = add_persona(sql, "Shared", sources=[doc["id"]])
    assert current(client, viewer, persona_id=persona)["eligible"] == 0
    sql("UPDATE documents SET confidentiality = 'public' WHERE id = :d", d=doc["id"])
    assert current(client, viewer, persona_id=persona)["result"] is None
    work(client, sql, settings)
    assert current(client, viewer, persona_id=persona)["result"]["mode"] == "ai"
    sql("UPDATE documents SET confidentiality = 'private' WHERE id = :d", d=doc["id"])
    assert current(client, viewer, persona_id=persona)["result"] is None


def test_queue_waits_for_an_open_assessment(client, sql, setup):
    user, model, settings = setup
    upload(client, user, notes(1))
    work(client, sql, settings)
    assert model.calls == 0
    current(client, user)
    sql("UPDATE coverage_jobs SET active_until = now() - interval '1 second'")
    work(client, sql, settings)
    assert model.calls == 0
    current(client, user)
    work(client, sql, settings)
    assert model.calls == 1


def test_expired_lease_cannot_make_an_ai_call(client, sql, setup):
    user, model, settings = setup
    upload(client, user, notes(1))
    current(client, user)
    sessions = app.dependency_overrides[get_sessionmaker]()
    sql("UPDATE coverage_jobs SET available_at = now()")
    job = client.portal.call(coverage_jobs.claim, sessions, settings)
    sql("UPDATE coverage_jobs SET lease_token = NULL, status = 'failed'")
    client.portal.call(coverage_jobs.perform, sessions, settings, job)
    assert model.calls == 0
    assert current(client, user)["result"] is None


@pytest.mark.parametrize("readiness", ["enough", "more_information", "unable_to_assess"])
def test_readiness_and_reason_use_the_existing_single_call(client, sql, setup, readiness):
    user, model, settings = setup
    model.readiness = readiness
    upload(client, user, notes(1))
    assert current(client, user)["result"] is None
    work(client, sql, settings)
    result = current(client, user)["result"]
    assert result["readiness"] == readiness and result["mode"] == "ai"
    assert result["readiness_reason"] == "Assessment based on the excerpts."
    assert model.calls == 1
    if readiness == "enough":
        assert result["overall"] == "well_covered" and result["suggestions"]


@pytest.mark.parametrize("status", ["partial", "missing"])
def test_unsupported_positive_verdict_is_downgraded_with_next_steps(client, sql, setup, status):
    user, model, settings = setup
    model.readiness, model.signal_status = "enough", status
    upload(client, user, notes(1))
    current(client, user)
    work(client, sql, settings)
    result = current(client, user)["result"]
    assert result["readiness"] == "more_information"
    assert result["suggestions"] and result["signals"]["reasoning"]["status"] == status
    assert model.calls == 1


def test_provider_truncation_never_publishes_a_partial_assessment(client, sql, setup):
    user, model, settings = setup
    model.finish_reason = "length"
    upload(client, user, notes(1))
    current(client, user)
    work(client, sql, settings)
    state = current(client, user)
    assert state["state"] == "failed" and state["result"] is None
    assert model.calls == 1


def test_old_queued_job_allows_interview_and_still_publishes(client, sql, setup):
    user, model, settings = setup
    upload(client, user, notes(1))
    sql("UPDATE coverage_jobs SET requested_at = now() - interval '61 seconds'")
    assert current(client, user)["state"] == "queued"
    assert sql("SELECT status FROM coverage_jobs").scalar_one() == "queued"
    role, topics = next(iter(ROLE_TOPICS.items()))
    response = client.post("/api/interviews", headers=user, json={
        "subject": "Project knowledge transfer", "target_persona": "Coverage contributor",
        "role": role, "topics": topics,
    })
    assert response.status_code == 201, response.text
    # Creating the interview changes server context, so refresh the queued fingerprint.
    current(client, user)
    sql("UPDATE coverage_jobs SET requested_at = now() - interval '61 seconds'")
    work(client, sql, settings)
    assert current(client, user)["state"] == "current"
    assert model.calls == 1


def test_custom_focus_cannot_create_extra_jobs(client, sql, setup):
    user, model, settings = setup
    upload(client, user, notes(1))
    for endpoint in ("current", "check"):
        for body in ({"focus": "extra"}, {"role": "custom"}, {"topics": ["custom"]}):
            response = client.post(
                f"/api/knowledge-assessments/{endpoint}", headers=user, json=body,
            )
            assert response.status_code == 422
    assert sql("SELECT count(*) FROM coverage_jobs").scalar_one() == 1
    current(client, user)
    work(client, sql, settings)
    assert current(client, user)["state"] == "current" and model.calls == 1


def test_next_interview_can_start_while_changed_documents_are_queued(client, sql, setup):
    user, model, settings = setup
    role, topics = next(iter(ROLE_TOPICS.items()))
    body = {"subject": "Project knowledge", "target_persona": "Contributor",
            "role": role, "topics": topics}
    first = client.post("/api/interviews", headers=user, json=body)
    assert first.status_code == 201, first.text
    sql("UPDATE interviews SET status = 'completed', ended_at = now(), confirmed_at = now() "
        "WHERE interview_id = :i", i=first.json()["interview_id"])
    upload(client, user, notes(1))
    assert current(client, user)["state"] == "queued"
    second = client.post("/api/interviews", headers=user, json=body)
    assert second.status_code == 201, second.text
    assert second.json()["interview_id"] != first.json()["interview_id"]
    current(client, user)
    work(client, sql, settings)
    assert current(client, user)["state"] == "current"
    assert model.calls == 1


@pytest.mark.parametrize("fails", [False, True])
def test_scheduling_failure_preserves_ingestion_outcome(client, sql, setup, monkeypatch, fails):
    user, _, settings = setup
    scheduler = AsyncMock(side_effect=RuntimeError("Scheduling unavailable"))
    with monkeypatch.context() as patch:
        patch.setattr(coverage_jobs, "schedule_employee", scheduler)
        if fails:
            patch.setattr(pipeline.MarkdownLoader, "load", Mock(
                side_effect=pipeline.LoadError("Original load failure"),
            ))
        response = upload(client, user, notes(1))
    assert response.status_code == 201, response.text
    scheduler.assert_awaited_once()
    document_id = response.json()[0]["id"]
    document = sql("SELECT status, error FROM documents WHERE id = :d", d=document_id).one()
    assert document.status == ("failed" if fails else "indexed")
    assert document.error == ("Original load failure" if fails else None)
    assert sql("SELECT status FROM ingestion_jobs WHERE document_id = :d",
               d=document_id).scalar_one() == ("failed" if fails else "succeeded")
    chunks = sql("SELECT count(*) FROM chunks c JOIN sections s ON s.id = c.section_id "
                 "WHERE s.document_id = :d", d=document_id).scalar_one()
    assert (chunks > 0) == (not fails)
    # Opening this assessment recovers a missed ingestion notification.
    current(client, user)
    assert sql("SELECT count(*) FROM coverage_jobs").scalar_one() == (0 if fails else 1)


@pytest.mark.asyncio
async def test_sampling_bounds_the_database_query_before_loading_excerpts():
    selected = []

    async def execute(statement):
        selected.extend(statement.compile().params["document_id_1"])
        rows = [{"document_id": doc_id, "text": "Project correspondence. " * 60}
                for doc_id in selected]
        rows.append({"document_id": selected[-1], "text": (
            "We compared alternatives for each building. " * 22
            + "We chose piles because the survey showed weak clay. Settlement was reduced."
        )})
        result = Mock()
        result.mappings.return_value.all.return_value = rows
        return result

    db = SimpleNamespace(execute=execute)
    excerpts = await coverage_analysis.material(db, SimpleNamespace(document_ids=list(range(100))))
    assert len(selected) == len(set(selected)) == len(excerpts) == 40
    assert selected[0] == 0 and selected[-1] == 99
    case = next(e["text"] for e in excerpts if e["document_id"] == 99)
    assert "We chose piles because the survey showed weak clay. Settlement was reduced." in case
    assert sum(len(e["text"]) for e in excerpts) <= DOCUMENT_BUDGET
