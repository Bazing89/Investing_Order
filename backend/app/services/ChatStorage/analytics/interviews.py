"""The "Interview answer patterns" panel, read from interview_turns (one row per answer).

The interview agent opens each topic with one question and asks follow-ups while the answers
are thin, so a topic with more than one answer in an interview is a topic that needed a
follow-up. Only interviews the agent ran count toward follow-ups (it keeps its state in
LangGraph's checkpoints table until the interview is deleted): in one answered through /turns
the client moves between topics, so extra answers there aren't the agent following up. Turns
split out of old transcripts have no topic and only count toward the answer totals."""

from datetime import datetime

from sqlalchemy import String, cast, distinct, exists, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Interview, InterviewTurnRow, User
from app.schemas import InterviewPatterns, InterviewTopicCount
from app.services.ChatStorage.analytics.questions import normalized
from app.services.InterviewStorage.interviews import checkpoints
from app.services.roles import is_admin

Turn = InterviewTurnRow
# how many topics the panel lists, the ones with the most answers first
TOP = 5


async def patterns(db: AsyncSession, user: User, start: datetime, end: datetime):
    """Answers given in [start, end). Admins see every interview, others only their own."""
    answered = (
        select(
            Turn.interview_id,
            Turn.topic,
            Turn.answer,
            # topics is a postgres array (1-based), turn.topic is a 0-based index into it
            func.btrim(Interview.topics[Turn.topic + 1]).label("name"),
            exists()
            .where(checkpoints.c.thread_id == cast(Turn.interview_id, String))
            .label("agent"),
        )
        .join(Interview, Interview.interview_id == Turn.interview_id)
        .where(
            Turn.answered_at >= start,
            Turn.answered_at < end,
            true() if is_admin(user) else Interview.user_id == user.user_id,
        )
        .subquery()
    )
    # words are runs of letters and digits, so an answer of "." or "-" has none
    text = normalized(answered.c.answer)
    words = func.cardinality(func.regexp_split_to_array(text, " "))
    interviews, answers, avg_words = (
        await db.execute(
            select(
                func.count(distinct(answered.c.interview_id)),
                func.count(),
                # an answer with no words would split into one empty "word", so leave those out
                func.avg(words).filter(text != ""),
            )
        )
    ).one()

    per_topic = (
        select(func.count().label("answers"))
        .where(answered.c.topic.is_not(None), answered.c.agent)
        .group_by(answered.c.interview_id, answered.c.topic)
        .subquery()
    )
    covered, followed_up = (
        await db.execute(
            select(func.count(), func.count().filter(per_topic.c.answers > 1)).select_from(
                per_topic
            )
        )
    ).one()

    topic_interviews = func.count(distinct(answered.c.interview_id)).label("interviews")
    topic_answers = func.count().label("answers")
    topics = (
        await db.execute(
            select(func.min(answered.c.name), topic_interviews, topic_answers)
            .where(answered.c.name.is_not(None), answered.c.name != "")
            # "Foundations" and "foundations" are one topic
            .group_by(func.lower(answered.c.name))
            .order_by(topic_answers.desc(), topic_interviews.desc(), func.lower(answered.c.name))
            .limit(TOP)
        )
    ).all()
    return InterviewPatterns(
        interviews=interviews,
        answers=answers,
        avg_answer_words=round(float(avg_words), 1) if avg_words is not None else None,
        topics_covered=covered,
        topics_followed_up=followed_up,
        follow_up_rate=followed_up / covered if covered else None,
        topics=[InterviewTopicCount(topic=name, interviews=n, answers=a) for name, n, a in topics],
    )
