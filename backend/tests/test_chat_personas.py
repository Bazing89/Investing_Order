"""Telling saved chats apart by persona: the Recents filter (GET /api/chats?persona=) and the
list of who your chats are with (GET /api/chats/personas)."""

import uuid

from tests.test_chats import ask, user_id
from tests.test_documents import login
from tests.test_personas import add_persona, grant, record_searches


def chat_with(client, headers, question: str, persona: int | None = None) -> uuid.UUID:
    chat = uuid.uuid4()
    extra = {"persona_id": persona} if persona else {}
    assert ask(client, headers, question, chat, **extra).status_code == 200
    return chat


def titles(client, headers, **params) -> list[str]:
    response = client.get("/api/chats", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


def test_recents_can_be_narrowed_to_one_persona_or_to_all_documents(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    record_searches([])
    ana, raj = add_persona(sql, "Ana"), add_persona(sql, "Raj")
    chat_with(client, bob, "Ana one", ana)
    chat_with(client, bob, "Everything", None)
    chat_with(client, bob, "Raj one", raj)
    chat_with(client, bob, "Ana two", ana)

    assert titles(client, bob) == ["Ana two", "Raj one", "Everything", "Ana one"]
    assert titles(client, bob, persona=ana) == ["Ana two", "Ana one"]
    assert titles(client, bob, persona="none") == ["Everything"]
    # it works with search and paging like the rest of the list
    assert titles(client, bob, persona=ana, q="two") == ["Ana two"]
    first = client.get("/api/chats", headers=bob, params={"persona": ana, "limit": 1}).json()
    assert [i["title"] for i in first["items"]] == ["Ana two"]
    rest = {"persona": ana, "before": first["next_cursor"]}
    assert titles(client, bob, **rest) == ["Ana one"]


def test_a_bad_persona_filter_is_rejected(client, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    for bad in ("0", "-1", "abc", "1;drop", "None"):
        assert client.get("/api/chats", headers=bob, params={"persona": bad}).status_code == 422


def test_it_lists_who_your_chats_are_with_most_recent_first(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    record_searches([])
    # one person or a team, for the sidebar's icon. someone else's individual persona needs a
    # grant to be seen (persona_access.persona_visible_to); team personas are shared with everyone
    ana = add_persona(sql, "Ana Ruiz", kind="individual")
    grant(sql, ana, user_id(sql, "bob@example.com"))
    raj = add_persona(sql, "Raj Patel", kind="team")
    chat_with(client, bob, "Ana one", ana)
    chat_with(client, bob, "Everything", None)
    chat_with(client, bob, "Ana two", ana)
    chat_with(client, bob, "Raj one", raj)

    assert client.get("/api/chats/personas", headers=bob).json() == [
        {"persona_id": raj, "name": "Raj Patel", "kind": "team", "chats": 1},
        {"persona_id": ana, "name": "Ana Ruiz", "kind": "individual", "chats": 2},
        {"persona_id": None, "name": None, "kind": None, "chats": 1},
    ]


def test_it_only_counts_your_own_chats(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    jane = login(client, sql, "jane@example.com")
    record_searches([])
    ana = add_persona(sql, "Ana")
    chat_with(client, jane, "Jane's", ana)
    chat_with(client, bob, "Bob's", None)

    assert client.get("/api/chats/personas", headers=bob).json() == [
        {"persona_id": None, "name": None, "kind": None, "chats": 1}
    ]
    assert titles(client, bob, persona=ana) == []


def test_a_persona_you_lost_access_to_keeps_its_chats_but_not_its_name(client, reply, sql) -> None:
    bob = login(client, sql, "bob@example.com")
    record_searches([])
    private = add_persona(sql, "Private P", visibility="private")
    grant(sql, private, user_id(sql, "bob@example.com"))
    chat_with(client, bob, "Before", private)
    assert client.get("/api/chats/personas", headers=bob).json()[0]["name"] == "Private P"

    # access revoked, then renamed: Bob still sees his chats grouped, but no name or kind, like the
    # 404 he gets for the persona itself, so a later rename never reaches him
    sql("DELETE FROM persona_grants WHERE persona_id = :p", p=private)
    sql("UPDATE personas SET name = 'Secret new name' WHERE id = :p", p=private)
    assert client.get("/api/chats/personas", headers=bob).json() == [
        {"persona_id": private, "name": None, "kind": None, "chats": 1}
    ]
    assert titles(client, bob, persona=private) == ["Before"]


def test_chats_without_saved_messages_arent_counted(client, reply, sql) -> None:
    # a chat whose first turn failed before saving is hidden from Recents, so it isn't counted
    bob = login(client, sql, "bob@example.com")
    record_searches([])
    ana = add_persona(sql, "Ana")
    chat_with(client, bob, "Saved", ana)
    sql(
        "INSERT INTO chat_conversations (id, user_id, title, message_count, persona_id)"
        " VALUES (:i, :u, 'Empty', 0, :p)",
        i=uuid.uuid4(),
        u=user_id(sql, "bob@example.com"),
        p=ana,
    )

    assert client.get("/api/chats/personas", headers=bob).json() == [
        {"persona_id": ana, "name": "Ana", "kind": "team", "chats": 1}
    ]


def test_personas_needs_login(client) -> None:
    assert client.get("/api/chats/personas").status_code == 401
