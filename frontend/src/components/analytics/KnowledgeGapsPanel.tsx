import { useId } from "react";
import type { KnowledgeGaps } from "../../api/analytics";
import { PersonaIcon } from "../layout/PersonaIcon";
import { count, Empty, plural, shortDate, SrOnly, stateText, type PanelStatus } from "./panelShared";

// "Interview" is what the API sends when the interview has no named subject.
const whose = (subject: string) => subject === "Interview" ? "Interview" : `Interview with ${subject}`;

/** Questions personas could not answer and gaps the interviewer flagged: material for the next interview. */
export function KnowledgeGapsPanel({ gaps, isLoading, error }: PanelStatus & { gaps?: KnowledgeGaps }) {
  const headingId = useId();
  const ready = !isLoading && !error ? gaps : undefined;
  const hasAny = !!ready && (ready.unanswered.length > 0 || ready.interview_gaps.length > 0);
  return <section className="analytics-panel analytics-gaps" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Knowledge Gaps</h2><p className="analytics-panel-subtitle">Ask these in the next interview</p></div>
      {ready && <span className="analytics-badge">{plural(ready.unanswered_total + ready.interview_gaps_total, "gap")}</span>}</div>
    {ready && hasAny
      ? <div className="analytics-gaps-body">
        <div>
          <h3 className="analytics-subheading">Unanswered Questions</h3>
          {ready.unanswered.length
            ? <ol className="analytics-gap-list" aria-label="Unanswered questions">{ready.unanswered.map(q => <li key={`${q.persona_id}:${q.question}`}>
                <div className="analytics-gap-main"><span><q>{q.question}</q></span><strong>{count(q.asks)}<SrOnly>{q.asks === 1 ? " ask" : " asks"}</SrOnly></strong></div>
                <p className="analytics-rank-meta">Asked of <PersonaIcon personaId={q.persona_id} kind={q.persona_kind}/>{q.persona}, last {shortDate(q.last_asked)}</p>
              </li>)}</ol>
            : <p className="analytics-part-empty">No unanswered questions in this period.</p>}
          {ready.unanswered_total > ready.unanswered.length && <p className="analytics-panel-note">Showing {count(ready.unanswered.length)} of {count(ready.unanswered_total)}</p>}
        </div>
        <div>
          <h3 className="analytics-subheading">Flagged in Interviews</h3>
          {ready.interview_gaps.length
            ? <ul className="analytics-gap-list" aria-label="Flagged in interviews">{ready.interview_gaps.map((g, index) => <li key={`${g.interview_id}:${g.topic}:${index}`}>
                <div className="analytics-gap-main"><span className="analytics-gap-topic">{g.topic}</span></div>
                <p className="analytics-gap-text">{g.gap}</p>
                <p className="analytics-rank-meta">{whose(g.subject)}</p>
              </li>)}</ul>
            : <p className="analytics-part-empty">No gaps flagged in interviews in this period.</p>}
          {ready.interview_gaps_total > ready.interview_gaps.length && <p className="analytics-panel-note">Showing {count(ready.interview_gaps.length)} of {count(ready.interview_gaps_total)}</p>}
        </div>
      </div>
      : <Empty icon="gaps" text={stateText({ isLoading, error }, "knowledge gaps", "No gaps found in this period.")}/>}
    {ready && <p className="analytics-panel-note">Questions under three words (like “hi”) and replies that failed with an error aren't listed, so this count can be lower than Not Answered in Daily Activity.</p>}
  </section>;
}
