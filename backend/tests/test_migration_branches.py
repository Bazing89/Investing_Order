"""Upgrade databases that already ran either side of the persona/agent merge."""

import uuid

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from tests.conftest import BACKEND_DIR, DEV_URL

# the newest migration, read from the files so a new one doesn't need this test edited
(HEAD,) = ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini"))).get_heads()


@pytest.mark.parametrize(
    "starting_revisions",
    [
        (),
        ("20261130_merge_coverage_persona",),
        ("20261129_revision_sources",),
        ("20261130_merge_coverage_persona", "20261129_revision_sources"),
        ("20261129_coverage_worker",),
        ("20261128_interview_persona",),
        ("20261129_coverage_worker", "20261128_interview_persona"),
        ("20261128_persona_summaries",),
        ("20261129_merge_persona_features",),
        ("20261129_merge_persona_features", "20261201_merge_persona_trees"),
        ("20261126_merge_persona_interview",),
        ("20261124_merge_persona_projects",),
        ("20261110_transcript_review",),
        ("20261116_interview_agent",),
        ("20261123_chat_projects",),
        ("20261123_merge_persona_agent",),
        ("20261124_interview_clock",),
        ("20261123_merge_persona_agent", "20261124_interview_clock"),
        ("20261122_chat_persona",),
        ("20261122_conversation_persona",),
        ("20261122_conversation_persona", "20261116_interview_agent"),
    ],
)
def test_upgrade_preserves_previously_applied_branches(starting_revisions):
    database = f"pr52_migration_{uuid.uuid4().hex}"
    admin = create_engine(DEV_URL.set(database="postgres"), isolation_level="AUTOCOMMIT")
    engine = create_engine(DEV_URL.set(database=database))
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{database}"'))
    try:

        def upgrade(revision):
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, revision)

        for revision in starting_revisions:
            upgrade(revision)
        if starting_revisions:
            with engine.begin() as connection:
                user_id = connection.execute(
                    text(
                        "INSERT INTO users (email, hashed_password) "
                        "VALUES (:email, 'saved') RETURNING user_id"
                    ),
                    {"email": "existing@example.com"},
                ).scalar_one()
                if "20261122_chat_persona" in starting_revisions or (
                    "20261122_conversation_persona" in starting_revisions
                ):
                    chat_id = uuid.uuid4()
                    connection.execute(
                        text(
                            "INSERT INTO chat_conversations (id, user_id, title) "
                            "VALUES (:id, :user, 'Existing chat')"
                        ),
                        {"id": chat_id, "user": user_id},
                    )
                    connection.execute(
                        text(
                            "INSERT INTO chat_messages "
                            "(conversation_id, role, content, status, persona) "
                            "VALUES (:id, 'user', 'Saved question', 'complete', 'Engineer')"
                        ),
                        {"id": chat_id},
                    )
                    if "20261122_conversation_persona" in starting_revisions:
                        connection.execute(
                            text(
                                "UPDATE chat_conversations SET persona = 'Engineer' WHERE id = :id"
                            ),
                            {"id": chat_id},
                        )

        upgrade("head")
        upgrade("head")  # Starting the backend again must also succeed.
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalars().all() == [HEAD]
            columns = set(
                connection.execute(
                    text(
                        "SELECT table_name, column_name FROM information_schema.columns "
                        "WHERE table_schema = 'public'"
                    )
                ).all()
            )
            assert {
                ("interviews", "next_question"),
                ("interviews", "summary"),
                ("chat_messages", "persona"),
                ("chat_conversations", "persona"),
                ("chat_conversations", "project_id"),
                ("chat_conversations", "persona_id"),
                ("interviews", "elapsed_ms"),
                ("interviews", "active_since"),
                ("knowledge_assessments", "fingerprint"),
            } <= columns
            for table in (
                "checkpoints",
                "checkpoint_writes",
                "checkpoint_blobs",
                "checkpoint_migrations",
            ):
                assert connection.execute(
                    text("SELECT to_regclass(:table)"), {"table": table}
                ).scalar_one()
            if starting_revisions:
                assert (
                    connection.execute(
                        text(
                            "SELECT hashed_password FROM users WHERE email = 'existing@example.com'"
                        )
                    ).scalar_one()
                    == "saved"
                )
                if "20261122_chat_persona" in starting_revisions or (
                    "20261122_conversation_persona" in starting_revisions
                ):
                    assert connection.execute(
                        text(
                            "SELECT m.content, m.persona, c.persona FROM chat_messages m "
                            "JOIN chat_conversations c ON c.id = m.conversation_id"
                        )
                    ).one() == ("Saved question", "Engineer", "Engineer")
    finally:
        engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{database}" WITH (FORCE)'))
        admin.dispose()
