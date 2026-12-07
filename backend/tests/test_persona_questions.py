"""Starter questions for a new chat with a persona (services/persona_questions.py). The model is
stood in for, so nothing here calls Azure."""

import pytest

from app.core.config import get_settings
from app.services import persona_questions
from tests.test_chats import add_employee, user_id
from tests.test_documents import login
from tests.test_personas import add_doc, add_persona, grant

VECTOR = "[" + ",".join(["0"] * 1536) + "]"


class Model:
    """Stands in for the model: records each persona it was asked about and replies with
    `reply` (questions, or an exception to raise)."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.reply: list[str] | Exception = [
            "What did John learn from Del Norte?",
            "How does John scope borings?",
        ]

    async def write(self, settings, subject, source) -> list[str]:
        self.calls.append({"subject": subject, "source": source})
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def written(monkeypatch) -> Model:
    model = Model()
    monkeypatch.setattr(persona_questions, "write_questions", model.write)
    monkeypatch.setattr(persona_questions.llm, "azure_key", lambda settings: "key")
    return model


def with_material(sql, persona: int, confidentiality: str = "public") -> int:
    """A profile on its published version and two summaries of one source document (lower level
    first), the way a generated draft and a RAPTOR rebuild leave them. Returns the document."""
    doc = add_doc(sql, add_employee(sql, "John Smith"), confidentiality)
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=doc)
    sql(
        "UPDATE persona_revisions SET profile = 'John led the Del Norte stadium fill.'"
        " WHERE persona_id = :p",
        p=persona,
    )
    for level, text in ((1, "Low level detail about borings."), (2, "Top summary: venue work.")):
        sql(
            "INSERT INTO persona_summaries"
            " (persona_id, level, content, document_ids, embedding, embedding_model)"
            " VALUES (:p, :l, :t, ARRAY[:d]::bigint[], CAST(:v AS vector), :m)",
            p=persona,
            l=level,
            t=text,
            d=doc,
            v=VECTOR,
            m=get_settings().embed_model,
        )
    return doc


def questions(client, headers, persona: int):
    return client.get(f"/api/personas/{persona}/suggested-questions", headers=headers)


def test_they_are_written_from_the_persona_once_and_saved(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona)

    first = questions(client, bob, persona)
    assert first.status_code == 200
    assert first.json() == {"questions": written.reply}
    # the model read the profile, then the summaries from the top of the tree down
    source = written.calls[0]["source"]
    assert "Persona: John Smith" in written.calls[0]["subject"]
    assert source.index("Del Norte stadium") < source.index("Top summary") < source.index("borings")

    # asked again, they come from the database without calling the model
    assert questions(client, bob, persona).json() == first.json()
    assert len(written.calls) == 1


def test_a_republish_or_a_rebuilt_tree_writes_them_again(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona)
    questions(client, bob, persona)

    sql("UPDATE personas SET tree_read_at = now() WHERE id = :p", p=persona)
    written.reply = ["What is John's view on value engineering?"]
    assert questions(client, bob, persona).json()["questions"] == written.reply
    assert len(written.calls) == 2


def test_summaries_of_a_document_its_readers_cannot_open_are_left_out(client, sql, written) -> None:
    # a public persona only reads public documents; this one's source turned private
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona, confidentiality="private")
    questions(client, bob, persona)

    source = written.calls[0]["source"]
    assert "Del Norte stadium" in source  # the published profile was checked when published
    assert "Summary:" not in source


def test_a_paused_persona_has_none_and_never_shows_its_hidden_profile(client, sql, written) -> None:
    # paused because a source turned private: the profile is hidden from bob, so questions
    # written from it would leak it. none, and no model call, saved copy or not
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    doc = with_material(sql, persona, confidentiality="private")
    sql(
        "UPDATE persona_revisions SET source_document_ids = ARRAY[:d]::bigint[]"
        " WHERE persona_id = :p",
        d=doc,
        p=persona,
    )
    questions(client, bob, persona)
    assert len(written.calls) == 1

    sql("UPDATE personas SET paused_at = now() WHERE id = :p", p=persona)
    assert client.get(f"/api/personas/{persona}", headers=bob).json()["profile"] is None
    assert questions(client, bob, persona).json() == {"questions": []}
    assert len(written.calls) == 1

    # unpaused: the saved copy comes back, with no new model call (pausing didn't throw it away)
    sql("UPDATE personas SET paused_at = NULL WHERE id = :p", p=persona)
    assert questions(client, bob, persona).json()["questions"]
    assert len(written.calls) == 1


def test_a_draft_has_none_and_never_asks_the_model(client, sql, written) -> None:
    jane = login(client, sql, "jane@example.com")
    persona = add_persona(sql, "Draft", user_id(sql, "jane@example.com"), published=False)

    assert questions(client, jane, persona).json() == {"questions": []}
    assert written.calls == []


def test_a_persona_you_cannot_see_is_404(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Private", visibility="private")
    with_material(sql, persona)

    assert questions(client, bob, persona).status_code == 404
    assert written.calls == []


def test_nothing_to_write_from_means_no_questions(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Empty")

    assert questions(client, bob, persona).json() == {"questions": []}
    assert written.calls == []


def test_a_failed_model_call_shows_none_and_is_retried_next_time(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona)
    good = written.reply
    written.reply = RuntimeError("Azure is down")

    assert questions(client, bob, persona).json() == {"questions": []}
    saved = sql("SELECT suggested_questions FROM personas WHERE id = :p", p=persona).scalar_one()
    assert saved is None

    written.reply = good
    assert questions(client, bob, persona).json()["questions"] == good


def test_without_azure_settings_there_are_none(client, sql, written, monkeypatch) -> None:
    monkeypatch.setattr(persona_questions.llm, "azure_key", lambda settings: None)
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona)

    assert questions(client, bob, persona).json() == {"questions": []}
    assert written.calls == []


def test_only_usable_questions_are_kept() -> None:
    clean = persona_questions.clean
    long = "Why " + "x" * 200 + "?"
    items = ["  \u201cWhat did John learn?\u201d ", "What did John learn?", "Not a question", long]
    assert clean(items) == ["What did John learn?"]
    assert clean(["A?", "B?\n", "C?", "D?", "E?"]) == ["A?", "B?", "C?", "D?"]


def test_a_reply_with_nothing_usable_is_saved_so_it_isnt_asked_every_time(
    client, sql, written
) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona)
    written.reply = []

    assert questions(client, bob, persona).json() == {"questions": []}
    assert questions(client, bob, persona).json() == {"questions": []}
    assert len(written.calls) == 1


def test_a_draft_with_material_still_has_none(client, sql, written) -> None:
    jane = login(client, sql, "jane@example.com")
    persona = add_persona(sql, "Draft", user_id(sql, "jane@example.com"), published=False)
    with_material(sql, persona)

    assert questions(client, jane, persona).json() == {"questions": []}
    assert written.calls == []


def test_a_rename_or_a_removed_source_writes_them_again(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    doc = with_material(sql, persona)
    questions(client, bob, persona)

    sql("UPDATE personas SET name = 'Johnny Smith' WHERE id = :p", p=persona)
    questions(client, bob, persona)
    assert "Persona: Johnny Smith" in written.calls[-1]["subject"]

    sql("DELETE FROM persona_sources WHERE document_id = :d", d=doc)
    questions(client, bob, persona)
    assert len(written.calls) == 3
    assert "Summary:" not in written.calls[-1]["source"]  # its summaries went with it


def private_doc(sql, employee: int, uploader, confidentiality: str) -> int:
    return sql(
        "INSERT INTO documents (employee_id, uploaded_by, filename, title, raw_path,"
        " confidentiality, status, embedding_model)"
        " VALUES (:e, :u, 'n.md', 'N', 'x', :c, 'indexed', :m) RETURNING id",
        e=employee,
        u=uploader,
        c=confidentiality,
        m=get_settings().embed_model,
    ).scalar_one()


def add_summary(sql, persona: int, doc: int, text: str, model: str | None = None) -> None:
    sql("INSERT INTO persona_sources VALUES (:p, :d) ON CONFLICT DO NOTHING", p=persona, d=doc)
    sql(
        "INSERT INTO persona_summaries"
        " (persona_id, level, content, document_ids, embedding, embedding_model)"
        " VALUES (:p, 2, :t, ARRAY[:d]::bigint[], CAST(:v AS vector), :m)",
        p=persona,
        t=text,
        d=doc,
        v=VECTOR,
        m=model or get_settings().embed_model,
    )


def test_sharing_a_persona_writes_them_again_without_what_new_readers_cant_open(
    client, sql, written
) -> None:
    # written while only Jane could read her persona, they mention her private document
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Jane Doe", owner=owner, visibility="private")
    employee = add_employee(sql, "Jane Doe")
    add_summary(sql, persona, private_doc(sql, employee, owner, "private"), "SECRET merger.")
    add_summary(sql, persona, private_doc(sql, employee, owner, "public"), "Public venue work.")
    questions(client, jane, persona)
    assert "SECRET" in written.calls[0]["source"]

    # shared with Bob (no tree rebuild yet): Bob's view gets fresh questions without it
    sql(
        "INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)",
        p=persona,
        u=user_id(sql, "bob@example.com"),
    )
    questions(client, bob, persona)
    assert len(written.calls) == 2
    assert "SECRET" not in written.calls[1]["source"]
    assert "Public venue work." in written.calls[1]["source"]


def test_summaries_from_another_embedding_model_are_left_out(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    doc = with_material(sql, persona)
    add_summary(sql, persona, doc, "Old model summary.", model="some-older-model")
    questions(client, bob, persona)

    assert "Old model summary." not in written.calls[0]["source"]


def test_a_long_profile_leaves_room_for_summaries(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "John Smith")
    with_material(sql, persona)
    sql("UPDATE persona_revisions SET profile = :t WHERE persona_id = :p", t="x" * 9000, p=persona)
    questions(client, bob, persona)

    source = written.calls[0]["source"]
    assert len(source) <= persona_questions.MATERIAL_CHARS + 100
    assert "Top summary" in source


def subject_for(client, sql, written, kind: str, people: list[tuple[str, str]], **extra) -> str:
    """Who the model is told a persona stands for, for a persona of this kind and these
    contributors (name, title)."""
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, extra.get("name", "Persona"), kind=kind)
    sql("UPDATE personas SET description = :d WHERE id = :p", d=extra.get("description"), p=persona)
    # someone else's individual persona needs a grant to be seen (persona_visible_to)
    grant(sql, persona, user_id(sql, "bob@example.com"))
    for name, title in people:
        employee = add_employee(sql, name)
        sql("UPDATE employees SET title = :t WHERE id = :e", t=title, e=employee)
        sql("INSERT INTO persona_contributors VALUES (:p, :e)", p=persona, e=employee)
    with_material(sql, persona)
    questions(client, bob, persona)
    return written.calls[-1]["subject"]


def test_one_person_is_described_by_their_name_and_title(client, sql, written) -> None:
    subject = subject_for(
        client,
        sql,
        written,
        "individual",
        [("John Smith", "Associate Principal")],
        name="John Smith",
    )
    assert "Stands for: one person, John Smith, Associate Principal" in subject


def test_a_role_persona_is_a_group_and_its_members_arent_named(client, sql, written) -> None:
    # how persona_builder makes one for an interview role
    subject = subject_for(
        client,
        sql,
        written,
        "team",
        [("Ana Ruiz", "Director"), ("Raj Patel", "Director")],
        name="Regional Operations Director",
        description="Shared knowledge from Regional Operations Director interviews.",
    )
    assert "Persona: Regional Operations Director" in subject
    assert "Description: Shared knowledge from Regional Operations Director interviews." in subject
    assert "Stands for: a group of 2 people, not one person" in subject
    assert "Ana" not in subject and "Raj" not in subject


def test_a_team_with_one_contributor_is_still_a_group(client, sql, written) -> None:
    subject = subject_for(client, sql, written, "team", [("Ana Ruiz", "Lead")], name="LA Geotech")
    assert "Stands for: a group, not one person" in subject
    assert "Ana" not in subject


def test_a_persona_linked_to_nobody_goes_by_its_name_and_description(client, sql, written) -> None:
    subject = subject_for(
        client,
        sql,
        written,
        "individual",
        [],
        name="Venue foundations notes",
        description="Notes on ballpark foundations.",
    )
    assert "no person is linked" in subject
    assert "one person" not in subject


def test_changing_who_it_stands_for_writes_them_again(client, sql, written) -> None:
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "LA Geotech", kind="individual")
    grant(sql, persona, user_id(sql, "bob@example.com"))
    with_material(sql, persona)
    questions(client, bob, persona)

    sql("UPDATE personas SET description = 'Venue practice' WHERE id = :p", p=persona)
    questions(client, bob, persona)
    sql("UPDATE personas SET kind = 'team' WHERE id = :p", p=persona)
    questions(client, bob, persona)
    assert len(written.calls) == 3
    assert "a group" in written.calls[-1]["subject"]


def test_a_long_profile_is_read_across_every_section_not_just_its_start() -> None:
    spread = persona_questions.spread
    assert spread("Short profile.", 3000) == "Short profile."
    # a team profile whose second person only shows up near the end, then its list of files
    filler = "- " + "word " * 300 + "\n"
    profile = (
        "# Team\n\nOverview.\n\n## Bob's work\n\n"
        + filler * 6
        + "## Karen's work\n\n- Karen staffs offices by utilization.\n"
        + filler * 6
        + "## Sources\n\n- a.md\n- b.md\n"
    )
    out = spread(profile, 3000)

    assert len(out) <= 3000
    assert out.index("# Team") < out.index("## Bob's work") < out.index("## Karen's work")
    assert "Karen staffs offices by utilization." in out
    assert "## Sources" not in out and "a.md" not in out


def test_a_section_with_one_long_line_is_cut_at_a_word() -> None:
    profile = "## A\n- " + "alpha " * 400 + "\n## B\n- " + "beta " * 400
    out = persona_questions.spread(profile, 1000)

    assert "alpha alpha" in out and "beta beta" in out  # both kept something, not just headings
    assert "…" in out and len(out) <= 1000
