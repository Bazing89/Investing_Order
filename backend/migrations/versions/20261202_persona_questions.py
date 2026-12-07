"""personas.suggested_questions: starter questions for a new chat with the persona

Revision ID: 20261202_persona_questions
Revises: 20261201_merge_persona_trees

A few questions a colleague could ask, written by the model from the persona's published
profile and summaries (services/persona_questions.py). suggested_for is a fingerprint of what
they were written from (published version, tree, name, and the sources its readers can open), so
they're written again when any of it changes instead of going stale. Both stay null until
someone opens a chat with the persona.
"""

from alembic import op

revision = "20261202_persona_questions"
down_revision = "20261201_merge_persona_trees"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE public.personas
            ADD COLUMN suggested_questions text[],
            ADD COLUMN suggested_for text;
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE public.personas
            DROP COLUMN suggested_for,
            DROP COLUMN suggested_questions;
    """)
