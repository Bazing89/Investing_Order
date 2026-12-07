import json
import math
from collections.abc import Iterator
from dataclasses import asdict
from unittest.mock import AsyncMock

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.main import app
from app.models import EMBEDDING_DIM, User
from app.services.EmbeddingMap import projection
from tests.test_chats import add_employee, user_id
from tests.test_documents import login
from tests.test_personas import add_persona as seed_persona

FAKE = DeterministicFakeEmbedding(size=EMBEDDING_DIM)
MODEL = "test-embed-model"
URL = "/api/embeddings/3d"


# pinned settings, so a developer's .env (another embed model, a lower cap) can't change results
@pytest.fixture(autouse=True)
def settings(test_database_url: str) -> Iterator[Settings]:
    pinned = Settings(_env_file=None, database_url=test_database_url, embed_model=MODEL)
    app.dependency_overrides[get_settings] = lambda: pinned
    projection.clear_cache()
    yield pinned
    projection.clear_cache()
    app.dependency_overrides.pop(get_settings, None)


# an indexed public document on the employee's profile with one chunk per text
def add_chunks(sql, employee: int, texts: list[str], model: str = MODEL) -> int:
    document = sql(
        """INSERT INTO documents
           (employee_id, filename, title, raw_path, status, confidentiality, embedding_model)
           VALUES (:e, 'a.md', 'A', '/x/a.md', 'indexed', 'public', :m) RETURNING id""",
        e=employee,
        m=model,
    ).scalar_one()
    section = sql(
        "INSERT INTO sections (document_id, ordinal, heading, content)"
        " VALUES (:d, 0, 'Notes', 'notes') RETURNING id",
        d=document,
    ).scalar_one()
    for i, text in enumerate(texts):
        sql(
            "INSERT INTO chunks (section_id, ordinal, context_header, content, embedding)"
            " VALUES (:s, :o, 'Notes', :c, CAST(:v AS vector))",
            s=section,
            o=i,
            c=text,
            v=str([float(v) for v in FAKE.embed_query(text)]),
        )
    return document


def test_needs_a_login(client) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(f"{URL}/stream").status_code == 401


@pytest.mark.parametrize("role", ["user", "executive"])
@pytest.mark.parametrize("suffix", ["", "/stream"])
def test_nonadmins_cannot_access_even_a_cached_public_map(client, sql, monkeypatch, role, suffix):
    admin = login(client, sql, "admin@example.com", role="admin")
    jane = login(client, sql, "jane@example.com", role=role)
    add_chunks(sql, add_employee(sql, "Bob Reynolds"), ["soft clay"])
    assert client.get(URL, headers=admin).status_code == 200
    compute = AsyncMock()
    monkeypatch.setattr(projection, "embedding_map", compute)
    response = client.get(URL + suffix, headers=jane)
    assert response.status_code == 403
    assert response.json() == {"detail": "Only admins can do that"}
    compute.assert_not_awaited()


def service_map(client, settings, viewer, group_by="employee"):
    """Exercise projection's permission filters directly; HTTP access is admin-only."""

    async def compute():
        sessions = app.dependency_overrides[get_sessionmaker]()
        async with sessions() as db:
            user = await db.get(User, viewer)
            return asdict(await projection.embedding_map(db, user, settings, group_by))

    return client.portal.call(compute)


def test_map_respects_document_access_and_separates_cached_viewers(
    client, sql, settings
) -> None:
    login(client, sql, "boss@example.com", role="admin")
    login(client, sql, "jane@example.com")
    login(client, sql, "lee@example.com")
    viewer = user_id(sql, "jane@example.com")
    bob = add_employee(sql, "Bob Reynolds")
    own = add_employee(sql, "Jane")
    sql("UPDATE employees SET user_id = :u WHERE id = :e", u=viewer, e=own)
    add_chunks(sql, bob, ["public"])
    for name in ["private", "uploaded", "granted", "own"]:
        doc = add_chunks(sql, own if name == "own" else bob, [name])
        sql("UPDATE documents SET confidentiality = 'private' WHERE id = :d", d=doc)
        if name == "uploaded":
            sql("UPDATE documents SET uploaded_by = :u WHERE id = :d", u=viewer, d=doc)
        elif name == "granted":
            sql(
                "INSERT INTO document_access (document_id, user_id) VALUES (:d, :u)",
                d=doc,
                u=viewer,
            )

    def previews(email):
        body = service_map(client, settings, user_id(sql, email))
        return {p["text_preview"] for p in body["points"]}

    assert previews("boss@example.com") == {"public", "private", "uploaded", "granted", "own"}
    assert previews("jane@example.com") == {"public", "uploaded", "granted", "own"}
    assert previews("lee@example.com") == {"public"}
    assert previews("jane@example.com") == {"public", "uploaded", "granted", "own"}


def test_permission_changes_invalidate_cache_even_when_count_and_newest_match(
    client, sql, settings
) -> None:
    login(client, sql, "jane@example.com")
    bob = add_employee(sql, "Bob Reynolds")
    first = add_chunks(sql, bob, ["first"])
    second = add_chunks(sql, bob, ["second"])
    add_chunks(sql, bob, ["newest"])
    sql("UPDATE documents SET confidentiality = 'private' WHERE id = :d", d=second)
    viewer = user_id(sql, "jane@example.com")
    assert {
        p["text_preview"] for p in service_map(client, settings, viewer)["points"]
    } == {
        "first",
        "newest",
    }
    sql("UPDATE documents SET confidentiality = 'private' WHERE id = :d", d=first)
    sql("UPDATE documents SET confidentiality = 'public' WHERE id = :d", d=second)
    assert {
        p["text_preview"] for p in service_map(client, settings, viewer)["points"]
    } == {
        "second",
        "newest",
    }


def test_admins_get_3d_points_by_persona(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    add_chunks(sql, add_employee(sql, "Bob Reynolds"), [f"clay note {i}" for i in range(12)])
    add_chunks(sql, add_employee(sql, "Ana Ortiz"), ["x" * 500] + [f"pile {i}" for i in range(11)])

    response = client.get(URL, headers=boss)
    assert response.status_code == 200
    body = response.json()
    assert body["truncated"] is False
    assert body["group_by"] == "employee"
    points = body["points"]
    assert len(points) == 24
    assert {p["category"] for p in points} == {"Bob Reynolds", "Ana Ortiz"}
    for point in points:
        # only the light fields, never the vector
        assert set(point) == {"id", "x", "y", "z", "category", "text_preview"}
        assert all(math.isfinite(point[axis]) for axis in "xyz")
        assert len(point["text_preview"]) <= projection.PREVIEW_CHARS


def test_tiny_and_empty_maps_work(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    assert client.get(URL, headers=boss).json() == {
        "points": [],
        "truncated": False,
        "group_by": "employee",
    }
    add_chunks(sql, add_employee(sql, "Bob Reynolds"), ["one", "two"])
    assert len(client.get(URL, headers=boss).json()["points"]) == 2


def test_other_embedding_models_are_left_out(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = add_employee(sql, "Bob Reynolds")
    add_chunks(sql, bob, ["current"])
    add_chunks(sql, bob, ["old"], model="older-model")
    points = client.get(URL, headers=boss).json()["points"]
    assert [p["text_preview"] for p in points] == ["current"]


def test_caps_the_number_of_points(client, sql, settings) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    add_chunks(sql, add_employee(sql, "Bob Reynolds"), ["a", "b", "c"])
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={"embedding_map_max_points": 2}
    )
    body = client.get(URL, headers=boss).json()
    assert len(body["points"]) == 2
    assert body["truncated"] is True


def test_reuses_the_layout_until_chunks_change(client, sql, monkeypatch) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = add_employee(sql, "Bob Reynolds")
    add_chunks(sql, bob, ["a", "b"])
    calls = []
    real = projection.project

    def counted(vectors, *args):
        calls.append(len(vectors))
        return real(vectors, *args)

    monkeypatch.setattr(projection, "project", counted)
    client.get(URL, headers=boss)
    client.get(URL, headers=boss)
    assert calls == [2]
    add_chunks(sql, bob, ["c"])
    assert len(client.get(URL, headers=boss).json()["points"]) == 3
    assert calls == [2, 3]


def add_persona(sql, name: str, *documents: int) -> int:
    persona = sql("INSERT INTO personas (name) VALUES (:n) RETURNING id", n=name).scalar_one()
    for document in documents:
        sql(
            "INSERT INTO persona_sources (persona_id, document_id) VALUES (:p, :d)",
            p=persona,
            d=document,
        )
    return persona


def test_groups_by_persona_on_the_same_layout(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = add_chunks(sql, add_employee(sql, "Bob Reynolds"), [f"clay {i}" for i in range(6)])
    ana = add_chunks(sql, add_employee(sql, "Ana Ortiz"), [f"pile {i}" for i in range(6)])
    add_chunks(sql, add_employee(sql, "Lee Park"), [f"unused {i}" for i in range(3)])
    add_persona(sql, "Geotech Team", bob, ana)
    add_persona(sql, "Bob", bob)

    by_employee = client.get(URL, headers=boss).json()["points"]
    body = client.get(URL, params={"group_by": "persona"}, headers=boss).json()
    assert body["group_by"] == "persona"
    points = body["points"]
    # bob's chunks show under both personas, lee's chunks belong to none
    assert sorted(p["category"] for p in points) == ["Bob"] * 6 + ["Geotech Team"] * 12
    assert not any(p["text_preview"].startswith("unused") for p in points)
    where = {p["id"]: (p["x"], p["y"], p["z"]) for p in by_employee}
    assert all(where[p["id"]] == (p["x"], p["y"], p["z"]) for p in points)


def test_persona_grouping_hides_private_and_unpublished_personas(
    client, sql, settings
) -> None:
    login(client, sql, "jane@example.com")
    login(client, sql, "boss@example.com", role="admin")
    document = add_chunks(sql, add_employee(sql, "Bob Reynolds"), ["public"])
    seed_persona(sql, "Published", sources=[document])
    hidden = seed_persona(sql, "Private", visibility="private", sources=[document])
    seed_persona(sql, "Draft", published=False, sources=[document])

    def categories(email):
        body = service_map(client, settings, user_id(sql, email), "persona")
        return {p["category"] for p in body["points"]}

    assert categories("boss@example.com") == {"Published", "Private", "Draft"}
    assert categories("jane@example.com") == {"Published"}
    sql(
        "INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)",
        p=hidden,
        u=user_id(sql, "jane@example.com"),
    )
    assert categories("jane@example.com") == {"Published", "Private"}


def test_rejects_unknown_grouping(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    assert client.get(URL, params={"group_by": "team"}, headers=boss).status_code == 422


def stream_events(client, headers, **params) -> list[dict]:
    with client.stream("GET", f"{URL}/stream", params=params, headers=headers) as response:
        assert response.status_code == 200
        text = "".join(response.iter_text())
    lines = [line for line in text.split("\n") if line.startswith("data:")]
    return [json.loads(line[len("data:") :]) for line in lines]


def test_stream_reports_progress_then_the_map(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = add_chunks(sql, add_employee(sql, "Bob Reynolds"), [f"clay {i}" for i in range(8)])
    add_persona(sql, "Bob", bob)

    events = stream_events(client, boss, group_by="persona")
    progress = [e for e in events if e["type"] == "progress"]
    assert progress[-1] == {"type": "progress", "stage": "done", "progress": 1.0}
    fractions = [e["progress"] for e in progress]
    assert fractions == sorted(fractions)
    assert events[-1]["type"] == "result"
    assert events[-1]["map"]["group_by"] == "persona"
    assert len(events[-1]["map"]["points"]) == 8


def test_admins_can_stream_the_map(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="admin")
    add_chunks(sql, add_employee(sql, "Bob Reynolds"), ["soft clay"])
    events = stream_events(client, jane)
    assert events[-1]["type"] == "result"
    assert [p["text_preview"] for p in events[-1]["map"]["points"]] == ["soft clay"]


def test_losing_the_admin_role_blocks_both_endpoints_with_the_same_token(client, sql):
    admin = login(client, sql, "admin@example.com", role="admin")
    assert client.get(URL, headers=admin).status_code == 200
    sql("UPDATE users SET role = 'user' WHERE email = 'admin@example.com'")
    assert client.get(URL, headers=admin).status_code == 403
    assert client.get(URL + "/stream", headers=admin).status_code == 403


def test_stream_reports_failures(client, sql, monkeypatch) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    add_chunks(sql, add_employee(sql, "Bob Reynolds"), ["a", "b", "c", "d", "e"])

    def broken(vectors, *args):
        raise RuntimeError("umap exploded")

    monkeypatch.setattr(projection, "project", broken)
    events = stream_events(client, boss)
    assert events[-1] == {"type": "error", "message": "Could not compute the embedding map."}
