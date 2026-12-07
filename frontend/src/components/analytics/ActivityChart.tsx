import { useId, type CSSProperties } from "react";
import type { DailyActivity } from "../../api/analytics";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { count, dayLabel, Empty, HatchPattern, plural, stateText, svgId, type PanelStatus } from "./panelShared";

const WIDTH = 640;
const HEIGHT = 200;
const PLOT = { left: 34, right: 8, top: 10, bottom: 26 };
// Roughly how wide one 10px tabular digit or comma is in viewBox units, to fit the y axis label.
const LABEL_CHAR = 6.2;
const LABELS = 6;

/** Indexes of the day labels to show: about six, evenly spaced, always the first day. */
export function labelIndexes(count: number, wanted = LABELS) {
  const step = Math.max(1, Math.ceil(count / wanted));
  return Array.from({ length: count }, (_, i) => i).filter(i => i % step === 0);
}

/** Questions per day, split into answered and not answered (no answer or an error). */
export function ActivityChart({ daily, isLoading, error }: PanelStatus & { daily?: DailyActivity[] }) {
  const headingId = useId();
  const days = daily ?? [];
  const totals = days.reduce((sum, d) => ({ questions: sum.questions + d.questions, answered: sum.answered + d.answered, unanswered: sum.unanswered + d.unanswered }),
    { questions: 0, answered: 0, unanswered: 0 });
  const hasData = !isLoading && !error && totals.questions > 0;
  return <section className="analytics-panel analytics-activity" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div><h2 id={headingId}>Daily Activity</h2></div><AnalyticsIcon name="activity"/></div>
    {hasData
      ? <Chart days={days} {...totals}/>
      : <Empty icon="activity" text={stateText({ isLoading, error }, "daily activity", "No questions in this period yet.")}/>}
  </section>;
}

function Chart({ days, questions, answered, unanswered }: { days: DailyActivity[]; questions: number; answered: number; unanswered: number }) {
  const hatchId = svgId(useId());
  const most = Math.max(1, ...days.map(d => Math.max(d.questions, d.answered + d.unanswered)));
  const mostLabel = count(most);
  // A wider gutter for long labels so "1,234,567" stays inside the SVG.
  const left = Math.max(PLOT.left, Math.ceil(mostLabel.length * LABEL_CHAR) + 10);
  const plotWidth = WIDTH - left - PLOT.right;
  const plotHeight = HEIGHT - PLOT.top - PLOT.bottom;
  const slot = plotWidth / days.length;
  const bar = Math.max(1, slot * 0.68);
  const y = (value: number) => PLOT.top + plotHeight - value / most * plotHeight;
  const shown = new Set(labelIndexes(days.length));
  const busiest = days.reduce((top, d) => d.questions > top.questions ? d : top, days[0]);
  const summary = `Questions per day from ${dayLabel(days[0].day)} to ${dayLabel(days[days.length - 1].day)}: `
    + `${plural(questions, "question")}, ${count(answered)} answered, ${count(unanswered)} not answered. Busiest day ${dayLabel(busiest.day)} with ${plural(busiest.questions, "question")}.`;
  const active = days.filter(d => d.questions > 0);
  return <>
    <div className="analytics-chart-legend" aria-hidden="true">
      <span><i className="analytics-swatch-answered"/>Answered</span>
      <span><i className="analytics-swatch-unanswered"/>Not Answered</span>
    </div>
    <div className="analytics-activity-chart">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={summary}>
        <defs><HatchPattern id={hatchId}/></defs>
        <line className="analytics-chart-grid" x1={left} x2={WIDTH - PLOT.right} y1={y(most)} y2={y(most)}/>
        <line className="analytics-chart-grid" x1={left} x2={WIDTH - PLOT.right} y1={y(most / 2)} y2={y(most / 2)}/>
        <line className="analytics-chart-axis" x1={left} x2={WIDTH - PLOT.right} y1={y(0)} y2={y(0)}/>
        <text className="analytics-chart-label" x={left - 6} y={y(most) + 4} textAnchor="end">{mostLabel}</text>
        <text className="analytics-chart-label" x={left - 6} y={y(0) + 4} textAnchor="end">0</text>
        {days.map((d, i) => {
          const x = left + i * slot + (slot - bar) / 2;
          // the end labels hug the plot edges, so the bigger phone font can't run into the 0 or off the side
          const anchor = i === 0 ? "start" : i === days.length - 1 ? "end" : "middle";
          const labelX = anchor === "start" ? left : anchor === "end" ? WIDTH - PLOT.right : left + i * slot + slot / 2;
          return <g key={d.day} data-day={d.day}>
            <title>{`${dayLabel(d.day)}: ${plural(d.questions, "question")}, ${count(d.answered)} answered, ${count(d.unanswered)} not answered`}</title>
            {/* A full height target so short bars still show their tooltip. */}
            <rect className="analytics-bar-target" x={left + i * slot} y={PLOT.top} width={slot} height={plotHeight}/>
            {/* the day's stack grows up from the baseline when the page opens, left to right. --d is how far
                along the chart the day is, so the sweep takes the same time for 7 days or 365 */}
            <g className="analytics-bar-stack" style={{ "--d": (i / days.length).toFixed(3) } as CSSProperties}>
              {d.answered > 0 && <rect className="analytics-bar-answered" x={x} y={y(d.answered)} width={bar} height={y(0) - y(d.answered)}/>}
              {d.unanswered > 0 && <rect className="analytics-bar-unanswered" style={{ fill: `url(#${hatchId})` }} x={x} y={y(d.answered + d.unanswered)} width={bar} height={y(d.answered) - y(d.answered + d.unanswered)}/>}
            </g>
            {shown.has(i) && <text className="analytics-chart-label" x={labelX} y={HEIGHT - 8} textAnchor={anchor}>{dayLabel(d.day)}</text>}
          </g>;
        })}
      </svg>
    </div>
    <p className="analytics-panel-note">Not Answered counts replies with no answer and replies that failed with an error.</p>
    <table className="analytics-sr-only">
      <caption>Days with Questions</caption>
      <thead><tr><th scope="col">Day</th><th scope="col">Questions</th><th scope="col">Answered</th><th scope="col">Not Answered</th></tr></thead>
      <tbody>{active.map(d => <tr key={d.day}><th scope="row">{dayLabel(d.day)}</th><td>{count(d.questions)}</td><td>{count(d.answered)}</td><td>{count(d.unanswered)}</td></tr>)}</tbody>
    </table>
  </>;
}
