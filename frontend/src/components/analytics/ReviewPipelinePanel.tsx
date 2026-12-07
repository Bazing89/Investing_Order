import { useId } from "react";
import type { ReviewFunnel } from "../../api/analytics";
import { Empty, formatHours, plural, share, stateText, type PanelStatus } from "./panelShared";

const STAGES = [
  { key: "draft", label: "Draft" },
  { key: "in_review", label: "In Review" },
  { key: "approved", label: "Approved" },
  { key: "published", label: "Published" },
] as const;

/** Where personas sit between draft and published, counted once each by their latest version. */
export function ReviewPipelinePanel({ review, isLoading, error }: PanelStatus & { review?: ReviewFunnel }) {
  const headingId = useId();
  const ready = !isLoading && !error ? review : undefined;
  // every persona sits in one of these by its latest version. published overlaps them
  // (a published persona's latest version is usually approved), so it isn't added
  const total = ready ? ready.draft + ready.in_review + ready.approved + ready.rejected : 0;
  const most = ready ? Math.max(1, ...STAGES.map(s => ready[s.key])) : 1;
  return <section className="analytics-panel analytics-review" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Persona Review Pipeline</h2></div>
      {ready && <span className="analytics-badge">{plural(total, "persona")}</span>}</div>
    {ready && total > 0
      ? <>
        <ol className="analytics-stages" aria-label="Review stages">{STAGES.map((stage, index) => <li key={stage.key}>
          <div className="analytics-stage">
            <span>{stage.label}</span>
            <strong>{ready[stage.key]}</strong>
            <div className="analytics-bar" aria-hidden="true"><span style={{ width: share(ready[stage.key], most) }}/></div>
          </div>
          {index < STAGES.length - 1 && <span className="analytics-stage-arrow" aria-hidden="true">→</span>}
        </li>)}</ol>
        <dl className="analytics-review-meta">
          <div><dt>Rejected</dt><dd>{ready.rejected}</dd></div>
          <div><dt>Average Review Time</dt><dd>{ready.avg_review_hours !== null && ready.reviews_measured > 0
            ? `${formatHours(ready.avg_review_hours)} (${plural(ready.reviews_measured, "review")})`
            : "No reviews decided in this period."}</dd></div>
        </dl>
        <p className="analytics-panel-note">Each persona is counted once, by its latest version.</p>
      </>
      : <Empty icon="review" text={stateText({ isLoading, error }, "the review pipeline", "No personas in review yet.")}/>}
  </section>;
}
