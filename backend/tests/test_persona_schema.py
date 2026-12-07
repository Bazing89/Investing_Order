"""Schema rules from the 20261117_personas migration: personas, their contributors and
approved sources (LAN-90), reviewed revisions, grants and chat attribution (LAN-91)."""

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from tests.test_db_schema import migrate


@pytest.fixture
def user_id(sql, clean_tables):
    return sql(
        "INSERT INTO users (email, hashed_password) VALUES ('t@example.com', 'x') RETURNING user_id"
    ).scalar_one()


def employee(sql, name: str) -> int:
    return sql("INSERT INTO employees (full_name) VALUES (:n) RETURNING id", n=name).scalar_one()


def document(sql, employee_id: int) -> int:
    return sql(
        "INSERT INTO documents (employee_id, filename, title, raw_path) "
        "VALUES (:e, 'a.pdf', 'A', '/raw/a.pdf') RETURNING id",
        e=employee_id,
    ).scalar_one()


def persona(sql, name: str = "Geotech", **columns) -> int:
    names = ", ".join(["name", *columns])
    values = ", ".join([":name", *(f":{c}" for c in columns)])
    return sql(
        f"INSERT INTO personas ({names}) VALUES ({values}) RETURNING id", name=name, **columns
    ).scalar_one()


def revision(sql, persona_id: int, number: int = 1, status: str = "draft", **columns) -> int:
    if status != "draft":
        columns.setdefault("submitted_at", "now()")
    if status in ("approved", "rejected"):
        columns.setdefault("reviewed_at", "now()")
    extra = "".join(f", {c}" for c in columns)
    values = "".join(f", {v}" for v in columns.values())
    return sql(
        f"INSERT INTO persona_revisions (persona_id, number, status{extra}) "
        f"VALUES (:p, :n, :s{values}) RETURNING id",
        p=persona_id,
        n=number,
        s=status,
    ).scalar_one()


def publish(sql, persona_id: int, revision_id: int) -> None:
    sql(
        "UPDATE personas SET published_revision_id = :r, published_at = now() WHERE id = :p",
        p=persona_id,
        r=revision_id,
    )


def after_restart(test_database_url: str, statement: str, **params):
    """Read with a brand new engine, the way the app sees the data after it restarts."""
    engine = create_engine(test_database_url)
    try:
        with engine.connect() as conn:
            return conn.execute(text(statement), params).all()
    finally:
        engine.dispose()


# --- personas ---


def test_deleting_the_owner_keeps_the_persona(sql, user_id) -> None:
    persona(sql, owner_id=user_id)
    sql("DELETE FROM users WHERE user_id = :u", u=user_id)
    assert sql("SELECT owner_id FROM personas").scalar_one() is None


# --- contributors and sources (LAN-90) ---


def test_two_employees_can_contribute_to_one_team_persona(sql, clean_tables) -> None:
    team = persona(sql, "Tunnels", kind="team")
    ana, bob = employee(sql, "Ana"), employee(sql, "Bob")
    for e in (ana, bob):
        sql("INSERT INTO persona_contributors VALUES (:p, :e)", p=team, e=e)
    contributors = sql(
        "SELECT e.full_name FROM persona_contributors c JOIN employees e ON e.id = c.employee_id "
        "WHERE c.persona_id = :p ORDER BY 1",
        p=team,
    ).scalars()
    assert list(contributors) == ["Ana", "Bob"]
    with pytest.raises(IntegrityError, match="persona_contributors_pkey"):
        sql("INSERT INTO persona_contributors VALUES (:p, :e)", p=team, e=ana)


def test_a_source_is_included_only_once_per_persona(sql, clean_tables) -> None:
    first, second = persona(sql, "One"), persona(sql, "Two")
    doc = document(sql, employee(sql, "Ana"))
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=first, d=doc)
    with pytest.raises(IntegrityError, match="persona_sources_pkey"):
        sql("INSERT INTO persona_sources VALUES (:p, :d)", p=first, d=doc)
    # another persona can still use it
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=second, d=doc)
    assert sql("SELECT count(*) FROM persona_sources").scalar_one() == 2


def test_deleting_a_document_or_employee_removes_it_from_personas(sql, clean_tables) -> None:
    p, e = persona(sql), employee(sql, "Ana")
    doc = document(sql, e)
    sql("INSERT INTO persona_contributors VALUES (:p, :e)", p=p, e=e)
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=p, d=doc)
    sql("DELETE FROM documents WHERE id = :d", d=doc)
    assert sql("SELECT count(*) FROM persona_sources").scalar_one() == 0
    sql("DELETE FROM employees WHERE id = :e", e=e)
    assert sql("SELECT count(*) FROM persona_contributors").scalar_one() == 0
    assert sql("SELECT count(*) FROM personas").scalar_one() == 1


# --- revisions and review (LAN-91) ---


def test_revision_numbers_are_unique_per_persona(sql, clean_tables) -> None:
    first, second = persona(sql, "One"), persona(sql, "Two")
    revision(sql, first, 1, "approved")
    revision(sql, second, 1)
    with pytest.raises(IntegrityError, match="persona_revisions_number_unique"):
        revision(sql, first, 1)
    with pytest.raises(IntegrityError, match="persona_revisions_number_positive"):
        revision(sql, first, 0)


def test_only_one_revision_is_open_at_a_time(sql, clean_tables) -> None:
    p = persona(sql)
    revision(sql, p, 1, "in_review")
    with pytest.raises(IntegrityError, match="persona_revisions_one_open_idx"):
        revision(sql, p, 2)
    sql("UPDATE persona_revisions SET status = 'rejected', reviewed_at = now()")
    revision(sql, p, 2)


def test_review_times_match_the_status(sql, clean_tables) -> None:
    p = persona(sql)
    with pytest.raises(IntegrityError, match="persona_revisions_reviewed_has_time"):
        revision(sql, p, 1, "approved", reviewed_at="NULL")
    with pytest.raises(IntegrityError, match="persona_revisions_reviewed_has_time"):
        revision(sql, p, 1, "draft", reviewed_at="now()")
    with pytest.raises(IntegrityError, match="persona_revisions_submitted_has_time"):
        revision(sql, p, 1, "in_review", submitted_at="NULL")


def test_a_persona_publishes_one_of_its_own_revisions(sql, clean_tables) -> None:
    mine, other = persona(sql, "Mine"), persona(sql, "Other")
    approved = revision(sql, mine, 1, "approved")
    theirs = revision(sql, other, 1, "approved")
    with pytest.raises(IntegrityError, match="personas_published_revision_fkey"):
        publish(sql, mine, theirs)
    with pytest.raises(IntegrityError, match="personas_published_has_revision"):
        sql("UPDATE personas SET published_at = now() WHERE id = :p", p=mine)
    publish(sql, mine, approved)
    # the published revision can't be deleted out from under the persona
    with pytest.raises(IntegrityError, match="personas_published_revision_fkey"):
        sql("DELETE FROM persona_revisions WHERE id = :r", r=approved)


def test_editing_a_draft_keeps_the_published_revision(sql, clean_tables, test_database_url) -> None:
    p = persona(sql)
    live = revision(sql, p, 1, "approved")
    sql("UPDATE persona_revisions SET profile = 'Answers about clay.' WHERE id = :r", r=live)
    publish(sql, p, live)
    draft = revision(sql, p, 2)
    sql(
        "UPDATE persona_revisions SET profile = 'Answers about clay and rock.', "
        "updated_at = now() WHERE id = :r",
        r=draft,
    )

    rows = after_restart(
        test_database_url,
        "SELECT r.number, r.status::text, r.profile, r.id = p.published_revision_id "
        "FROM persona_revisions r JOIN personas p ON p.id = r.persona_id ORDER BY r.number",
    )
    assert [tuple(r) for r in rows] == [
        (1, "approved", "Answers about clay.", True),
        (2, "draft", "Answers about clay and rock.", False),
    ]


def test_deleting_a_persona_removes_its_revisions_sources_and_grants(sql, user_id) -> None:
    p = persona(sql)
    publish(sql, p, revision(sql, p, 1, "approved"))
    revision(sql, p, 2)
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=p, d=document(sql, employee(sql, "A")))
    sql("INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)", p=p, u=user_id)
    sql("DELETE FROM personas WHERE id = :p", p=p)
    for table in ("persona_revisions", "persona_sources", "persona_grants"):
        assert sql(f"SELECT count(*) FROM {table}").scalar_one() == 0


# --- grants (LAN-91) ---


def test_grants_are_unique_and_revocation_persists(sql, user_id, test_database_url) -> None:
    p = persona(sql)
    sql("INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)", p=p, u=user_id)
    with pytest.raises(IntegrityError, match="persona_grants_pkey"):
        sql("INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)", p=p, u=user_id)
    sql("DELETE FROM persona_grants WHERE persona_id = :p AND user_id = :u", p=p, u=user_id)
    assert after_restart(test_database_url, "SELECT * FROM persona_grants") == []


def test_deleting_the_granter_keeps_the_grant(sql, user_id) -> None:
    granter = sql(
        "INSERT INTO users (email, hashed_password) VALUES ('g@example.com', 'x') RETURNING user_id"
    ).scalar_one()
    p = persona(sql)
    sql(
        "INSERT INTO persona_grants (persona_id, user_id, granted_by) VALUES (:p, :u, :g)",
        p=p,
        u=user_id,
        g=granter,
    )
    sql("DELETE FROM users WHERE user_id = :g", g=granter)
    assert sql("SELECT user_id, granted_by FROM persona_grants").one() == (user_id, None)


# --- chat attribution (LAN-91) ---


def chat(sql, user, persona_id=None) -> uuid.UUID:
    return sql(
        "INSERT INTO chat_conversations (id, user_id, title, persona_id) "
        "VALUES (gen_random_uuid(), :u, 'Chat', :p) RETURNING id",
        u=user,
        p=persona_id,
    ).scalar_one()


def test_a_chat_keeps_its_persona_across_a_restart(sql, user_id, test_database_url) -> None:
    p = persona(sql)
    conversation = chat(sql, user_id, p)
    rows = after_restart(
        test_database_url, "SELECT persona_id FROM chat_conversations WHERE id = :c", c=conversation
    )
    assert rows == [(p,)]


def test_deleting_a_persona_keeps_its_chats(sql, user_id) -> None:
    p = persona(sql)
    chat(sql, user_id, p)
    sql("DELETE FROM personas WHERE id = :p", p=p)
    assert sql("SELECT persona_id FROM chat_conversations").one() == (None,)


def test_a_chat_needs_a_real_persona(sql, user_id) -> None:
    with pytest.raises(IntegrityError, match="chat_conversations_persona_id_fkey"):
        chat(sql, user_id, 999999)


@pytest.fixture
def before_personas(test_database_url: str, clean_tables):
    """The schema as it was before 20261117_personas, back at head afterwards."""
    migrate(test_database_url, "20261116_interview_status_enum")
    try:
        yield
    finally:
        migrate(test_database_url, "head")


def test_older_chats_get_no_persona(sql, user_id, test_database_url, before_personas) -> None:
    older = sql(
        "INSERT INTO chat_conversations (id, user_id, title) "
        "VALUES (gen_random_uuid(), :u, 'Old chat') RETURNING id",
        u=user_id,
    ).scalar_one()
    migrate(test_database_url, "head")
    assert sql("SELECT id, persona_id FROM chat_conversations").one() == (older, None)
