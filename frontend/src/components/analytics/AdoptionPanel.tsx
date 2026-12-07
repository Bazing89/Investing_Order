import { useId } from "react";
import type { Adoption } from "../../api/analytics";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { count, dayLabel, Empty, plural, stateText, type PanelStatus } from "./panelShared";
import { labelIndexes } from "./ActivityChart";

const WIDTH = 480;
const HEIGHT = 160;
const TOP = 16;
const BOTTOM = 22;

/**
 * Who is using the platform (admins only). Renders nothing when adoption is null;
 * while it is undefined the panel shows its loading or error state.
 */
export function AdoptionPanel({ adoption, isLoading, error }: PanelStatus & { adoption?: Adoption | null }) {
  const headingId = useId();
  if (adoption === null) return null;
  const ready = !isLoading && !error ? adoption : undefined;
  return <section className="analytics-panel analytics-adoption" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Adoption</h2></div><AnalyticsIcon name="adoption"/></div>
    {ready && ready.active_users > 0
      ? <>
        <dl className="analytics-pattern-stats" aria-label="Adoption summary">
          <div><dt>Active Users</dt><dd>{count(ready.active_users)}</dd></div>
          <div><dt>New Users</dt><dd>{count(ready.new_users)}</dd><dd className="analytics-stat-detail">First chat in this period</dd></div>
          <div><dt>Returning Users</dt><dd>{count(ready.returning_users)}</dd><dd className="analytics-stat-detail">Also chatted in the previous period</dd></div>
        </dl>
        {ready.weekly.length > 0 && <>
          <h3 className="analytics-subheading">Users per Week</h3>
          <WeeklyBars weekly={ready.weekly}/>
          <p className="analytics-panel-note">Weeks start on Monday. The first and last weeks may be partial.</p>
        </>}
      </>
      : <Empty icon="adoption" text={stateText({ isLoading, error }, "adoption", "No active users in this period yet.")}/>}
  </section>;
}

function WeeklyBars({ weekly }: { weekly: Adoption["weekly"] }) {
  const most = Math.max(1, ...weekly.map(w => w.users));
  const slot = WIDTH / weekly.length;
  const bar = Math.min(36, slot * 0.6);
  const plot = HEIGHT - TOP - BOTTOM;
  const shown = new Set(labelIndexes(weekly.length));
  const summary = "Users per week: " + weekly.map(w => `Week of ${dayLabel(w.week_start)}: ${plural(w.users, "user")}`).join("; ");
  return <div className="analytics-weekly">
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={summary}>
      <line className="analytics-chart-axis" x1={0} x2={WIDTH} y1={TOP + plot} y2={TOP + plot}/>
      {weekly.map((w, i) => {
        const height = w.users / most * plot;
        const x = i * slot + (slot - bar) / 2;
        return <g key={w.week_start}>
          <title>{`Week of ${dayLabel(w.week_start)}: ${plural(w.users, "user")}`}</title>
          {height > 0 && <rect className="analytics-bar-answered" x={x} y={TOP + plot - height} width={bar} height={height} rx={2}/>}
          <text className="analytics-chart-label" x={i * slot + slot / 2} y={TOP + plot - height - 4} textAnchor="middle">{count(w.users)}</text>
          {shown.has(i) && <text className="analytics-chart-label" x={i * slot + slot / 2} y={HEIGHT - 6} textAnchor="middle">{dayLabel(w.week_start)}</text>}
        </g>;
      })}
    </svg>
  </div>;
}
