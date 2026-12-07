"""Upgrade databases that already ran any side of the interview-status, agent and clock
merges."""

import uuid

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from tests.conftest import BACKEND_DIR, DEV_URL

# the newest migration, read from the files so a new one doesn't need this test edited
(HEAD,) = ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini"))).get_heads()

INTERVIEW_COLUMNS = {"next_question", "summary", "employee_id", "elapsed_ms", "active_since"}


@pytest.mark.parametrize(
    "starting_revisions",
    [
        (),
        ("20261110_transcript_review",),
        ("20261116_interview_agent",),
        ("20261118_interview_employee",),
        ("20261118_interview_employee", "20261116_interview_agent"),
        ("20261124_interview_clock",),
        ("20261124_merge_interview_agent",),
        ("20261124_merge_interview_agent", "20261124_interview_clock"),
        ("20261124_merge_personas_projects",),
        ("20261125_merge_interview_clock",),
        ("20261124_merge_personas_projects", "20261125_merge_interview_clock"),
    ],
)
def test_upgrade_reaches_one_head_from_either_branch(starting_revisions):
    database = f"interview_merge_{uuid.uuid4().hex}"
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
            # an interview saved before the merge must survive it
            with engine.begin() as connection:
                user_id = connection.execute(
                    text(
                        "INSERT INTO users (email, hashed_password) "
                        "VALUES ('existing@example.com', 'saved') RETURNING user_id"
                    )
                ).scalar_one()
                connection.execute(
                    text(
                        "INSERT INTO interviews (user_id, target_persona, role, topics) "
                        "VALUES (:user, 'Persona', 'Engineer', ARRAY['Teaming'])"
                    ),
                    {"user": user_id},
                )

        upgrade("head")

        with engine.connect() as connection:
            versions = connection.execute(text("SELECT version_num FROM alembic_version"))
            assert versions.scalars().all() == [HEAD]
            columns = connection.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'interviews'"
                )
            ).scalars()
            assert INTERVIEW_COLUMNS <= set(columns)
            status_type = connection.execute(
                text(
                    "SELECT udt_name FROM information_schema.columns "
                    "WHERE table_name = 'interviews' AND column_name = 'status'"
                )
            ).scalar_one()
            assert status_type == "interview_status"
            if starting_revisions:
                saved = connection.execute(text("SELECT count(*) FROM interviews")).scalar_one()
                assert saved == 1
    finally:
        engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)'))
        admin.dispose()
