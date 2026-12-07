import { useId } from "react";
import type { ConversationDepth } from "../../api/analytics";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { count, Empty, percentOf, share, stateText, type PanelStatus } from "./panelShared";

/** Whether people have a real back and forth or look one thing up, and how long chats run. */
export function DepthPanel({ depth, isLoading, error }: PanelStatus & { depth?: ConversationDepth }) {
  const headingId = useId();
  const ready = !isLoading && !error && depth && depth.conversations > 0 ? depth : undefined;
  const buckets = ready ? [
    { label: "Under 1 Minute", chats: ready.short },
    { label: "1 to 10 Minutes", chats: ready.medium },
    { label: "Over 10 Minutes", chats: ready.long },
  ] : [];
  const most = Math.max(1, ...buckets.map(b => b.chats));
  return <section className="analytics-panel analytics-depth" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Conversation Depth</h2></div><AnalyticsIcon name="depth"/></div>
    {ready
      ? <>
        <dl className="analytics-pattern-stats analytics-response-stats" aria-label="Conversation depth summary">
          <div><dt>Questions per Chat</dt><dd>{ready.avg_questions === null ? "n/a" : ready.avg_questions.toFixed(1)}</dd></div>
          <div><dt>Follow-Up Chats</dt><dd>{percentOf(ready.multi_turn / ready.conversations)}</dd>
            <dd className="analytics-stat-detail">{count(ready.multi_turn)} of {count(ready.conversations)} had more than one question</dd></div>
        </dl>
        <h3 className="analytics-subheading">Estimated Time in Chat</h3>
        <ul className="analytics-ranking analytics-depth-buckets" aria-label="Chats by estimated time in chat">{buckets.map(b => <li key={b.label}>
          <div className="analytics-rank-body">
            <div><span>{b.label}</span><strong>{count(b.chats)}</strong></div>
            <div className="analytics-bar" aria-hidden="true"><span style={{ width: share(b.chats, most) }}/></div>
          </div>
        </li>)}</ul>
      </>
      : <Empty icon="depth" text={stateText({ isLoading, error }, "conversation depth", "No conversations in this period.")}/>}
    <p className="analytics-panel-note">Time in chat is an estimate: replies plus short pauses between questions.</p>
  </section>;
}
