"""interview turns: one row per question/answer instead of one transcript string

Revision ID: 20261107_interview_turns
Revises: 20261106_interview_sessions
"""

from alembic import op

revision = "20261107_interview_turns"
down_revision = "20261106_interview_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # cascade: turns are part of the interview, they go when it goes
    op.execute("""
        CREATE TABLE public.interview_turns (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            interview_id uuid NOT NULL
                REFERENCES public.interviews(interview_id) ON DELETE CASCADE,
            question text NOT NULL,
            answer text NOT NULL,
            -- index into interviews.topics this turn was about. null for turns saved before this
            topic integer CHECK (topic >= 0),
            -- when the question was put to the interviewee. null when the client didn't say
            asked_at timestamptz,
            -- when the answer was saved
            answered_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT interview_turns_times_ordered
                CHECK (asked_at IS NULL OR asked_at <= answered_at)
        )""")
    op.execute(
        "CREATE INDEX interview_turns_interview_idx ON public.interview_turns (interview_id, id)"
    )
    # split saved transcripts ("Q: ...\nA: ..." separated by blank lines) into turns.
    # best effort: an answer that itself contained "\n\nQ: " was already ambiguous
    op.execute(r"""
        INSERT INTO public.interview_turns (interview_id, question, answer, answered_at)
        SELECT i.interview_id,
               CASE WHEN p.pos > 0 THEN left(s.chunk, p.pos - 1) ELSE s.chunk END,
               CASE WHEN p.pos > 0 THEN substr(s.chunk, p.pos + 4) ELSE '' END,
               i.updated_at
        FROM public.interviews i
        CROSS JOIN LATERAL regexp_split_to_table(
            regexp_replace(i.transcript, '^Q: ', ''), E'\n\nQ: '
        ) WITH ORDINALITY AS s(chunk, n)
        CROSS JOIN LATERAL (SELECT position(E'\nA: ' IN s.chunk) AS pos) p
        WHERE i.transcript IS NOT NULL AND i.transcript <> ''
        ORDER BY i.interview_id, s.n
    """)
    op.execute("ALTER TABLE public.interviews DROP COLUMN transcript")


def downgrade() -> None:
    op.execute("ALTER TABLE public.interviews ADD COLUMN transcript text")
    op.execute(r"""
        UPDATE public.interviews i
        SET transcript = t.transcript
        FROM (
            SELECT interview_id,
                   string_agg('Q: ' || question || E'\nA: ' || answer, E'\n\n' ORDER BY id)
                       AS transcript
            FROM public.interview_turns
            GROUP BY interview_id
        ) t
        WHERE t.interview_id = i.interview_id
    """)
    op.execute("DROP TABLE IF EXISTS public.interview_turns")
