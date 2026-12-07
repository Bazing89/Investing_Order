import { CaptureReport } from "../components/knowledge/CaptureReport";
import { EmbeddingMap } from "../components/analytics/EmbeddingMap";
import { CommonQuestionsPanel, InterviewPatternsPanel } from "../components/analytics/InsightPanels";
import { MetricTiles } from "../components/analytics/MetricTiles";
import { ActivityChart } from "../components/analytics/ActivityChart";
import { OutcomesPanel } from "../components/analytics/OutcomesPanel";
import { KnowledgeGapsPanel } from "../components/analytics/KnowledgeGapsPanel";
import { CitationsPanel } from "../components/analytics/CitationsPanel";
import { PilotMeasuresPanel } from "../components/analytics/PilotMeasuresPanel";
import { AdoptionPanel } from "../components/analytics/AdoptionPanel";
import { ReviewPipelinePanel } from "../components/analytics/ReviewPipelinePanel";
import { ResponseTimesPanel } from "../components/analytics/ResponseTimesPanel";
import { RetainedKnowledgeCallout } from "../components/analytics/RetainedKnowledgeCallout";
import { HighlightsPanel } from "../components/analytics/HighlightsPanel";
import { DepthPanel } from "../components/analytics/DepthPanel";
import { RangePicker, rangeDates, spanDays, todayUtc } from "../components/analytics/RangePicker";
import { Empty, formatUsage, percentOf, plural, rangeLabel } from "../components/analytics/panelShared";
import { AnalyticsIcon } from "../components/analytics/AnalyticsIcons";
import { downloadCsv } from "../lib/csv";
import { rangeQuery, type AnalyticsRange, type PersonaKind, type PersonaUserUsage } from "../api/analytics";
import { PersonaIcon } from "../components/layout/PersonaIcon";
import { useEffect, useRef, useState } from "react";
import { Icon } from "../components/ui/Icon";
import { useAuth } from "../auth/AuthContext";
import { isAdmin } from "../auth/roles";
import { useChatAnalytics } from "../hooks/useChatAnalytics";
import "../styles/analytics.css";
import "../styles/analytics-header.css";

export { formatUsage };

// how long the intro animations (highlights wave, bars, donut) get after the first data arrives.
// after that they're switched off, so later range changes don't replay them
const INTRO_MS = 1600;

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const percent = (rate: number | null) => rate === null ? "n/a" : percentOf(rate);
// a persona that misses this often, over enough questions to mean something, needs more captured
const WEAK_RATE = 0.6;
const ENOUGH_QUESTIONS = 3;

type PersonaTotal = { name: string; kind: PersonaKind; conversations: number; requests: number; answered: number; errors: number };

/** Every user's use of each persona added up, most conversations first. */
export function rankPersonas(rows: PersonaUserUsage[], limit = 5) {
  const totals = new Map<number, PersonaTotal>();
  for (const row of rows) {
    const total = totals.get(row.persona_id) ?? { name: row.persona, kind: row.persona_kind, conversations: 0, requests: 0, answered: 0, errors: 0 };
    total.conversations += row.conversations;
    total.requests += row.requests;
    total.answered += row.answered;
    total.errors += row.errors ?? 0;
    totals.set(row.persona_id, total);
  }
  return [...totals.entries()].sort((a, b) => b[1].conversations - a[1].conversations || a[1].name.localeCompare(b[1].name)).slice(0, limit);
}

export const needsKnowledge = (p: PersonaTotal) => p.requests >= ENOUGH_QUESTIONS && p.answered / p.requests < WEAK_RATE;

function exportUsage(rows: PersonaUserUsage[], everyone: boolean, from: string, to: string) {
  const header = ["Persona", ...(everyone ? ["User"] : []), "Conversations", "Messages", "Questions", "Answered", "Answer Rate", "Errors", "Time in Chat (Minutes)", "Last Used"];
  const body = rows.map(row => [
    row.persona, ...(everyone ? [row.user] : []), row.conversations, row.messages, row.requests, row.answered,
    row.answered_rate === null ? "" : percentOf(row.answered_rate), row.errors ?? 0,
    Math.round(row.usage_ms / 60000), row.last_used,
  ]);
  downloadCsv(`persona-usage-${from}-to-${to}.csv`, [header, ...body]);
}

export function AnalyticsPage() {
  const [showCaptures, setShowCaptures] = useState(false);
  const [showTopics, setShowTopics] = useState(false);
  const [range, setRange] = useState<AnalyticsRange>({ days: 30 });
  const { data: response, isLoading, error, reload } = useChatAnalytics(range);
  const { user } = useAuth();
  // Hide previous-range values while refreshing and after a failed request.
  const data = isLoading || error ? null : response;
  // the backend decides whose data this is. until its first answer, go by the role so the heading doesn't jump
  const orgView = response ? response.scope === "all" : isAdmin(user);
  // the shown range's length, for "vs previous 30 days" (the period before is always just as long)
  const days = response ? spanDays(response.from, response.to) : 30;
  const status = { isLoading, error };
  const ranked = rankPersonas(data?.persona_users ?? []);
  const topics = [...(data?.topics ?? [])].sort((a, b) => b.questions - a.questions);
  const maxTopic = Math.max(1, ...topics.map(t => t.questions));
  const empty = isLoading ? "Loading analytics…" : error ? "Analytics unavailable." : "No personas used yet.";
  // the charts are rebuilt after every load, so the intro only plays while this class is on the page
  const [intro, setIntro] = useState(true);
  const loaded = !!response;
  useEffect(() => {
    if (!loaded || !intro) return;
    const timer = setTimeout(() => setIntro(false), INTRO_MS);
    return () => clearTimeout(timer);
  }, [loaded, intro]);
  // closing highlights takes its button away, so keyboard focus goes to the page title instead of the top
  const titleRef = useRef<HTMLHeadingElement>(null);
  return <main className={`content-page analytics-page${intro ? " analytics-intro" : ""}`}>
    <header className="analytics-heading">{orgView && <h1 ref={titleRef} tabIndex={-1}>Organization Analytics</h1>}
      {/* only admins get the pill, it's the reminder that these numbers cover everyone. "Your Analytics" says enough
          on its own, so for everyone else the title takes the pill's spot and shares the line with the dates */}
      <div className="analytics-toolbar">{orgView
        ? <p className="analytics-scope"><Icon name="shield"/><strong>Admin View</strong><span>Showing every user's activity</span></p>
        : <h1 ref={titleRef} tabIndex={-1}>Your Analytics</h1>}
        {/* always rendered, so the toolbar keeps its shape while a range loads */}
        <p className="analytics-context" aria-busy={isLoading || undefined}>{data && <><span className="analytics-context-dates">{rangeLabel(data.from, data.to)}</span>
          <span>{data.to === todayUtc() ? "Dates are UTC and include today so far" : "Dates are UTC"}</span></>}</p>
        {/* the range just asked for, not the last one that loaded, so custom dates never start from a stale range */}
        <RangePicker shown={rangeDates(range)} onChange={setRange}/></div></header>
    {error && <div className="analytics-notice" role="alert">Could not load analytics: {error} <button type="button" onClick={() => void reload()}>Retry</button></div>}
    {isLoading && <p role="status">Loading analytics…</p>}
    {data?.conversations === 0 && <div className="analytics-notice">No chats in this period. Try a longer date range.</div>}
    <div className="analytics-body" aria-busy={isLoading}>
      <RetainedKnowledgeCallout retained={data?.retained}/>
      <HighlightsPanel data={data ?? undefined} {...status} onClose={() => titleRef.current?.focus()}/>
      <MetricTiles data={data ?? undefined} previous={data?.previous} days={days} {...status}/>
      {/* the chart gets three of the four tile columns, so its edge lines up with the tiles above */}
      <div className="analytics-row analytics-row-lead">
        <ActivityChart daily={data?.daily} {...status}/>
        <OutcomesPanel outcomes={data?.outcomes} {...status}/>
      </div>
      <div className="analytics-row">
        <section className="analytics-panel" aria-labelledby="personas-heading"><div className="analytics-panel-heading"><div><h2 id="personas-heading">Most Used Personas</h2></div><AnalyticsIcon name="personas"/></div>
          {ranked.length ? <ol className="analytics-ranking">{ranked.map(([id, persona], index) => <li key={id}><span className="analytics-rank">{String(index + 1).padStart(2, "0")}</span><div className="analytics-rank-body"><div><span><PersonaIcon personaId={id} kind={persona.kind}/>{persona.name}</span><strong>{plural(persona.conversations, "chat")}</strong></div><div className="analytics-bar" aria-hidden="true"><span style={{ width: `${persona.conversations / Math.max(1, ranked[0][1].conversations) * 100}%` }}/></div>
            <p className="analytics-rank-meta">{persona.requests ? `${percent(persona.answered / persona.requests)} answered (${persona.answered} of ${persona.requests})` : "No finished questions"}{persona.errors > 0 && `, ${plural(persona.errors, "error")}`}{needsKnowledge(persona) && <span className="analytics-flag">Needs More Knowledge</span>}</p></div></li>)}</ol> : <Empty icon="personas" text={empty}/>}
          {ranked.some(([, persona]) => needsKnowledge(persona)) && <p className="analytics-panel-note">Flagged personas answered under {Math.round(WEAK_RATE * 100)}% of at least {ENOUGH_QUESTIONS} questions. Their unanswered questions are listed under Knowledge Gaps.</p>}
        </section>
        <section className="analytics-panel analytics-topics" aria-label="Common Topics"><div className="analytics-panel-heading"><div><h2>Common Topics</h2></div><span className="analytics-badge">{data ? plural(topics.length, "topic") : "-"}</span></div>
          <table aria-label="Common Topics"><thead><tr><th scope="col">Topic</th><th scope="col">Questions</th></tr></thead><tbody>{topics.length ? (showTopics ? topics : topics.slice(0, 5)).map(topic => <tr key={topic.topic}><th scope="row">{topic.topic}</th><td><div className="analytics-topic-value"><div className="analytics-bar" aria-hidden="true"><span style={{ width: `${topic.questions / maxTopic * 100}%` }}/></div><strong>{topic.questions}</strong></div></td></tr>) : <tr><td colSpan={2} className="analytics-table-empty">{isLoading ? "Loading topics…" : error ? "Topics could not be loaded." : "No topics recorded in this period yet."}</td></tr>}</tbody></table>
          {topics.length > 5 && <button className="analytics-text-button" type="button" aria-expanded={showTopics} onClick={() => setShowTopics(value => !value)}>{showTopics ? "Show Top Five Topics" : `View All ${topics.length} Topics`}<Icon name="chevron"/></button>}
        </section>
      </div>
      <div className="analytics-row">
        <KnowledgeGapsPanel gaps={data?.gaps} {...status}/>
        <CitationsPanel citations={data?.citations} {...status}/>
      </div>
      <div className="analytics-row">
        <CommonQuestionsPanel questions={data?.questions} isLoading={isLoading} error={error}/>
        <InterviewPatternsPanel patterns={data?.interviews} isLoading={isLoading} error={error}/>
      </div>
      {/* the panels below are only shown in the organization view. a regular user's page ends with their questions.
          this is just layout, the API already limits every panel to the caller's own data */}
      {orgView && <>
      <PilotMeasuresPanel pilot={data?.pilot} {...status}/>
      {/* admins get adoption next to depth, which moves the two small panels onto their own line, side by side */}
      <div className="analytics-row">
        <DepthPanel depth={data?.depth} {...status}/>
        <AdoptionPanel adoption={data?.adoption} {...status}/>
        <div className="analytics-stack">
          <ResponseTimesPanel responseTimes={data?.response_times} {...status}/>
          <ReviewPipelinePanel review={data?.review} {...status}/>
        </div>
      </div>
      <details className="analytics-panel analytics-persona-users"><summary className="analytics-panel-heading"><span><strong>Usage Details</strong><span className="analytics-details-description">Persona activity{orgView ? " by user" : ""}, messages, and last use</span></span><Icon name="chevron"/></summary>
        {data && data.persona_users.length > 0 && <div className="analytics-details-actions"><button type="button" className="analytics-secondary-button" onClick={() => exportUsage(data.persona_users, orgView, data.from, data.to)}>Export CSV</button></div>}
        <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label="Persona usage details"><table aria-label={`Persona usage${orgView ? " by user" : ""}`}><thead><tr><th scope="col">Persona</th>{orgView && <th scope="col">User</th>}<th scope="col">Conversations</th><th scope="col">Messages</th><th scope="col">Answered</th><th scope="col">Errors</th><th scope="col">Time in Chat</th><th scope="col">Last Used</th></tr></thead><tbody>{data?.persona_users.length ? data.persona_users.map(row => <tr key={`${row.persona_id}:${row.user_id}`}><th scope="row"><PersonaIcon personaId={row.persona_id} kind={row.persona_kind}/>{row.persona}</th>{orgView && <td>{row.user}</td>}<td>{row.conversations}</td><td>{row.messages}</td><td><span className="analytics-answer-badge">{row.answered} of {row.requests} ({percent(row.answered_rate)})</span></td><td>{row.errors ?? 0}</td><td>{formatUsage(row.usage_ms)}</td><td>{when(row.last_used)}</td></tr>) : <tr><td colSpan={orgView ? 8 : 7} className="analytics-table-empty">{empty}</td></tr>}</tbody></table></div>
      </details>
      <details className="analytics-panel analytics-persona-users analytics-capture-disclosure" onToggle={event => setShowCaptures(event.currentTarget.open)}>
        <summary className="analytics-panel-heading"><span><strong>Knowledge Capture</strong><span className="analytics-details-description">Interview progress and contributed documents in this period</span></span><Icon name="chevron"/></summary>
        {showCaptures && <CaptureReport key={rangeQuery(range)} range={range}/>}
      </details>
      </>}
    </div>
    {orgView && <EmbeddingMap />}
  </main>;
}
