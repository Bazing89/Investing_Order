import { useId } from "react";
import type { AnswerOutcomes } from "../../api/analytics";
import { count, Empty, HatchPattern, percentOf, plural, stateText, svgId, type PanelStatus } from "./panelShared";

const SEGMENTS = [
  { key: "answered", label: "Answered", className: "analytics-segment-answered" },
  { key: "no_answer", label: "No Answer", className: "analytics-segment-no-answer" },
  { key: "error", label: "Error", className: "analytics-segment-error" },
] as const;

/** How finished replies ended. Stopped replies are not requests, so they sit outside the donut. */
export function OutcomesPanel({ outcomes, isLoading, error }: PanelStatus & { outcomes?: AnswerOutcomes }) {
  const headingId = useId();
  const ready = !isLoading && !error ? outcomes : undefined;
  const requests = ready ? ready.answered + ready.no_answer + ready.error : 0;
  return <section className="analytics-panel" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Answer Outcomes</h2></div>
      {ready && <span className="analytics-badge">{plural(requests, "reply", "replies")}</span>}</div>
    {ready && requests > 0
      ? <Donut outcomes={ready} requests={requests}/>
      : <Empty icon="outcomes" text={stateText({ isLoading, error }, "answer outcomes", "No finished replies in this period yet.")}/>}
    {ready && ready.cancelled > 0 && <p className="analytics-panel-note">{count(ready.cancelled)} stopped by the asker, not counted</p>}
  </section>;
}

// A small gap between segments so neighbouring colours never touch.
const GAP = 0.8;

function Donut({ outcomes, requests }: { outcomes: AnswerOutcomes; requests: number }) {
  const hatchId = svgId(useId());
  const rate = percentOf(outcomes.answered / requests);
  let start = 0;
  const arcs = SEGMENTS.map(segment => {
    const length = outcomes[segment.key] / requests * 100;
    const arc = { ...segment, length, start };
    start += length;
    return arc;
  });
  const summary = `${rate} answered of ${plural(requests, "reply", "replies")}: `
    + `${count(outcomes.answered)} answered, ${count(outcomes.no_answer)} no answer, ${plural(outcomes.error, "error")}`;
  const gap = arcs.filter(arc => arc.length > 0).length > 1 ? GAP : 0;
  return <div className="analytics-outcomes">
    <div className="analytics-donut">
      <svg viewBox="0 0 160 160" role="img" aria-label={summary}>
        <defs><HatchPattern id={hatchId}/>
          {/* a ring that sweeps round from 12 o'clock when the page opens, uncovering the segments in order. its
              look is set right here (white shows through a mask) so the donut never vanishes without the css */}
          <mask id={`${hatchId}-reveal`}><circle className="analytics-donut-reveal" cx="80" cy="80" r="66" pathLength="100" transform="rotate(-90 80 80)"
            fill="none" stroke="#fff" strokeWidth="32" strokeDasharray="100 100"/></mask></defs>
        <circle className="analytics-donut-track" cx="80" cy="80" r="66"/>
        <g mask={`url(#${hatchId}-reveal)`}>
          {arcs.filter(arc => arc.length > 0).map(arc => <circle key={arc.key} className={arc.className} cx="80" cy="80" r="66" pathLength="100"
            style={arc.key === "no_answer" ? { stroke: `url(#${hatchId})` } : undefined}
            strokeDasharray={`${Math.max(0, arc.length - gap)} ${100 - Math.max(0, arc.length - gap)}`} strokeDashoffset={-arc.start} transform="rotate(-90 80 80)"/>)}
        </g>
      </svg>
      <div aria-hidden="true"><strong>{rate}</strong><span>Answered</span></div>
    </div>
    <dl className="analytics-legend" aria-label="Answer outcome counts">{SEGMENTS.map(segment => <div key={segment.key}>
      <dt><i className={segment.className}/>{segment.label}</dt><dd>{count(outcomes[segment.key])}</dd>
    </div>)}</dl>
  </div>;
}
