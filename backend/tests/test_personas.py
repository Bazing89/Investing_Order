"""Persona directory, source access and persona chats (LAN-58, LAN-88). Personas are seeded
straight into the database here; creating them through the api is in test_persona_lifecycle."""

import asyncio
import sys
import uuid

import httpx

from app.core.config import get_settings
from app.main import app
from app.models import User
from app.services.ChatStorage import conversations
from app.services.retrieval import Source, get_search
from tests.test_chats import add_employee, ask, count, user_id
from tests.test_documents import PDF, login, storage_root, upload  # noqa: F401 (fixture)


# embedded with the model the app searches with, like a document the pipeline indexed
def add_doc(sql, employee: int, confidentiality: str = "public", status: str = "indexed") -> int:
    return sql(
        "INSERT INTO documents"
        " (employee_id, filename, title, raw_path, confidentiality, status, embedding_model)"
        " VALUES (:e, 'notes.md', 'Notes', 'uploads/x.md', :c, :s, :m) RETURNING id",
        e=employee,
        c=confidentiality,
        s=status,
        m=get_settings().embed_model,
    ).scalar_one()


def add_persona(
    sql,
    name: str,
    owner=None,
    published: bool = True,
    visibility: str = "public",
    contributors=(),
    sources=(),
    kind: str = "team",  # what everyone can see when it's public (services/roles.py)
) -> int:
    persona = sql(
        "INSERT INTO personas (name, owner_id, visibility, kind) VALUES (:n, :o, :v, :k)"
        " RETURNING id",
        n=name,
        o=owner,
        v=visibility,
        k=kind,
    ).scalar_one()
    if published:
        # published means it points at an approved revision (personas_published_has_revision)
        revision = sql(
            "INSERT INTO persona_revisions (persona_id, number, status, submitted_at, reviewed_at)"
            " VALUES (:p, 1, 'approved', now(), now()) RETURNING id",
            p=persona,
        ).scalar_one()
        sql(
            "UPDATE personas SET published_revision_id = :r, published_at = now() WHERE id = :p",
            r=revision,
            p=persona,
        )
    for employee in contributors:
        sql("INSERT INTO persona_contributors VALUES (:p, :e)", p=persona, e=employee)
    for document in sources:
        sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    return persona


def grant(sql, persona: int, user) -> None:
    sql("INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)", p=persona, u=user)


def names(client, headers) -> list[str]:
    response = client.get("/api/personas", headers=headers)
    assert response.status_code == 200
    return [p["name"] for p in response.json()]


# directory


def test_colleagues_only_see_published_public_personas(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    owner = user_id(sql, "jane@example.com")
    add_persona(sql, "Public", owner)
    add_persona(sql, "Draft", owner, published=False)
    add_persona(sql, "Private", owner, visibility="private")

    assert names(client, bob) == ["Public"]
    # the owner sees all of them, drafts included, and may manage them
    listed = client.get("/api/personas", headers=jane).json()
    assert [(p["name"], p["published"], p["can_manage"]) for p in listed] == [
        ("Draft", False, True),
        ("Private", True, True),
        ("Public", True, True),
    ]


def test_a_grant_shows_a_private_persona_but_not_a_draft(client, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    private = add_persona(sql, "Private", visibility="private")
    draft = add_persona(sql, "Draft", visibility="private", published=False)
    assert names(client, bob) == []

    grant(sql, private, user_id(sql, "bob@example.com"))
    grant(sql, draft, user_id(sql, "bob@example.com"))
    assert names(client, bob) == ["Private"]
    assert client.get("/api/personas", headers=bob).json()[0]["can_manage"] is False


def test_the_person_behind_a_persona_sees_its_draft(client, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    profile = add_employee(sql, "Bob")
    sql(
        "UPDATE employees SET user_id = :u WHERE id = :e",
        u=user_id(sql, "bob@example.com"),
        e=profile,
    )
    add_persona(sql, "Bob's draft", published=False, contributors=[profile])

    persona = client.get("/api/personas", headers=bob).json()[0]
    assert persona["name"] == "Bob's draft"
    assert [c["full_name"] for c in persona["contributors"]] == ["Bob"]
    # seeing it isn't managing it: that's the owner's or an admin's job
    assert persona["can_manage"] is False


def test_admins_see_and_manage_everything(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    add_persona(sql, "Private draft", visibility="private", published=False)

    listed = client.get("/api/personas", headers=admin).json()
    assert [(p["name"], p["can_manage"]) for p in listed] == [("Private draft", True)]


def test_someone_elses_private_persona_is_404_like_a_missing_one(client, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    hidden = add_persona(sql, "Hidden", visibility="private")
    draft = add_persona(sql, "Draft", published=False)

    for persona in (hidden, draft, 999999):
        for path in (f"/api/personas/{persona}", f"/api/personas/{persona}/documents"):
            response = client.get(path, headers=bob)
            assert response.status_code == 404
            assert response.json() == {"detail": "Persona not found"}


def test_personas_need_login(client) -> None:
    assert client.get("/api/personas").status_code == 401
    assert client.get("/api/personas/1").status_code == 401


# sources and readiness


def test_a_shared_persona_never_opens_its_private_sources(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    profile = add_employee(sql, "Jane")
    sql(
        "UPDATE employees SET user_id = :u WHERE id = :e",
        u=user_id(sql, "jane@example.com"),
        e=profile,
    )
    public, private = add_doc(sql, profile), add_doc(sql, profile, "private")
    persona = add_persona(
        sql,
        "Jane",
        user_id(sql, "jane@example.com"),
        visibility="private",
        contributors=[profile],
        sources=[public, private],
    )
    grant(sql, persona, user_id(sql, "bob@example.com"))

    def documents(headers) -> list[int]:
        return [
            d["id"]
            for d in client.get(f"/api/personas/{persona}/documents", headers=headers).json()
        ]

    # jane's own profile: she reads both. bob was granted the persona, not her private file
    assert sorted(documents(jane)) == sorted([public, private])
    assert documents(bob) == [public]
    assert client.get(f"/api/personas/{persona}", headers=bob).json()["source_count"] == 1
    assert client.get(f"/api/documents/{private}/download", headers=bob).status_code == 404


def test_readiness_counts_searchable_sources(client, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    employee = add_employee(sql, "Ana")
    indexed, processing = add_doc(sql, employee), add_doc(sql, employee, status="processing")
    # embedded with an older model: the search skips it until it's indexed again
    old_model = add_doc(sql, employee)
    sql("UPDATE documents SET embedding_model = 'an-older-model' WHERE id = :d", d=old_model)
    ready = add_persona(sql, "Ready", sources=[indexed, processing, old_model])
    waiting = add_persona(sql, "Waiting", sources=[processing])

    by_id = {p["id"]: p for p in client.get("/api/personas", headers=bob).json()}
    assert (by_id[ready]["source_count"], by_id[ready]["indexed_count"], by_id[ready]["ready"]) == (
        3,
        1,
        True,
    )
    assert (by_id[waiting]["indexed_count"], by_id[waiting]["ready"]) == (0, False)


def test_deleting_a_document_removes_it_from_its_personas(client, sql, storage_root) -> None:  # noqa: F811
    jane = login(client, sql, "jane@example.com")
    doc = upload(client, jane, PDF).json()[0]
    persona = add_persona(sql, "Jane", user_id(sql, "jane@example.com"), sources=[doc["id"]])

    assert client.delete(f"/api/documents/{doc['id']}", headers=jane).status_code == 204
    assert client.get(f"/api/personas/{persona}/documents", headers=jane).json() == []
    assert count(sql, "persona_sources") == 0


# chat


def test_chat_with_a_persona_you_cannot_see_is_404_and_saves_nothing(client, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    hidden = add_persona(sql, "Hidden", visibility="private")

    response = ask(client, bob, "What depth?", persona_id=hidden)
    assert response.status_code == 404
    assert response.json() == {"detail": "Persona not found"}
    assert count(sql, "chat_conversations") == 0


# a search stand-in that records which persona each turn searched
def record_searches(asked: list) -> None:
    async def fake_search(user: User, question: str, employee_id, persona_id=None):
        asked.append(persona_id)
        return [Source(1, 0.9, 1, "a.md", "Risks", "Soft clay.", "Ana")]

    app.dependency_overrides[get_search] = lambda: fake_search


def test_later_turns_keep_the_chats_persona(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Ana")
    chat, asked = uuid.uuid4(), []
    record_searches(asked)

    assert ask(client, bob, "Why?", chat, persona_id=persona).status_code == 200
    # the client forgot persona_id: still the persona's documents, never all of them
    assert ask(client, bob, "And then?", chat).status_code == 200
    # sending the same persona again on every turn (what the frontend does) is fine too
    assert ask(client, bob, "And after?", chat, persona_id=persona).status_code == 200
    assert asked == [persona, persona, persona]

    assert sql("SELECT persona_id FROM chat_conversations").scalars().all() == [persona]
    assert client.get("/api/chats", headers=bob).json()["items"][0]["persona_id"] == persona
    assert client.get(f"/api/chats/{chat}", headers=bob).json()["persona_id"] == persona


def test_someone_elses_chat_id_is_404_whatever_persona_you_send(client, reply, sql) -> None:
    alice = login(client, sql, "alice@example.com")
    bob = login(client, sql, "bob@example.com")
    ana, sam = add_persona(sql, "Ana"), add_persona(sql, "Sam")
    chat = uuid.uuid4()
    record_searches([])
    assert ask(client, alice, "Why?", chat, persona_id=ana).status_code == 200

    # never a 409, which would tell bob alice's chat exists and which persona it's with
    for persona in (ana, sam, None):
        extra = {"persona_id": persona} if persona else {}
        response = ask(client, bob, "Mine now?", chat, **extra)
        assert (response.status_code, response.json()) == (
            404,
            {"detail": "Conversation not found"},
        )


def test_a_chat_cannot_switch_persona(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    ana, sam = add_persona(sql, "Ana"), add_persona(sql, "Sam")
    with_ana, without, asked = uuid.uuid4(), uuid.uuid4(), []
    record_searches(asked)
    assert ask(client, bob, "Why?", with_ana, persona_id=ana).status_code == 200
    assert ask(client, bob, "Why?", without).status_code == 200

    # neither switching personas nor adding one to an all-documents chat
    for chat, persona in ((with_ana, sam), (without, ana)):
        response = ask(client, bob, "And Sam?", chat, persona_id=persona)
        assert response.status_code == 409
        assert response.json() == {"detail": "This chat is with a different persona"}
    assert asked == [ana, None]
    assert count(sql, "chat_messages") == 4  # two saved turns, the refused ones saved nothing


def test_a_revoked_persona_stops_answering_in_its_chat(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Private", visibility="private")
    grant(sql, persona, user_id(sql, "bob@example.com"))
    chat, asked = uuid.uuid4(), []
    record_searches(asked)
    assert ask(client, bob, "Why?", chat, persona_id=persona).status_code == 200

    sql("DELETE FROM persona_grants")
    response = ask(client, bob, "And then?", chat)
    assert response.status_code == 404
    assert response.json() == {"detail": "Persona not found"}
    assert asked == [persona]  # never searched after the revoke
    assert count(sql, "chat_messages") == 2
    # the chat itself is still bob's to reopen, with what he was shown before
    reopened = client.get(f"/api/chats/{chat}", headers=bob)
    assert reopened.status_code == 200
    assert len(reopened.json()["messages"]) == 2


# sends requests at the same moment, like a double click or two people clicking together.
# each request is (method, url, headers, json body or None); returns the status codes in order
def at_once(*requests) -> list[int]:
    async def send() -> list[int]:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as browser:
            sent = [browser.request(m, url, headers=h, json=body) for m, url, h, body in requests]
            return [r.status_code for r in await asyncio.gather(*sent)]

    loop = {"loop_factory": asyncio.SelectorEventLoop} if sys.platform == "win32" else {}
    return asyncio.run(send(), **loop)


def test_two_first_turns_of_a_new_chat_cannot_pick_different_personas(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    ana, sam = add_persona(sql, "Ana"), add_persona(sql, "Sam")
    chat, asked = str(uuid.uuid4()), []
    record_searches(asked)

    def first_turn(persona: int) -> tuple:
        question = {"role": "user", "content": "Why?"}
        return (
            "POST",
            "/api/chat",
            bob,
            {"messages": [question], "conversation_id": chat, "persona_id": persona},
        )

    # the chat keeps whichever persona was saved first, the other turn is refused unsearched
    assert sorted(at_once(first_turn(ana), first_turn(sam))) == [200, 409]
    saved = sql("SELECT persona_id FROM chat_conversations").scalar_one()
    assert asked == [saved]


def test_a_failed_first_turn_leaves_no_chat_stuck_with_its_persona(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    ana, sam = add_persona(sql, "Ana"), add_persona(sql, "Sam")
    secret = add_doc(sql, add_employee(sql, "Carol"), "private")
    chat, asked = uuid.uuid4(), []
    record_searches(asked)

    # a document bob can't see is a 404 before anything is saved, so the chat isn't tied to ana
    response = ask(client, bob, "Why?", chat, persona_id=ana, document_ids=[secret])
    assert response.status_code == 404
    assert count(sql, "chat_conversations") == 0
    # trying again in the same chat with another persona works
    assert ask(client, bob, "Why?", chat, persona_id=sam).status_code == 200
    assert asked == [sam]


def test_a_failed_save_still_refuses_a_chat_with_another_persona(
    client, reply, sql, monkeypatch
) -> None:
    bob = login(client, sql, "bob@example.com")
    ana, sam = add_persona(sql, "Ana"), add_persona(sql, "Sam")
    chat, asked = uuid.uuid4(), []
    record_searches(asked)
    real_claim = conversations.claim

    # bob's other tab saves this new chat with ana first, then this turn's own save fails
    async def other_tab_then_fail(db, conversation_id, owner, question, model, **options):
        await real_claim(db, conversation_id, owner, "other tab", model, persona_id=ana)
        raise RuntimeError("history write failed")

    monkeypatch.setattr(conversations, "claim", other_tab_then_fail)
    response = ask(client, bob, "Why?", chat, persona_id=sam)
    assert (response.status_code, response.json()) == (
        409,
        {"detail": "This chat is with a different persona"},
    )
    assert asked == []  # refused before searching anything
