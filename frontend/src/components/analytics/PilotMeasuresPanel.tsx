import { useId } from "react";
import type { PilotMeasures } from "../../api/analytics";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { Empty, formatHours, percentOf, plural, stateText, type PanelStatus } from "./panelShared";

type Status = "on-track" | "off-target" | "no-data";
type Measure = { title: string; value: string; status: Status; statusText: string; target: string; basis: string };

const NO_DATA = { status: "no-data", statusText: "Not Enough Data" } as const;
const ON_TRACK = { status: "on-track", statusText: "On Track" } as const;
const BELOW = { status: "off-target", statusText: "Below Target" } as const;
const ABOVE = { status: "off-target", statusText: "Above Target" } as const;

/** The four pilot targets, each judged from stored data. */
export function measures(p: PilotMeasures): Measure[] {
  // judged on the same rounded numbers the cards show, so "10 minutes" is never "Below Target"
  // and "24 hours" never "Above Target" (formatHours shows hours to one decimal)
  const minutes = p.interviews_measured > 0 && p.avg_interview_minutes !== null ? Math.round(p.avg_interview_minutes) : null;
  const hours = p.drafts_measured > 0 && p.median_hours_to_draft !== null ? p.median_hours_to_draft : null;
  const shownHours = hours === null ? null : Math.round(hours * 10) / 10;
  const captured = p.topics_summarized > 0 ? p.topics_fully_captured / p.topics_summarized : null;
  return [
    { title: "Average Interview Duration", value: minutes === null ? "Not measured" : minutes < 1 ? "Under a minute" : plural(minutes, "minute"),
      ...(minutes === null ? NO_DATA : minutes < 10 ? BELOW : minutes > 20 ? ABOVE : ON_TRACK),
      target: "Target: 10 to 20 minutes", basis: `From ${plural(p.interviews_measured, "interview")}` },
    { title: "Time to Draft Persona", value: hours === null ? "Not measured" : formatHours(hours),
      ...(shownHours === null ? NO_DATA : shownHours <= 24 ? ON_TRACK : ABOVE),
      target: "Target: 24 hours or less (median)", basis: `From ${plural(p.drafts_measured, "draft")}` },
    { title: "Topics Fully Captured", value: captured === null ? "Not measured" : `${p.topics_fully_captured} of ${p.topics_summarized} (${percentOf(captured)})`,
      // A majority means more than half.
      ...(captured === null ? NO_DATA : captured > 0.5 ? ON_TRACK : BELOW),
      target: "Target: a majority of topics", basis: `From ${plural(p.topics_summarized, "summarized topic")}` },
    { title: "Working Personas", value: p.published_personas > 0 ? `${p.working_personas} of ${p.published_personas}` : "Not measured",
      ...(p.published_personas === 0 ? NO_DATA : p.working_personas >= 2 ? ON_TRACK : BELOW),
      target: "Target: 2 to 3 personas answering questions", basis: `Of ${plural(p.published_personas, "published persona")}` },
  ];
}

export function PilotMeasuresPanel({ pilot, isLoading, error }: PanelStatus & { pilot?: PilotMeasures }) {
  const headingId = useId();
  const ready = !isLoading && !error ? pilot : undefined;
  return <section className="analytics-panel analytics-pilot" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Pilot Success Measures</h2></div><AnalyticsIcon name="pilot"/></div>
    {ready
      ? <ul className="analytics-pilot-grid" aria-label="Pilot success measures">{measures(ready).map(m => <li key={m.title}>
          <div className="analytics-pilot-title"><h3>{m.title}</h3><span className={`analytics-pill analytics-pill-${m.status}`}>{m.statusText}</span></div>
          <strong className={m.status === "no-data" ? "analytics-pilot-value analytics-pilot-muted" : "analytics-pilot-value"}>{m.value}</strong>
          <p>{m.target}</p>
          <p className="analytics-rank-meta">{m.basis}</p>
        </li>)}</ul>
      : <Empty icon="pilot" text={stateText({ isLoading, error }, "pilot success measures", "No pilot data yet.")}/>}
  </section>;
}
