import { Icon } from "../ui/Icon";
import { useState } from "react";
import { downloadDocument } from "../../api/documents";
import { useAuthenticatedOperation } from "../../auth/useAuthenticatedApi";
import { useContributionDocuments } from "../../workspace/ContributionDocuments";

import { useKnowledgeCoverage } from "../../hooks/useKnowledgeCoverage";

const verdicts = {
  needs_information: "Needs more information",
  starting_point: "Useful starting point",
  well_covered: "Well covered for the reviewed topics",
};
const readinessLabels = {
  enough: "Enough to begin the interview",
  more_information: "More information recommended",
  unable_to_assess: "Unable to assess from these excerpts",
};
const signalLabels = { experience: "Project experience", reasoning: "Decisions and reasoning", outcomes: "Outcomes and lessons" };
const signalStatuses = { missing: "Not found in excerpts", partial: "Needs more detail", supported: "Supported" };
const topicLabels = { missing: "Missing", partial: "Partial", well_supported: "Well supported" };

export function KnowledgeCoverage({ interviewId, combined = false, contribution = true }: {
  interviewId?: string; combined?: boolean; contribution?: boolean;
} = {}) {
  const { documents } = useContributionDocuments();
  const { coverage: state, coverageLoading, coverageError, retry } =
    useKnowledgeCoverage(documents, interviewId, combined, contribution);
  const count = state ? state.eligible + state.pending + state.failed + state.unavailable : 0;
  const run = useAuthenticatedOperation();
  const [error, setError] = useState("");
  const result = state?.result;
  async function openSource(id: number, filename: string) {
    try { await run(token => downloadDocument(token, id, filename)); }
    catch (err) { setError(String(err)); }
  }
  const waiting = coverageLoading || state?.state === "queued" || state?.state === "running";
  const tone = result?.readiness === "enough" ? "ready" : result?.readiness === "more_information" ? "attention" : "neutral";
  return <section className={`knowledge-coverage coverage-panel coverage-${tone}`} aria-label="Knowledge coverage">
    <header className="coverage-header">
      <div className="coverage-title"><span className="coverage-icon"><Icon name="knowledge" /></span><h2>{combined ? "Document and interview assessment" : "Document readiness"}</h2></div>
      <span className={`coverage-badge coverage-badge--${tone}`}>{waiting ? "In progress" : result ? "Review complete" : state?.state === "failed" || coverageError ? "Review unavailable" : "Awaiting review"}</span>
    </header>
    {coverageLoading && <p role="status">Loading assessment status…</p>}
    {state && <>
      <p>{contribution && state.scope_label && state.scope_label !== "Supporting documents" && <>{state.scope_label} · </>}{count} supporting {count === 1 ? "document" : "documents"}{combined && " + 1 interview"} · {state.eligible} ready</p>
      {state.pending > 0 && <p role="status">{state.pending} {state.pending === 1 ? "document" : "documents"} still processing.</p>}
      {state.state === "queued" && !state.message && <p className="coverage-progress" role="status">Your document assessment is queued.</p>}
      {state.state === "running" && !state.message && <p className="coverage-progress" role="status">{combined ? "Reviewing your documents and interview answers." : "Assessing your documents and preparing suggestions."}</p>}
      {state.failed > 0 && <p>{state.failed} documents could not be processed. Their content is not included.</p>}
      {state.unavailable > 0 && <p>{state.unavailable} documents are not currently searchable.</p>}
      {state.state === "not_checked" && <p>Upload supporting documents to receive automatic suggestions.</p>}
      {state.message && <p role="status">{state.message}</p>}
    </>}
    {coverageError && <p role="status">{coverageError}</p>}
    {error && <p role="alert">{error}</p>}
    {(coverageError || state?.state === "failed") &&
      <button type="button" className="document-text-action" onClick={retry}>Retry assessment</button>}
    {result && <div className="coverage-result" aria-live="polite">
      <div className="coverage-verdict"><span className="coverage-verdict-icon" aria-hidden="true">{tone === "ready" ? "\u2713" : tone === "attention" ? "+" : "?"}</span><div><h3>{!combined && result.mode === "ai" && result.readiness ? readinessLabels[result.readiness] : verdicts[result.overall]}</h3>
      {result.readiness_reason && <p>{result.readiness_reason}</p>}</div></div>
      {result.signals && <><h3 className="coverage-section-title">Coverage at a glance</h3><ul className="coverage-grid">
        {(Object.keys(signalLabels) as Array<keyof typeof signalLabels>).map(key => <li key={key} className={`coverage-signal coverage-signal--${result.signals![key].status}`}>
          <h4>{signalLabels[key]}</h4><span className="coverage-signal-status">{signalStatuses[result.signals![key].status]}</span>
          <p>{result.signals![key].explanation}</p>
        </li>)}
      </ul></>}

      <ul className="coverage-topics">{result.topics.map(item => <li key={item.topic}>
        <div className="section-heading"><h4>{item.topic}</h4><span className={`coverage-status coverage-${item.status}`}>{topicLabels[item.status]}</span></div>
        {item.evidence.length > 0 ? <details><summary>View supporting evidence</summary>
          {item.evidence.map((source, index) => <figure key={`${source.section_id}-${index}`}>
            <blockquote>{source.quote}</blockquote>
            <figcaption><button type="button" className="document-text-action" onClick={() => void openSource(source.document_id, source.filename)}>{source.filename}</button>
              {source.heading && <> · {source.heading}</>}{source.page !== null && <> · Page {source.page}</>}{source.source_kind === "interview" && " · Confirmed interview"}
            </figcaption>
          </figure>)}
        </details> : <p>No supporting evidence found in the reviewed text.</p>}
      </li>)}</ul>
      {result.suggestions.length > 0 && <><h3 className="coverage-section-title">{result.readiness === "enough" ? "Ways to strengthen this further" : "What would help next"}</h3><ol className="coverage-suggestions">{result.suggestions.map((item, index) => <li key={index}>
        <span className="coverage-step-number" aria-hidden="true">{index + 1}</span><div>
        <h4>{item.topic}</h4><p>{item.gap}</p><span className="coverage-material"><Icon name="attach" />{item.document_type}</span><p>{item.information}</p></div>
      </li>)}</ol></>}
    </div>}
  </section>;
}
