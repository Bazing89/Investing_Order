import { useEffect, useState } from "react";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import { useInterview, type InterviewRecord } from "../../workspace/InterviewState";
import { navigate } from "../../routing/routes";
import type { DocumentRecord } from "../../types";
import { Icon } from "../ui/Icon";
import { PersonaBuildStatus } from "./PersonaBuildStatus";

function DocumentProgress({ documentId, interviewId }: { documentId: number; interviewId: string }) {
  const api = useAuthenticatedApi();
  const { canEdit } = useInterview();
  const [doc, setDoc] = useState<DocumentRecord>();
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const next = await api<DocumentRecord>(`/api/documents/${documentId}`);
        if (!active) return;
        setDoc(next);
        if (next.status === "uploaded" || next.status === "processing") timer = setTimeout(refresh, 2000);
      } catch (err) { if (active) setError(String(err)); }
    }
    setError("");
    void refresh();
    return () => { active = false; clearTimeout(timer); };
  }, [api, documentId, attempt]);

  async function retry() {
    if (!canEdit) return;
    setBusy(true);
    try {
      await api(`/api/interviews/${interviewId}/retry`, { method: "POST" });
      setDoc(undefined);
      setAttempt(value => value + 1);
    } catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }

  if (error) return <p role="alert">{error} <button onClick={() => setAttempt(value => value + 1)}>Refresh status</button></p>;
  if (doc?.status === "failed") return <>
    <p role="alert">Transcript indexing failed. {doc.error}</p>
    {canEdit && <button className="document-text-action" disabled={busy} onClick={retry}>Retry indexing</button>}
  </>;
  return <p key={doc?.status === "ready" ? "ready" : "pending"} className="motion-fade" role="status">{doc?.status === "ready" ? "Transcript ready" : "Your confirmed transcript is being indexed."}</p>;
}

// the transcript was deleted from documents. confirming the saved answers again rebuilds it
function RebuildTranscript({ record }: { record: InterviewRecord }) {
  const { save } = useInterview();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function rebuild() {
    setBusy(true);
    setError("");
    try {
      await save(`/api/interviews/${record.interview_id}/confirm`, {
        method: "POST",
        body: { answers: record.turns.map(turn => ({ id: turn.id, answer: turn.answer })) },
      });
    } catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }

  return <>
    <p>The transcript document was removed.</p>
    {error && <p role="alert">{error}</p>}
    <button className="document-text-action" disabled={busy} onClick={rebuild}>{busy ? "Rebuilding…" : "Rebuild transcript"}</button>
  </>;
}

export function ProcessingStep({ interviewId }: { interviewId?: string }) {
  const { record, error, reload, canEdit } = useInterview();
  return <section className="workspace-empty">
    {record?.confirmed_at ? <span className="processing-emblem" data-building={record.persona_status === "building"} aria-hidden="true">
      <Icon name={record.persona_target === "role" ? "people" : "person"} />
    </span> : <Icon name="knowledge" />}
    {error && record === undefined ? <p role="alert">{error} <button onClick={reload}>Retry</button></p> :
      record === undefined ? <p role="status">Loading interview…</p> :
      record?.confirmed_at ? <>
        <h2>Persona processing</h2>
        <PersonaBuildStatus record={record} />
        {record.document_id ? <DocumentProgress key={record.document_id} documentId={record.document_id} interviewId={record.interview_id} /> :
          (canEdit ? <RebuildTranscript record={record} /> : <p>The transcript document was removed. Only the owner can rebuild it.</p>)}
        <button className="primary" onClick={() => navigate({ id: "interview", step: "sharing", interviewId: record.interview_id })}>Continue to sharing</button>
      </> :
      <><h2>No confirmed transcript</h2><p>Confirm your transcript in Draft review to continue.</p>
        <button className="primary" onClick={() => navigate({ id: "interview", step: "review", interviewId })}>Continue to review</button></>}
  </section>;
}
