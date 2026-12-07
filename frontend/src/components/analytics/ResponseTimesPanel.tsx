import { useId } from "react";
import type { ResponseTimes } from "../../api/analytics";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { Empty, plural, stateText, type PanelStatus } from "./panelShared";

/** Milliseconds as seconds with one decimal: "0.8s", "4.2s". */
export const formatSeconds = (ms: number) => `${(ms / 1000).toFixed(1)}s`;

/** How long answered replies took, from question to the end of the reply. */
export function ResponseTimesPanel({ responseTimes, isLoading, error }: PanelStatus & { responseTimes?: ResponseTimes }) {
  const headingId = useId();
  const ready = !isLoading && !error ? responseTimes : undefined;
  const measured = ready && ready.replies_measured > 0 && ready.median_ms !== null ? ready : undefined;
  return <section className="analytics-panel analytics-response" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Response Times</h2></div><AnalyticsIcon name="responseTime"/></div>
    {measured
      ? <>
        <dl className="analytics-pattern-stats analytics-response-stats" aria-label="Response time summary">
          <div><dt>Median</dt><dd>{formatSeconds(measured.median_ms ?? 0)}</dd></div>
          <div><dt>95th Percentile</dt><dd>{measured.p95_ms === null ? "n/a" : formatSeconds(measured.p95_ms)}</dd></div>
        </dl>
        <p className="analytics-panel-note analytics-response-basis">From {plural(measured.replies_measured, "answered reply", "answered replies")}</p>
      </>
      : <Empty icon="responseTime" text={stateText({ isLoading, error }, "response times", "No answered replies in this period yet.")}/>}
    <p className="analytics-panel-note">No-answer replies skip the model, so they're not included.</p>
  </section>;
}
