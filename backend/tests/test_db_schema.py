"""Schema rules from the 20261105_ingestion, 20261105_interviews,
20261106_interview_sessions and 20261107_interview_turns migrations."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.exc import DataError, IntegrityError

from tests.conftest import BACKEND_DIR

EMBED_DIM = 1536


@pytest.fixture
def document_id(sql, clean_tables) -> int:
    """One employee with one uploaded document, returns the document id."""
    employee_id = sql("INSERT INTO employees (full_name) VALUES ('Test Employee') RETURNING id")
    return sql(
        "INSERT INTO documents (employee_id, filename, title, raw_path) "
        "VALUES (:e, 'a.pdf', 'A', '/raw/a.pdf') RETURNING id",
        e=employee_id.scalar_one(),
    ).scalar_one()


@pytest.fixture
def section_id(sql, document_id) -> int:
    return sql(
        "INSERT INTO sections (document_id, ordinal, heading, content) "
        "VALUES (:d, 0, 'Intro', 'text') RETURNING id",
        d=document_id,
    ).scalar_one()


@pytest.fixture
def user_id(sql, clean_tables):
    return sql(
        "INSERT INTO users (email, hashed_password) VALUES ('t@example.com', 'x') RETURNING user_id"
    ).scalar_one()


def insert_chunk(sql, section_id: int, dims: int, ordinal: int = 0) -> None:
    sql(
        "INSERT INTO chunks (section_id, ordinal, context_header, content, embedding) "
        "VALUES (:s, :o, 'Intro', 'text', CAST(:v AS vector))",
        s=section_id,
        o=ordinal,
        v=str([0.1] * dims),
    )


# --- pgvector ---


@pytest.mark.parametrize("dims", [768, 3072])
def test_other_vector_sizes_are_rejected(sql, section_id, dims) -> None:
    with pytest.raises(DataError, match=f"expected {EMBED_DIM} dimensions, not {dims}"):
        insert_chunk(sql, section_id, dims)


def test_searchable_chunks_view_still_works(sql, section_id, document_id) -> None:
    insert_chunk(sql, section_id, EMBED_DIM)
    assert sql("SELECT count(*) FROM searchable_chunks").scalar_one() == 0  # not indexed yet
    sql("UPDATE documents SET status = 'indexed' WHERE id = :d", d=document_id)
    row = sql("SELECT document_id, vector_dims(embedding) FROM searchable_chunks").one()
    assert tuple(row) == (document_id, EMBED_DIM)

    definition = sql(
        "SELECT indexdef FROM pg_indexes WHERE indexname = 'chunks_embedding_hnsw_idx'"
    ).scalar_one()
    assert "USING hnsw (embedding vector_cosine_ops)" in definition


# --- ingestion jobs ---


def test_ingestion_job_lifecycle_and_attempt_uniqueness(sql, document_id) -> None:
    sql("INSERT INTO ingestion_jobs (document_id, step) VALUES (:d, 'embed')", d=document_id)
    row = sql("SELECT status, attempt, created_at IS NOT NULL FROM ingestion_jobs").one()
    assert tuple(row) == ("queued", 1, True)
    with pytest.raises(IntegrityError, match="ingestion_jobs_one_active_idx"):
        sql(
            "INSERT INTO ingestion_jobs (document_id, step, attempt) VALUES (:d, 'embed', 2)",
            d=document_id,
        )
    # Different steps can run together; failed attempts can be retried.
    sql("INSERT INTO ingestion_jobs (document_id, step) VALUES (:d, 'extract')", d=document_id)
    sql("UPDATE ingestion_jobs SET status = 'failed' WHERE step = 'embed'")
    sql(
        "INSERT INTO ingestion_jobs (document_id, step, attempt) VALUES (:d, 'embed', 2)",
        d=document_id,
    )
    assert sql("SELECT count(*) FROM ingestion_jobs WHERE step = 'embed'").scalar_one() == 2
    with pytest.raises(IntegrityError, match="ingestion_jobs_document_id_step_attempt_key"):
        sql(
            "INSERT INTO ingestion_jobs (document_id, step, status) "
            "VALUES (:d, 'embed', 'succeeded')",
            d=document_id,
        )


@pytest.mark.parametrize(
    ("columns", "values", "constraint"),
    [
        ("step, status", "'embed', 'banana'", "ingestion_jobs_status_check"),
        ("step", "'  '", "ingestion_jobs_step_check"),
        ("step, attempt", "'embed', 0", "ingestion_jobs_attempt_check"),
        (
            "step, started_at, finished_at",
            "'embed', now(), now() - interval '1 minute'",
            "ingestion_jobs_times_ordered",
        ),
    ],
)
def test_bad_job_values_are_rejected(sql, document_id, columns, values, constraint) -> None:
    with pytest.raises(IntegrityError, match=constraint):
        sql(
            f"INSERT INTO ingestion_jobs (document_id, {columns}) VALUES (:d, {values})",
            d=document_id,
        )


def test_a_job_needs_a_real_document(sql, clean_tables) -> None:
    with pytest.raises(IntegrityError, match="ingestion_jobs_document_id_fkey"):
        sql("INSERT INTO ingestion_jobs (document_id, step) VALUES (999999, 'embed')")


# --- ingestion failures ---


def test_failures_are_kept_as_history(sql, document_id) -> None:
    job_id = sql(
        "INSERT INTO ingestion_jobs (document_id, step) VALUES (:d, 'embed') RETURNING id",
        d=document_id,
    ).scalar_one()
    for error in ("API timeout", "rate limited"):
        sql(
            "INSERT INTO ingestion_failures (job_id, document_id, step, error) "
            "VALUES (:j, :d, 'embed', :e)",
            j=job_id,
            d=document_id,
            e=error,
        )
    # failing outside a job (e.g. during upload) is allowed too
    sql(
        "INSERT INTO ingestion_failures (document_id, step, error, details) "
        "VALUES (:d, 'upload', 'bad pdf', '{\"page\": 3}')",
        d=document_id,
    )
    rows = sql("SELECT error, details FROM ingestion_failures ORDER BY id").all()
    assert [tuple(r) for r in rows] == [
        ("API timeout", {}),
        ("rate limited", {}),
        ("bad pdf", {"page": 3}),
    ]


def test_deleting_a_document_removes_its_jobs_and_failures(sql, document_id) -> None:
    job_id = sql(
        "INSERT INTO ingestion_jobs (document_id, step) VALUES (:d, 'embed') RETURNING id",
        d=document_id,
    ).scalar_one()
    sql(
        "INSERT INTO ingestion_failures (job_id, document_id, step, error) "
        "VALUES (:j, :d, 'embed', 'boom')",
        j=job_id,
        d=document_id,
    )
    sql("DELETE FROM documents WHERE id = :d", d=document_id)
    assert sql("SELECT count(*) FROM ingestion_jobs").scalar_one() == 0
    assert sql("SELECT count(*) FROM ingestion_failures").scalar_one() == 0


# --- interviews ---


def test_a_completed_interview_has_an_end_time(sql, user_id) -> None:
    with pytest.raises(IntegrityError, match="interviews_completed_has_end"):
        sql("INSERT INTO interviews (user_id, status) VALUES (:u, 'completed')", u=user_id)
    with pytest.raises(IntegrityError, match="interviews_completed_has_end"):
        sql("INSERT INTO interviews (user_id, ended_at) VALUES (:u, now())", u=user_id)


def test_an_interview_needs_a_real_user(sql, clean_tables) -> None:
    with pytest.raises(IntegrityError, match="interviews_user_id_fkey"):
        sql("INSERT INTO interviews (user_id) VALUES (gen_random_uuid())")


def test_an_interview_cannot_end_before_it_starts(sql, user_id) -> None:
    with pytest.raises(IntegrityError, match="interviews_times_ordered"):
        sql(
            "INSERT INTO interviews (user_id, status, created_at, ended_at) "
            "VALUES (:u, 'completed', now(), now() - interval '1 hour')",
            u=user_id,
        )


def test_deleting_a_user_removes_their_interviews(sql, user_id) -> None:
    sql("INSERT INTO interviews (user_id) VALUES (:u)", u=user_id)
    sql("DELETE FROM users WHERE user_id = :u", u=user_id)
    assert sql("SELECT count(*) FROM interviews").scalar_one() == 0


# --- interview turns ---


@pytest.fixture
def interview_id(sql, user_id):
    return sql(
        "INSERT INTO interviews (user_id) VALUES (:u) RETURNING interview_id", u=user_id
    ).scalar_one()


def test_a_turn_cannot_be_answered_before_it_is_asked(sql, interview_id) -> None:
    with pytest.raises(IntegrityError, match="interview_turns_times_ordered"):
        sql(
            "INSERT INTO interview_turns (interview_id, question, answer, asked_at) "
            "VALUES (:i, 'Q?', 'A.', now() + interval '1 minute')",
            i=interview_id,
        )


def test_deleting_an_interview_removes_its_turns(sql, interview_id) -> None:
    sql(
        "INSERT INTO interview_turns (interview_id, question, answer) VALUES (:i, 'Q?', 'A.')",
        i=interview_id,
    )
    sql("DELETE FROM interviews WHERE interview_id = :i", i=interview_id)
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0


# --- upgrading interviews saved by earlier versions ---


def migrate(database_url: str, revision: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.begin() as conn:
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.attributes["connection"] = conn
            if revision == "head":
                command.upgrade(config, "head")
            else:
                command.downgrade(config, revision)
    finally:
        engine.dispose()


@pytest.fixture
def before_interview_sessions(test_database_url: str, user_id):
    """The schema as it was before 20261106_interview_sessions, back at head afterwards."""
    migrate(test_database_url, "20261105_interviews")
    try:
        yield
    finally:
        migrate(test_database_url, "head")


def test_old_interviews_are_upgraded(sql, test_database_url, user_id, before_interview_sessions):
    # completed but never given an end time, which the new check constraint forbids
    done = sql(
        "INSERT INTO interviews (user_id, status, transcript) "
        "VALUES (:u, 'completed', 'Q: Why?\nA: Clay.') RETURNING interview_id",
        u=user_id,
    ).scalar_one()
    # several turns, one answer spanning lines
    going = sql(
        "INSERT INTO interviews (user_id, status, transcript) VALUES (:u, 'active', "
        "E'Q: First?\\nA: One.\\n\\nQ: Second?\\nA: Two\\nlines.') RETURNING interview_id",
        u=user_id,
    ).scalar_one()
    empty = sql(
        "INSERT INTO interviews (user_id) VALUES (:u) RETURNING interview_id", u=user_id
    ).scalar_one()

    migrate(test_database_url, "head")

    row = sql(
        "SELECT status, ended_at IS NOT NULL FROM interviews WHERE interview_id = :i", i=done
    ).one()
    assert tuple(row) == ("completed", True)

    def turns(interview_id):
        return [
            tuple(r)
            for r in sql(
                "SELECT question, answer, topic, asked_at FROM interview_turns "
                "WHERE interview_id = :i ORDER BY id",
                i=interview_id,
            )
        ]

    assert turns(done) == [("Why?", "Clay.", None, None)]
    assert turns(going) == [("First?", "One.", None, None), ("Second?", "Two\nlines.", None, None)]
    assert turns(empty) == []


@pytest.fixture
def before_conversation_persona(test_database_url: str, user_id):
    migrate(test_database_url, "20261122_chat_persona")
    try:
        yield
    finally:
        migrate(test_database_url, "head")


def test_conversation_persona_backfills_first_message(
    sql,
    test_database_url,
    user_id,
    before_conversation_persona,
):
    chat = sql(
        "INSERT INTO chat_conversations (id, user_id, title) "
        "VALUES (gen_random_uuid(), :u, 'Existing chat') RETURNING id",
        u=user_id,
    ).scalar_one()
    sql(
        "INSERT INTO chat_messages (conversation_id, role, content, status, persona) "
        "VALUES (:c, 'user', 'Piles?', 'complete', 'Geotechnical Engineering Guide'), "
        "(:c, 'assistant', 'Clay.', 'complete', 'Geotechnical Engineering Guide')",
        c=chat,
    )
    migrate(test_database_url, "head")
    assert (
        sql(
            "SELECT persona FROM chat_conversations WHERE id = :c",
            c=chat,
        ).scalar_one()
        == "Geotechnical Engineering Guide"
    )
    assert (
        sql("SELECT count(*) FROM chat_messages WHERE conversation_id = :c", c=chat).scalar_one()
        == 2
    )
