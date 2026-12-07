"""Interview agent: the next question and the summary on interviews, and LangGraph's
checkpoint tables for the agent's state."""

from alembic import op
from langgraph.checkpoint.postgres import PostgresSaver

revision = "20261116_interview_agent"
down_revision = "20261110_transcript_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE public.interviews ADD COLUMN next_question text, ADD COLUMN summary jsonb"
    )
    # LangGraph creates its own tables. Some of its indexes can't be built inside a
    # transaction, so it gets its own autocommit connection to the same database
    url = op.get_bind().engine.url.set(drivername="postgresql")
    with PostgresSaver.from_conn_string(url.render_as_string(hide_password=False)) as saver:
        saver.setup()


def downgrade() -> None:
    op.execute("DROP TABLE checkpoint_writes, checkpoint_blobs, checkpoints, checkpoint_migrations")
    op.execute("ALTER TABLE public.interviews DROP COLUMN summary, DROP COLUMN next_question")
