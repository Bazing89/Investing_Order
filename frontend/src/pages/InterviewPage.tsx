import { InterviewLoading } from "../components/knowledge/InterviewLoading";
import { Fragment, useCallback, useEffect, useRef, useState, type SetStateAction } from "react";
import { useAuthenticatedApi } from "../auth/useAuthenticatedApi";
import { useWorkspaceState } from "../workspace/WorkspaceState";
import { MessageBubble } from "../components/chat/MessageBubble";
import { PendingReply } from "../components/chat/PendingReply";
import { PreviewComposer } from "../components/chat/PreviewComposer";

import { interviewTitle, useInterview } from "../workspace/InterviewState";
import { ApiError } from "../api/client";
import { InterviewSetup, type InterviewProfile, type PersonaTarget, type RoleTopics } from "../components/knowledge/InterviewSetup";
import { InterviewStatusBar } from "../components/knowledge/InterviewStatusBar";
import { Dialog } from "../components/ui/Dialog";
import { navigate } from "../routing/routes";

export function InterviewPage({ interviewId }: { interviewId?: string }) {
  const { interviewDraft, setInterviewDraft } = useWorkspaceState();
  const api = useAuthenticatedApi();
  const { record, save, canEdit, reload } = useInterview();
  const [finishing, setFinishing] = useState(false);
  const [needsRefresh, setNeedsRefresh] = useState(false);
  const submitting = useRef(false);
  const [regenerating, setRegenerating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [pendingAnswer, setPendingAnswer] = useState<{ turn: number; text: string } | null>(null);
  const [ending, setEnding] = useState(false);
  const waiting = !!pendingAnswer || ending || regenerating;
  const [ready, setReady] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState("");
  const [roles, setRoles] = useState<RoleTopics[]>([]);
  const [profile, setProfile] = useState<InterviewProfile | null>(null);
  const topics = record?.topics ?? [];
  const index = record?.turns.length ?? 0;
  const interviewText = interviewDraft.interviewId === interviewId && interviewDraft.turn === index ? interviewDraft.text : "";
  const setInterviewText = useCallback((update: SetStateAction<string>) => {
    if (!interviewId) return;
    setInterviewDraft(previous => {
      const text = previous.interviewId === interviewId && previous.turn === index ? previous.text : "";
      return { interviewId, turn: index, text: typeof update === "function" ? update(text) : update };
    });
  }, [interviewId, index, setInterviewDraft]);
  const manual = record?.answer_mode === "manual";
  const topicIndex = manual ? index : record?.current_topic ?? 0;
  const topic = topics[topicIndex];
  const question = manual ? topic && (topic.endsWith("?") ? topic : `What should a colleague know about ${topic.charAt(0).toLowerCase() + topic.slice(1)}?`) : record?.next_question;
  const previousDraft = interviewDraft.interviewId === interviewId && interviewDraft.turn !== index ? interviewDraft.text : "";
  const clearDraft = () => setInterviewDraft(previous => previous.interviewId === interviewId && previous.turn === index
    ? { ...previous, text: "" } : previous);
  const preservedDraft = previousDraft && <aside>
    <p>A draft for an earlier question was preserved. Copy it if needed before dismissing it.</p>
    <blockquote>{previousDraft}</blockquote>
    <button disabled={busy} onClick={() => setInterviewText("")}>Dismiss old draft</button>
  </aside>;
  const latest = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (index > 0 || waiting) {
      const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      latest.current?.scrollIntoView?.({ block: "nearest", behavior: reducedMotion ? "instant" : "smooth" });
    }
  }, [index, record?.status, waiting]);
  useEffect(() => {
    // Only setup needs loading. Saved interviews remain mounted during answers
    // and background refreshes so the transcript and composer do not flash.
    if (record !== null) return;
    let active = true;
    setReady(false);
    setError("");
    async function resume() {
      if (!record) {
        const [catalog, saved] = await Promise.all([
          api<RoleTopics[]>("/api/interviews/topics"),
          api<InterviewProfile>("/api/interviews/profile"),
        ]);
        if (!active) return;
        setRoles(catalog);
        setProfile(saved);
      }
      setReady(true);
    }
    void resume().catch(err => { if (active) setError(String(err)); });
    return () => { active = false; };
  }, [api, attempt, record?.interview_id]);

  async function start(changes: Partial<InterviewProfile>, role: string, topics: string[], target: PersonaTarget) {
    if (busy) return;
    const location = window.location.hash;
    setBusy(true);
    setError("");
    try {
      // The typed name, job title, discipline and office are saved first, so a taken name
      // stops here and nothing is started.
      if (Object.keys(changes).length) {
        setProfile(await api<InterviewProfile>("/api/interviews/profile", { method: "PUT", body: changes }));
      }
      const saved = await save("/api/interviews", {
        method: "POST",
        body: { subject: interviewTitle({ role }), target_persona: target === "role" ? role : "My persona", persona_target: target, role, topics },
      });
      if (window.location.hash === location) {
        navigate({ id: "interview", step: "interview", interviewId: saved.interview_id }, { replace: true });
      }
    } catch (err) {
      if (window.location.hash !== location) return;
      const detail = err instanceof ApiError && err.status === 409 ? err.detail : null;
      if (detail && typeof detail === "object" && "interview_id" in detail && typeof detail.interview_id === "string") {
        navigate({ id: "interview", step: "interview", interviewId: detail.interview_id }, { replace: true });
      } else setError(String(err));
    } finally { setBusy(false); }
  }

  async function finish(id: string) {
    setEnding(true);
    try {
      await save(`/api/interviews/${id}/complete`, { method: "POST", timeoutMs: 120_000 });
    } finally { setEnding(false); }
  }

  async function regenerate() {
    if (!canEdit || !record || !question || busy || submitting.current) return;
    submitting.current = true;
    setRegenerating(true);
    setBusy(true);
    setError("");
    try {
      await save(`/api/interviews/${record.interview_id}/regenerate`, {
        method: "POST", body: { turn: index, question }, timeoutMs: 120_000,
      });
    } catch (err) {
      setError(String(err));
      if (err instanceof ApiError && (err.status === 409 || err.status === 0)) {
        setNeedsRefresh(!(await reload()));
      }
    } finally {
      submitting.current = false;
      setRegenerating(false);
      setBusy(false);
    }
  }

  async function submit(answer: string, finishAfter = false) {
    if (submitting.current || busy || needsRefresh || !canEdit || !record || !question) return;
    submitting.current = true;
    setPendingAnswer({ turn: index, text: answer });
    setBusy(true);
    setError("");
    try {
      const path = `/api/interviews/${record.interview_id}`;
      const saved = await save(path + (manual ? "/turns" : "/answer"), {
        method: "POST", body: manual ? { question, answer, current_topic: index } : { turn: index, answer, question },
        timeoutMs: 120_000,
      });
      clearDraft();
      if (saved.status !== "completed" && (finishAfter || (manual && saved.turns.length >= saved.topics.length))) {
        await finish(saved.interview_id);
      }
    } catch (err) {
      if (err instanceof ApiError && (err.status === 409 || err.status === 0)) {
        const refreshed = await reload();
        setNeedsRefresh(!refreshed);
        if (refreshed?.turns[index]?.answer === answer.trim() && refreshed.turns[index]?.question === question) {
          clearDraft();
          setError("Your answer was saved. The interview has been refreshed.");
        } else setError("The answer could not be confirmed. Your draft has been kept. Review the latest interview before retrying.");
      } else setError(String(err));
    }
    finally { submitting.current = false; setPendingAnswer(null); setBusy(false); }
  }

  if (!record && !ready) return error
    ? <p role="alert">{error} <button onClick={() => setAttempt(attempt + 1)}>Retry</button></p>
    : <InterviewLoading />;
  if (!record) return <InterviewSetup roles={roles} busy={busy} error={error} profile={profile ?? { full_name: "", title: null, discipline: null, office: null }} onStart={start} />;
  const complete = record.status === "completed";
  const completion = complete && <section className="interview-complete motion-enter">
    <h2>Interview complete</h2>
    <p role="status">{record.confirmed_at ? "Your confirmed transcript is ready to view." : "Your answers are saved. You can review the transcript when you’re ready."}</p>
    {preservedDraft}
    {interviewText && <aside><p>This draft was not submitted before the interview ended:</p><blockquote>{interviewText}</blockquote></aside>}
    <div className="interview-continuation">
      <button className="primary" onClick={() => navigate({ id: "interview", step: "review", interviewId })}>View transcript</button>
      {record.confirmed_at && <button className="document-text-action" onClick={() => navigate({ id: "interview", step: "processing", interviewId })}>View processing status</button>}
    </div>
  </section>;

  return <section className="interview-preview">
    <div className="section-heading">
      <h2>{interviewTitle(record)}</h2>
      <span>Guided interview</span>
    </div>
    {!complete && <InterviewStatusBar key={record.interview_id} clockMs={record.clock_ms ?? 0}
      serverTime={record.server_time} intervalLimitMs={record.answer_interval_limit_ms}
      updatedAt={record.updated_at} running={canEdit && !busy && !needsRefresh && !!question}
      topic={topic} topicIndex={Math.min(topicIndex + 1, topics.length)} topicCount={topics.length} answers={index} />}
    <div className="chat-transcript">
      {record.turns.map((turn, i) => <Fragment key={i}>
        <MessageBubble role="assistant" author="Interviewer" text={turn.question}>{turn.question}</MessageBubble>
        <MessageBubble role="user" author="You" text={turn.answer}>{turn.answer}</MessageBubble>
      </Fragment>)}
      <div key={index} className="motion-enter">
        {!complete && !ending && question &&
          <MessageBubble role="assistant" revision={question} regenerating={regenerating} text={question} onRegenerate={canEdit && !manual ? regenerate : undefined}
            disabled={busy || needsRefresh} author={`Interviewer · Question ${index + 1}`}>
            {question}
          </MessageBubble>}
        {!complete && pendingAnswer?.turn === index &&
          <MessageBubble role="user" author="You" animateEntry>{pendingAnswer.text}</MessageBubble>}
      </div>
      <div ref={latest}>
        {!complete && waiting && <MessageBubble role="assistant" author="Interviewer" animateEntry>
          <PendingReply label={ending ? "Finishing your interview…" : regenerating ? "Rephrasing the question…" : undefined} />
        </MessageBubble>}
        {completion}
      </div>
    </div>
    {error && <p role="alert">{error}</p>}
    {needsRefresh && <button disabled={busy} onClick={async () => {
      setBusy(true);
      const refreshed = await reload();
      setNeedsRefresh(!refreshed);
      if (refreshed) setError("Interview refreshed. Review your draft before resending.");
      setBusy(false);
    }}>Refresh interview</button>}
    {manual && <p className="small-note">This saved interview uses the original guided questions.</p>}
    {!complete && preservedDraft}
    {
      complete || waiting ? null : !canEdit ? <p>This interview is available for viewing only.</p> : question ?
        <PreviewComposer onAttach={() => navigate({ id: "interview", step: "documents", interviewId: record.interview_id })}
          text={interviewText} setText={setInterviewText} interview disabled={busy || needsRefresh || !!previousDraft} onSend={submit} /> :
        <p>No question is available. Finish this interview to review your saved answers.</p>
    }
    {canEdit && !complete && !waiting && index > 0 && <div className="interview-continuation">
      <button className="primary" disabled={busy || needsRefresh || !!previousDraft} onClick={() => setFinishing(true)}>Finish and review</button>
    </div>}
    {finishing && <Dialog centered label="Finish interview?" closeLabel="Close" onClose={() => setFinishing(false)}>
      <h2>Finish and review?</h2><p>Finish this interview and save your answers for review? You won't be able to add more answers after finishing.</p>
      <div className="confirmation-actions">
      <button data-dialog-focus onClick={() => setFinishing(false)}>Keep answering</button>
      {interviewText.trim() && <button className="primary" onClick={() => { setFinishing(false); void submit(interviewText, true); }}>Submit answer and finish</button>}
      <button className={interviewText.trim() ? undefined : "primary"} onClick={async () => {
        setFinishing(false); setBusy(true); setError("");
        try { await finish(record.interview_id); clearDraft(); }
        catch (err) { setError(String(err)); await reload(); }
        finally { setBusy(false); }
      }}>{interviewText.trim() ? "Discard draft and finish" : "Finish interview"}</button>
      </div>
    </Dialog>}
  </section>;
}
