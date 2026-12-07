import { useEffect, useState } from "react";
import { useInterview, type InterviewRecord } from "../../workspace/InterviewState";

// reloads the interview every 2 seconds while its persona is being built
export function usePollWhileBuilding() {
  const { record, reload } = useInterview();
  const building = !!record?.confirmed_at && record.persona_status === "building";
  useEffect(() => {
    if (!building) return;
    const timer = window.setInterval(() => { void reload(); }, 2000);
    return () => window.clearInterval(timer);
  }, [building, reload]);
}

const MESSAGES: Record<string, string> = {
  building: "Building your persona from the confirmed transcript…",
  drafted: "Your persona draft is ready. Choose who can consult it in Sharing.",
  unbuilt: "This transcript was confirmed before personas were built automatically.",
  deferred: "Another version of this persona is waiting for review. Your interview is added as soon as that review is decided.",
};

export function PersonaBuildStatus({ record }: { record: InterviewRecord }) {
  const { save, canEdit } = useInterview();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  usePollWhileBuilding();
  const status = record.persona_status ?? "unbuilt";

  async function retry() {
    setBusy(true);
    setError("");
    try {
      await save(`/api/interviews/${record.interview_id}/persona/retry`, { method: "POST" });
    } catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }

  const target = record.persona_target === "role" ? `the ${record.role ?? "role"} persona` : "your persona";
  return <div className="persona-build" data-status={status}>
    <p className="eyebrow">Persona · {target}</p>
    {status === "failed"
      ? <p role="alert">{record.persona_error ?? "The persona couldn't be built."}</p>
      : <p key={status} className="motion-fade" role="status">{MESSAGES[status]}</p>}
    {error && <p role="alert">{error}</p>}
    {canEdit && (status === "failed" || status === "deferred" || status === "unbuilt") &&
      <button className="document-text-action" disabled={busy} onClick={retry}>
        {busy ? "Starting…" : status === "unbuilt" ? "Build persona" : "Retry building the persona"}</button>}
  </div>;
}
