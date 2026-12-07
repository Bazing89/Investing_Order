import type { ChatAnalytics, PeriodTotals } from "../../api/analytics";
import { AnalyticsIcon, type AnalyticsIconName } from "./AnalyticsIcons";
import { count, formatUsage, percentOf, plural, wholePercent, type PanelStatus } from "./panelShared";

/** The headline totals for the selected range; a whole ChatAnalytics response fits. */
export type TileTotals = Pick<ChatAnalytics, "conversations" | "requests" | "answered" | "answered_rate" | "usage_ms" | "used_personas">;

export type Change = { text: string; direction: "up" | "down" | "flat" | "new" } | null;

/** Relative change against the previous period, or null when both are zero. */
export function relativeChange(current: number, previous: number, days: number): Change {
  if (current === 0 && previous === 0) return null;
  if (previous === 0) return { text: "New", direction: "new" };
  if (current === previous) return { text: `No change vs previous ${plural(days, "day")}`, direction: "flat" };
  const pct = (current - previous) / previous * 100;
  // Under 1% keeps a decimal so a real change never reads as "+0%", and a drop to 1 (or a near
  // doubling) never rounds up to a round 100% (the same rule as wholePercent). Even smaller
  // changes read "<0.1%" instead of "0.0%".
  const tenths = Math.abs(pct).toFixed(1);
  const size = Math.abs(pct) >= 1 ? String(wholePercent(Math.abs(pct) / 100)) : tenths === "0.0" ? "<0.1" : tenths;
  return { text: `${pct > 0 ? "+" : "-"}${size}% vs previous ${plural(days, "day")}`, direction: pct > 0 ? "up" : "down" };
}

/** Change in percentage points between two rates, compared as they are shown (whole percents). */
export function pointsChange(current: number | null, previous: number | null, days: number): Change {
  if (current === null) return null;
  if (previous === null) return { text: "New", direction: "new" };
  const points = wholePercent(current) - wholePercent(previous);
  if (points === 0) return { text: `No change vs previous ${plural(days, "day")}`, direction: "flat" };
  return { text: `${points > 0 ? "+" : "-"}${Math.abs(points)} ${Math.abs(points) === 1 ? "pt" : "pts"} vs previous ${plural(days, "day")}`, direction: points > 0 ? "up" : "down" };
}

type Tile = { label: string; icon: AnalyticsIconName; value?: string; detail?: string; change: Change; neutral?: boolean };

/** The four headline numbers, each with its change against the period before. */
export function MetricTiles({ data, previous, days, isLoading, error }: PanelStatus & { data?: TileTotals; previous?: PeriodTotals; days: number }) {
  const ready = !isLoading && !error && data ? data : undefined;
  const before = ready ? previous : undefined;
  const tiles: Tile[] = [
    { label: "Conversations", icon: "questions", value: ready ? count(ready.conversations) : undefined,
      change: ready && before ? relativeChange(ready.conversations, before.conversations, days) : null },
    { label: "Answer Rate", icon: "answerRate", value: ready ? (ready.answered_rate === null ? "n/a" : percentOf(ready.answered_rate)) : undefined,
      detail: ready ? `${count(ready.answered)} of ${plural(ready.requests, "question")} answered` : undefined,
      change: ready && before ? pointsChange(ready.answered_rate, before.answered_rate, days) : null },
    { label: "Personas in Use", icon: "personas", value: ready ? count(ready.used_personas) : undefined,
      change: ready && before ? relativeChange(ready.used_personas, before.used_personas, days) : null },
    // More or less time in chat is neither good nor bad, so its change stays a neutral colour.
    { label: "Time in Chat", icon: "time", value: ready ? formatUsage(ready.usage_ms) : undefined, neutral: true,
      change: ready && before ? relativeChange(ready.usage_ms, before.usage_ms, days) : null },
  ];
  return <div className="analytics-tiles">
    <dl className="analytics-metrics" aria-label="Usage summary" aria-busy={isLoading}>{tiles.map(tile => <div key={tile.label}>
      <dt>{tile.label}<span className="analytics-metric-icon"><AnalyticsIcon name={tile.icon}/></span></dt>
      <dd className={isLoading ? "analytics-skeleton" : ""}>{tile.value ?? "-"}</dd>
      {tile.detail && <dd className="analytics-tile-detail">{tile.detail}</dd>}
      {tile.change && <dd className={`analytics-tile-change analytics-change-${tile.neutral && tile.change.direction !== "new" ? "neutral" : tile.change.direction}`}>{tile.change.text}</dd>}
    </div>)}</dl>
    {error && !isLoading && <p className="analytics-panel-note analytics-tiles-error">Totals could not be loaded.</p>}
  </div>;
}
