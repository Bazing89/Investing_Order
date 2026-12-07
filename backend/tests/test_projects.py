import uuid

from tests.test_chats import ask
from tests.test_documents import login


def test_project_lifecycle_preserves_recents(client, sql, reply):
    user = login(client, sql, "owner@example.com")
    project = client.post("/api/projects", headers=user, json={"name": "  Site A  "}).json()
    assert project["name"] == "Site A"
    pid = project["id"]
    chat_id = uuid.uuid4()
    assert ask(client, user, "Handover?", chat_id, project_id=pid).status_code == 200
    [recent] = client.get("/api/chats", headers=user).json()["items"]
    assert recent["project_id"] == pid
    assert client.get(f"/api/chats?project_id={pid}", headers=user).json()["items"] == [recent]
    renamed = client.patch(f"/api/projects/{pid}", headers=user, json={"name": "Site B"})
    assert renamed.json()["name"] == "Site B"
    move = f"/api/chats/{chat_id}/project"
    for destination in (None, pid):
        row = client.put(move, headers=user, json={"project_id": destination}).json()
        assert row["updated_at"] == recent["updated_at"]
        assert row["project_id"] == destination
    assert client.delete(f"/api/projects/{pid}", headers=user).status_code == 204
    [unfiled] = client.get("/api/chats", headers=user).json()["items"]
    assert unfiled == {**recent, "project_id": None}
    assert len(client.get(f"/api/chats/{chat_id}", headers=user).json()["messages"]) == 2


def test_projects_are_private(client, sql, reply):
    owner = login(client, sql, "owner@example.com")
    other = login(client, sql, "other@example.com")
    pid = client.post("/api/projects", headers=owner, json={"name": "Private"}).json()["id"]
    chat_id = uuid.uuid4()
    assert ask(client, other, "First?", chat_id, project_id=pid).status_code == 404
    assert ask(client, other, "First?", chat_id).status_code == 200
    assert client.get("/api/projects", headers=other).json() == []
    for user in (owner, other):
        response = client.put(
            f"/api/chats/{chat_id}/project", headers=user, json={"project_id": pid}
        )
        assert response.status_code == 404
    renamed = client.patch(f"/api/projects/{pid}", headers=other, json={"name": "Mine"})
    assert renamed.status_code == 404
    assert client.delete(f"/api/projects/{pid}", headers=other).status_code == 404


def test_project_followup_claim_failure_reports_error(client, sql, reply, monkeypatch):
    from unittest.mock import AsyncMock

    from app.services.ChatStorage import conversations

    user = login(client, sql, "followup@example.com")
    project = client.post("/api/projects", headers=user, json={"name": "Project"}).json()
    chat_id = uuid.uuid4()
    assert ask(client, user, "First?", chat_id, project_id=project["id"]).status_code == 200
    monkeypatch.setattr(conversations, "claim", AsyncMock(side_effect=RuntimeError("write failed")))
    response = ask(client, user, "Follow up?", chat_id)
    assert response.status_code == 503
