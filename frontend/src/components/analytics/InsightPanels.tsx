import { Fragment, useId } from "react";
import type { CommonQuestion, InterviewPatterns } from "../../api/analytics";
import { PersonaIcon } from "../layout/PersonaIcon";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { count, Empty, percentOf, plural, type PanelStatus } from "./panelShared";

// one persona reads "Asked of X", several list their counts so the split is visible. each name
// gets its one person / team / documents icon in front, the same ones the sidebar uses
const askedOf = (personas: CommonQuestion["personas"]) => personas.map((p, i) => <Fragment key={p.persona_id ?? "all"}>
  {i > 0 && ", "}<PersonaIcon personaId={p.persona_id} kind={p.persona_kind}/>{personas.length === 1 ? p.persona : `${p.persona} (${p.asks})`}
</Fragment>);

/** The most asked questions in the range, with who they were asked of. */
export function CommonQuestionsPanel({ questions, isLoading, error }: PanelStatus & { questions: CommonQuestion[] | undefined }) {
  const headingId = useId();
  const rows = questions ?? [];
  const most = Math.max(1, ...rows.map(q => q.asks));
  return <section className="analytics-panel" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Common Questions</h2></div><AnalyticsIcon name="questions"/></div>
    {rows.length
      ? <ol className="analytics-ranking" aria-label="Common Questions">{rows.map((q, index) => <li key={q.question}>
          <span className="analytics-rank">{String(index + 1).padStart(2, "0")}</span>
          <div className="analytics-rank-body">
            {/* what someone typed, word for word, so it's quoted */}
            <div><span><q>{q.question}</q></span><strong>{count(q.asks)}</strong></div>
            <div className="analytics-bar" aria-hidden="true"><span style={{ width: `${q.asks / most * 100}%` }}/></div>
            {q.personas.length > 0 && <p className="analytics-rank-meta">Asked of {askedOf(q.personas)}</p>}
          </div>
        </li>)}</ol>
      : <Empty icon="questions" text={isLoading ? "Loading questions…" : error ? "Questions could not be loaded." : "No typed questions in this period yet."}/>}
    <p className="analytics-panel-note">Questions people typed. Suggested starter questions are left out.</p>
  </section>;
}

/** How interviews in the range went: answer length, follow-ups and the topics covered most. */
export function InterviewPatternsPanel({ patterns, isLoading, error }: PanelStatus & { patterns: InterviewPatterns | undefined }) {
  const headingId = useId();
  const most = Math.max(1, ...(patterns?.topics ?? []).map(t => t.answers));
  return <section className="analytics-panel" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Interview Answer Patterns</h2></div>
      <span className="analytics-badge">{patterns ? plural(patterns.interviews, "interview") : "-"}</span></div>
    {patterns && patterns.answers > 0
      ? <>
        <dl className="analytics-pattern-stats" aria-label="Interview answer summary">
          <div><dt>Answers</dt><dd>{count(patterns.answers)}</dd></div>
          <div><dt>Average Answer</dt><dd>{patterns.avg_answer_words === null ? "n/a" : `${Math.round(patterns.avg_answer_words)} words`}</dd></div>
          <div><dt>Topics Needing a Follow-Up</dt><dd>{patterns.follow_up_rate === null ? "n/a" : percentOf(patterns.follow_up_rate)}</dd>
            {patterns.topics_covered > 0 && <dd className="analytics-stat-detail">{count(patterns.topics_followed_up)} of {plural(patterns.topics_covered, "topic")}</dd>}</div>
        </dl>
        {patterns.topics.length > 0 && <>
          <h3 className="analytics-subheading">Most Covered Topics</h3>
          <ol className="analytics-ranking" aria-label="Most covered interview topics">{patterns.topics.map((t, index) => <li key={t.topic}>
            <span className="analytics-rank">{String(index + 1).padStart(2, "0")}</span>
            <div className="analytics-rank-body">
              <div><span>{t.topic}</span><strong>{count(t.answers)}</strong></div>
              <div className="analytics-bar" aria-hidden="true"><span style={{ width: `${t.answers / most * 100}%` }}/></div>
              <p className="analytics-rank-meta">{plural(t.interviews, "interview")}</p>
            </div>
          </li>)}</ol>
        </>}
      </>
      : <Empty icon="interview" text={isLoading ? "Loading interview patterns…" : error ? "Interview patterns could not be loaded." : "No interview answers in this period yet."}/>}
  </section>;
}
