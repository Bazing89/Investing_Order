import { useEffect, useState } from "react";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import { interviewTitle, useInterview, type InterviewRecord } from "../../workspace/InterviewState";
import { navigate } from "../../routing/routes";
import { Dialog } from "../ui/Dialog";
import { KnowledgeCoverage } from "./KnowledgeCoverage";
import { SupportingDocuments } from "./SupportingDocuments";
function TranscriptFile({ id }: { id: number }) {
  const api = useAuthenticatedApi();
  const [filename, setFilename] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    api<{ filename: string }>(`/api/documents/${id}`)
      .then(doc => { if (active) setFilename(doc.filename); })
      .catch(err => { if (active) setError(String(err)); });
    return () => { active = false; };
  }, [api, id]);
  return error ? <p role="alert">{error}</p> : <p>Transcript file: {filename || "Loading…"}</p>;
}

function TranscriptEditor({ record }: { record: InterviewRecord }) {
  const { save, canEdit } = useInterview();
  const [answers, setAnswers] = useState(record.turns.map(turn => turn.answer));
  const [deleting, setDeleting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const processing = () => navigate({ id: "interview", step: "processing", interviewId: record.interview_id });

  async function confirm() {
    const location = window.location.hash;
    setBusy(true);
    setError("");
    try {
      await save(`/api/interviews/${record.interview_id}/confirm`, {
        method: "POST",
        body: { answers: record.turns.map((turn, i) => ({ id: turn.id, answer: answers[i] })) },
      });
      if (location === window.location.hash) processing();
    } catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }

  async function remove() {
    const location = window.location.hash;
    setDeleting(false);
    setBusy(true);
    try {
      await save(`/api/interviews/${record.interview_id}`, { method: "DELETE" });
      if (window.location.hash === location) navigate({ id: "interview", step: "preparation" });
    } catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }

  return <>
    <div className="review-overview">
      <div><span className="review-eyebrow">{record.confirmed_at ? "Confirmed" : "Ready for review"}</span>
        <h3>{interviewTitle(record)}</h3>
        {record.created_at && <p>{new Date(record.created_at).toLocaleDateString()}</p>}
      </div>
      <span className="review-count">{record.turns.length} {record.turns.length === 1 ? "answer" : "answers"}</span>
    </div>
    {record.summary && <details className="review-assessment">
      <summary>Interview assessment: captured knowledge and gaps</summary>
      <div className="review-assessment-content">
      <p className="review-hint">This assessment reflects the original interview. Transcript edits are not included.</p>
      {record.summary.map((item, index) => <section className="review-topic" key={index}>
        <h3>{item.topic}</h3>
        <div className="review-topic-columns"><div>
        <strong>Captured knowledge</strong>
        {item.captured.length ? <ul>{item.captured.map((text, i) => <li key={i}>{text}</li>)}</ul> : <p>No knowledge captured.</p>}
        </div><div>
        <strong>Remaining gaps</strong>
        {item.gaps.length ? <ul>{item.gaps.map((text, i) => <li key={i}>{text}</li>)}</ul> : <p>No gaps identified during the interview.</p>}
        </div></div>
      </section>)}
      </div>
    </details>}
    <p className="review-hint">{!canEdit ? "This transcript is read-only." : record.confirmed_at ? "Your confirmed answers are final." :
      "Review your answers before confirming. Leaving this screen discards your edits. Confirmation is final."}</p>
    <article className="review-transcript" aria-label="Interview transcript">
      {record.turns.map((turn, i) => <div className="interview-question transcript-answer" key={turn.id}>
        <span className="review-eyebrow">Question {i + 1}</span>
        <label htmlFor={`answer-${turn.id}`}><strong>{turn.question}</strong></label>
        <textarea id={`answer-${turn.id}`} rows={4} value={answers[i]} readOnly={!canEdit || Boolean(record.confirmed_at)}
          disabled={busy} onChange={event => {
            const value = event.target.value;
            setAnswers(previous => previous.map((answer, index) => index === i ? value : answer));
          }} />
      </div>)}
    </article>
    {error && <p role="alert">{error}</p>}
    <div className="interview-continuation review-footer">
      {record.confirmed_at ? <button className="primary" onClick={processing}>View processing status</button> : canEdit &&
        <button className="primary" onClick={confirm} disabled={busy || answers.some(answer => !answer.trim())}>
          {busy ? "Confirming…" : "Confirm transcript"}
        </button>}
      {canEdit && <button className="confirm-delete" disabled={busy} onClick={() => setDeleting(true)}>Delete interview</button>}
    </div>
    {canEdit && deleting && <Dialog centered label="Delete interview?" closeLabel="Close confirmation" onClose={() => setDeleting(false)}>
      <h2>Delete interview?</h2><p>This will permanently remove the interview and its transcript from Documents and future chat searches.</p>
      <div className="confirmation-actions">
        <button onClick={() => setDeleting(false)}>Cancel</button>
        <button className="confirm-delete" onClick={remove}>Delete interview</button>
      </div>
    </Dialog>}
  </>;
}

export function ReviewStep() {
  const { record, error, reload, canEdit } = useInterview();
  return <section className="review-preview">
    <div className="section-heading"><h2>{record?.confirmed_at ? "Confirmed transcript" : "Draft review"}</h2></div>
    {(!record || canEdit) && record !== undefined &&
      <KnowledgeCoverage interviewId={record?.interview_id} combined={record?.status === "completed"} />}
    {error && record === undefined ? <p role="alert">{error} <button onClick={reload}>Retry</button></p> :
      record === undefined ? <p role="status">Loading interview…</p> :
      record?.status === "in_progress" ? <>
        <p>This interview is still in progress.</p>
        <button className="primary" onClick={() => navigate({ id: "interview", step: "interview", interviewId: record.interview_id })}>{canEdit ? "Continue interview" : "View interview"}</button>
      </> : record?.turns.length ? <TranscriptEditor key={record.interview_id + (record.confirmed_at ?? "")} record={record} /> :
      <p>Complete an interview with at least one answer to review its transcript.</p>}
    {record?.document_id && <TranscriptFile key={record.document_id} id={record.document_id} />}
    {(!record || canEdit) && <>
      <h2>Add supporting documents</h2>
      <SupportingDocuments />
    </>}
  </section>;
}
