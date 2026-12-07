"""The adaptive interview agent: a LangGraph workflow that covers each configured topic in
turn, follows up while a topic's answers are thin, opens each new topic with a question built
on what was already said, and ends with a summary of what was captured and what is missing.
The model always sees the whole interview, so answers given under one topic count for others.

Every answer runs the graph once. Its state (the turns so far, the topic it's on, the gaps it
noted) is saved by LangGraph's Postgres checkpointer on the request's own connection, so the
turn, the agent's state and the interview row are saved together or not at all. A failed
model call leaves nothing behind, and the same answer can simply be sent again.
"""

import operator
import uuid
from typing import Annotated, TypedDict

from fastapi import HTTPException
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Interview, InterviewStatus, InterviewTurnRow, User
from app.services import llm
from app.services.InterviewStorage import interviews
from app.services.InterviewStorage.topics import opening

ASSESS = """You are interviewing an experienced Langan employee so their knowledge can be \
passed on to colleagues. The current topic is: {topic}

Below is the interview so far, each answer under the topic it was given for. Decide whether \
this topic is covered well: concrete examples, the decisions made and the reasons behind them, \
and the lessons learned. Answers given under other topics count too. If it isn't covered, \
write one short follow-up question that builds on their latest answer and asks for the most \
important thing still missing. Never ask about something they have already answered."""

OPEN = """You are interviewing an experienced Langan employee so their knowledge can be \
passed on to colleagues. The next topic is: {topic}

Below is the interview so far. Write the first question on the next topic: one short question \
that asks for a concrete example from their own work. Build on a project or decision they \
already mentioned when it fits, and don't ask about anything they have already answered."""

SUMMARIZE = """Summarize what this interview captured on each topic, and what is still missing.
Use only what the interviewee said: the interviewer's questions are not knowledge. A topic \
with no answers is all gaps.

Topics:
{topics}

Gaps the interviewer noted along the way:
{gaps}"""


class Assessment(BaseModel):
    covered: bool = Field(description="True when the answers cover the topic well enough")
    gaps: list[str] = Field(description="What is still missing or unclear on this topic")
    follow_up: str = Field(description="The next question to ask on this topic")


class Opening(BaseModel):
    question: str = Field(description="The first question on the next topic")


class TopicSummary(BaseModel):
    topic: str
    captured: list[str] = Field(description="Knowledge the interviewee shared on the topic")
    gaps: list[str] = Field(description="What is still missing on the topic")


class Summary(BaseModel):
    topics: list[TopicSummary]


class State(TypedDict, total=False):
    # sent in on every call
    topics: list[str]
    question: str | None  # the question just answered. assess replaces it with the next one
    answer: str
    minutes: Annotated[float, operator.add]  # time spent answering, added up across answers
    finish: bool  # the interviewee ended the interview early
    # kept between calls by the checkpointer
    topic: int
    turns: Annotated[list[dict], operator.add]
    gaps: Annotated[dict[str, list[str]], operator.or_]
    summary: list[dict]


def transcript(turns: list[dict], topics: list[str]) -> str:
    """The interview so far, each answer under the topic it was given for."""
    parts = [f"[{topics[t['topic']]}]\nQ: {t['question']}\nA: {t['answer']}" for t in turns]
    return "\n\n".join(parts) or "(no answers)"


def build_graph(settings: Settings, checkpointer: AsyncPostgresSaver):
    async def assess(state: State) -> State:
        topics, topic = state["topics"], state.get("topic", 0)
        turn = {"topic": topic, "question": state["question"], "answer": state["answer"]}
        turns = [*state.get("turns", []), turn]
        on_topic = [t for t in turns if t["topic"] == topic]
        update: State = {"turns": [turn], "question": None}
        if (
            len(turns) >= settings.interview_max_questions
            or state["minutes"] >= settings.interview_max_minutes
        ):
            return update  # out of questions or time, the summary records what's missing

        model = llm.chat_model(settings)
        so_far = transcript(turns, topics)
        result = await model.with_structured_output(Assessment).ainvoke(
            [("system", ASSESS.format(topic=topics[topic])), ("human", so_far)]
        )
        update["gaps"] = {topics[topic]: result.gaps}
        share = max(1, settings.interview_max_questions // len(topics))
        if not result.covered and result.follow_up.strip() and len(on_topic) < share:
            return update | {"question": result.follow_up.strip()}
        if topic + 1 < len(topics):
            following = topics[topic + 1]
            first = await model.with_structured_output(Opening).ainvoke(
                [("system", OPEN.format(topic=following)), ("human", so_far)]
            )
            # the fixed opening if the model leaves it empty
            question = first.question.strip() or opening(following)
            return update | {"topic": topic + 1, "question": question}
        return update  # every topic is done

    async def summarize(state: State) -> State:
        topics, gaps = state["topics"], state.get("gaps", {})
        listed = "\n".join(f"- {t}" for t in topics)
        noted = "\n".join(f"- {t}: {'; '.join(g)}" for t, g in gaps.items() if g)
        model = llm.chat_model(settings).with_structured_output(Summary)
        result = await model.ainvoke(
            [
                ("system", SUMMARIZE.format(topics=listed, gaps=noted or "(none)")),
                ("human", transcript(state.get("turns", []), topics)),
            ]
        )
        # one entry per topic, in order. a topic the model left out gets the gaps noted for it
        written = {t.topic.strip().lower(): t.model_dump() for t in result.topics}
        summary = []
        for topic in topics:
            left_out = {"captured": [], "gaps": gaps.get(topic) or ["Not covered"]}
            summary.append(written.get(topic.strip().lower(), left_out) | {"topic": topic})
        return {"summary": summary, "question": None}

    graph = StateGraph(State)
    graph.add_node(assess)
    graph.add_node(summarize)
    graph.add_conditional_edges(START, lambda s: "summarize" if s.get("finish") else "assess")
    graph.add_conditional_edges("assess", lambda s: END if s.get("question") else "summarize")
    graph.add_edge("summarize", END)
    return graph.compile(checkpointer=checkpointer)


async def _saver(db: AsyncSession) -> AsyncPostgresSaver:
    # the request's own connection, so the agent's state commits or rolls back with the rest
    connection = await (await db.connection()).get_raw_connection()
    return AsyncPostgresSaver(connection.driver_connection)


async def _run(db: AsyncSession, settings: Settings, interview_id: uuid.UUID, values: State):
    graph = build_graph(settings, await _saver(db))
    try:
        return await graph.ainvoke(values, {"configurable": {"thread_id": str(interview_id)}})
    except Exception as error:
        await db.rollback()
        raise HTTPException(502, "The interviewer couldn't respond, please try again") from error


async def _save(db: AsyncSession, interview: Interview, state: State) -> None:
    interview.elapsed_ms = int(state.get("minutes", 0) * 60000)
    interview.next_question = state.get("question")
    # now() is the transaction start (before the model call). The next answer's
    # clock must start after generation, otherwise model latency counts as answering time.
    interview.updated_at = func.clock_timestamp()
    if "summary" in state:
        interview.summary = state["summary"]
        interview.status, interview.ended_at = InterviewStatus.COMPLETED, func.now()
    await db.commit()


async def regenerate(db: AsyncSession, interview: Interview, settings: Settings) -> None:
    topic = interview.topics[interview.current_topic]
    context = "\n".join(f"Q: {turn.question}\nA: {turn.answer}" for turn in interview.turns)
    instruction = ("Ask one alternative question on the same topic and intent. "
                   "Use the interview so far to avoid repeating answered questions.")
    try:
        result = await llm.chat_model(settings).with_structured_output(Opening).ainvoke([
            ("system", instruction),
            ("human", f"Topic: {topic}\n{context}\nCurrent question: {interview.next_question}"),
        ])
        question = result.question.strip()
        if not question:
            raise ValueError("Empty question")
    except Exception as error:
        raise HTTPException(502, "The interviewer couldn't respond, please try again") from error
    # The next graph input reads this row. Keep the original answering clock.
    await db.execute(
        update(Interview).where(Interview.interview_id == interview.interview_id)
        .values(next_question=question, updated_at=interview.updated_at)
    )
    await db.commit()


async def answer(db: AsyncSession, interview: Interview, text: str, settings: Settings) -> None:
    """Saves the answer to the interview's next_question and asks the next one. Completes the
    interview with its summary once every topic is covered or a limit is reached."""
    now = await db.scalar(select(func.now()))
    # time on this question. a long pause counts as a break, not as time in the interview
    minutes = (now - interview.updated_at).total_seconds() / 60
    values: State = {
        "topics": interview.topics,
        "question": interview.next_question,
        "answer": text,
        "minutes": min(minutes, settings.chat_idle_minutes),
    }
    state = await _run(db, settings, interview.interview_id, values)
    turn = state["turns"][-1]
    db.add(
        InterviewTurnRow(
            interview_id=interview.interview_id,
            question=turn["question"],
            answer=text,
            topic=turn["topic"],
            asked_at=interview.updated_at,  # when the question was set
        )
    )
    interview.current_topic = state.get("topic", 0)
    await _save(db, interview, state)


async def finish(db: AsyncSession, user: User, interview_id: uuid.UUID, settings: Settings):
    """Ending early: summarizes what the agent covered. Interviews answered through /turns
    have no agent state and are left as they are."""
    if not await started(db, interview_id):
        return
    interview = await interviews.get(db, user, interview_id, lock=True)
    if interview.status == InterviewStatus.IN_PROGRESS:
        await _save(db, interview, await _run(db, settings, interview_id, {"finish": True}))


async def started(db: AsyncSession, interview_id: uuid.UUID) -> bool:
    """Whether the agent has saved state for the interview, i.e. it was answered via /answer."""
    return await db.scalar(interviews.has_agent_state(interview_id))


async def forget(db: AsyncSession, interview_id: uuid.UUID) -> None:
    """Deletes the agent's state for an interview, in the caller's transaction."""
    await (await _saver(db)).adelete_thread(str(interview_id))
