import { useId } from "react";
import type { DocumentCitations } from "../../api/analytics";
import { PersonaIcon } from "../layout/PersonaIcon";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { count, Empty, percentOf, plural, share, shortDate, SrOnly, stateText, type PanelStatus } from "./panelShared";

/** Which persona sources answers cited, and which none cited in the selected period. */
export function CitationsPanel({ citations, isLoading, error }: PanelStatus & { citations?: DocumentCitations }) {
  const headingId = useId();
  const ready = !isLoading && !error ? citations : undefined;
  if (!ready) return <section className="analytics-panel" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Document Citations</h2></div><AnalyticsIcon name="citations"/></div>
    <Empty icon="citations" text={stateText({ isLoading, error }, "document citations", "No citation data in this period yet.")}/>
  </section>;
  const most = Math.max(1, ...ready.cited.map(d => d.answers));
  // the API sends the first few uncited sources; the total comes from the coverage counts
  const uncitedTotal = Math.max(ready.sources - ready.sources_cited, ready.never_cited.length);
  return <section className="analytics-panel analytics-citations" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Document Citations</h2></div><AnalyticsIcon name="citations"/></div>
    <dl className="analytics-citation-stats" aria-label="Citation summary">
      <div><dt>Persona Sources Cited</dt><dd>{ready.sources
        ? `${count(ready.sources_cited)} of ${count(ready.sources)} (${percentOf(ready.sources_cited / ready.sources)})`
        : "No published persona sources yet"}</dd></div>
      <div><dt>Answers with Citations</dt><dd>{plural(ready.answers_with_citations, "answer")} cited a document</dd></div>
    </dl>
    <h3 className="analytics-subheading">Most Cited Documents</h3>
    {ready.cited.length
      ? <ol className="analytics-ranking" aria-label="Most cited documents">{ready.cited.map((doc, index) => <li key={doc.document_id}>
          <span className="analytics-rank">{String(index + 1).padStart(2, "0")}</span>
          <div className="analytics-rank-body">
            <div><span>{doc.title}</span><strong>{count(doc.answers)}<SrOnly>{doc.answers === 1 ? " answer" : " answers"}</SrOnly></strong></div>
            <div className="analytics-bar" aria-hidden="true"><span style={{ width: share(doc.answers, most) }}/></div>
            <p className="analytics-rank-meta">Last cited {shortDate(doc.last_cited)}</p>
          </div>
        </li>)}</ol>
      : <p className="analytics-part-empty">No answers cited a document in this period.</p>}
    <h3 className="analytics-subheading">Not Cited in This Period</h3>
    <p className="analytics-panel-note analytics-note-tight">Persona sources no answer cited in the selected period. They may have been cited before it.</p>
    {ready.never_cited.length
      ? <ul className="analytics-uncited" aria-label="Not cited in this period">{ready.never_cited.map(doc => <li key={doc.document_id}>
          <span>{doc.title}</span><span className="analytics-rank-meta"><PersonaIcon personaId={doc.persona_id} kind={doc.persona_kind}/>{doc.persona}</span>
        </li>)}</ul>
      : <p className="analytics-part-empty">{ready.sources ? "Every source was cited at least once in this period." : "No persona sources to check."}</p>}
    {uncitedTotal > ready.never_cited.length && <p className="analytics-panel-note">
      Showing the first {count(ready.never_cited.length)} of {count(uncitedTotal)} uncited sources.</p>}
  </section>;
}
