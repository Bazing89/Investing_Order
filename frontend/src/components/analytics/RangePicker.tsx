import { useId, useState } from "react";
import type { AnalyticsRange } from "../../api/analytics";

// the backend refuses longer ranges and anything before 2000 (routes/analytics.py)
export const MAX_DAYS = 365;
export const EARLIEST = "2000-01-01";
const DAY_MS = 86_400_000;

export type Preset = "1" | "7" | "30" | "90" | "month" | "last-month" | "365" | "custom";
const PRESETS: { value: Preset; label: string }[] = [
  { value: "1", label: "Today" },
  { value: "7", label: "Last 7 Days" },
  { value: "30", label: "Last 30 Days" },
  { value: "90", label: "Last 90 Days" },
  { value: "month", label: "This Month" },
  { value: "last-month", label: "Last Month" },
  // 365 days, not "12 months": across a 29 February a year back is 366 days, more than the backend takes
  { value: "365", label: "Last 365 Days" },
  { value: "custom", label: "Custom Range" },
];

/** A UTC day as YYYY-MM-DD. Analytics counts in UTC days, so the pickers do too. */
const isoDay = (time: number) => new Date(time).toISOString().slice(0, 10);
export const todayUtc = (now = new Date()) => isoDay(now.getTime());

/** Days from start to end, both included. */
export const spanDays = (start: string, end: string) => Math.round((Date.parse(end) - Date.parse(start)) / DAY_MS) + 1;

/** What a preset asks the backend for: calendar months as dates, the rest as a number of days. */
export function presetRange(preset: Exclude<Preset, "custom">, now = new Date()): AnalyticsRange {
  if (preset !== "month" && preset !== "last-month") return { days: Number(preset) };
  const year = now.getUTCFullYear(), month = now.getUTCMonth();
  return preset === "month"
    ? { start: isoDay(Date.UTC(year, month, 1)), end: todayUtc(now) }
    // day 0 of this month is the last day of the one before
    : { start: isoDay(Date.UTC(year, month - 1, 1)), end: isoDay(Date.UTC(year, month, 0)) };
}

/** The first and last day a range covers, for pre-filling the custom dates. */
export function rangeDates(range: AnalyticsRange, now = new Date()) {
  if (!("days" in range)) return { from: range.start, to: range.end };
  const today = todayUtc(now);
  return { from: isoDay(Date.parse(today) - (range.days - 1) * DAY_MS), to: today };
}

/** Why two picked dates can't be used, or null when they can. */
export function rangeProblem(start: string, end: string, today: string) {
  if (!start || !end) return "Pick both dates.";
  if (start < EARLIEST) return "Pick a start date from 2000 on.";
  if (end > today) return "Dates can't be in the future.";
  if (start > end) return "The start date has to be on or before the end date.";
  if (spanDays(start, end) > MAX_DAYS) return `Pick at most ${MAX_DAYS} days.`;
  return null;
}

// line icons drawn to match components/ui/Icon (24 grid, round caps, currentColor)
function CalendarIcon() {
  return <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M6 5h12a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM4 10h16M8 3v4m8-4v4"/>
    <path d="M8 14h.01M12 14h.01M16 14h.01M8 17h.01M12 17h.01" strokeWidth="2.2"/>
  </svg>;
}
function AlertIcon() {
  return <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 8v4.5m0 3.5h.01"/>
  </svg>;
}

/** The date range select, plus two date pickers for a custom range. Only a usable range reaches onChange. */
export function RangePicker({ shown, onChange }: { shown?: { from: string; to: string }; onChange: (range: AnalyticsRange) => void }) {
  const id = useId();
  const [preset, setPreset] = useState<Preset>("30");
  const [dates, setDates] = useState({ start: "", end: "" });
  const today = todayUtc();
  const problem = preset === "custom" ? rangeProblem(dates.start, dates.end, today) : null;
  // flag only the empty date when one is missing, otherwise the pair is the problem
  const invalid = (value: string) => problem && (!value || (dates.start && dates.end)) ? true : undefined;
  const describedBy = problem ? `${id}-problem` : undefined;

  function pickPreset(value: Preset) {
    setPreset(value);
    if (value !== "custom") return onChange(presetRange(value));
    // start from the range picked last, so switching to custom changes nothing until a date does
    setDates({ start: shown?.from ?? isoDay(Date.parse(today) - 29 * DAY_MS), end: shown?.to ?? today });
  }
  function pickDate(field: "start" | "end", value: string) {
    const next = { ...dates, [field]: value };
    setDates(next);
    if (!rangeProblem(next.start, next.end, today)) onChange(next);
  }

  return <div className="analytics-range">
    <div className="analytics-range-select">
      <label className="analytics-range-label" htmlFor={`${id}-preset`}>Date Range</label>
      <CalendarIcon/>
      <select id={`${id}-preset`} value={preset} onChange={e => pickPreset(e.target.value as Preset)}>
        {PRESETS.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
      </select>
    </div>
    {preset === "custom" && <div className="analytics-range-dates" role="group" aria-label="Custom Dates">
      <label><span>From</span><input type="date" value={dates.start} min={EARLIEST} max={dates.end || today} aria-invalid={invalid(dates.start)} aria-describedby={describedBy} onChange={e => pickDate("start", e.target.value)}/></label>
      <label><span>To</span><input type="date" value={dates.end} min={dates.start || EARLIEST} max={today} aria-invalid={invalid(dates.end)} aria-describedby={describedBy} onChange={e => pickDate("end", e.target.value)}/></label>
      {problem && <p className="analytics-range-problem" id={`${id}-problem`} role="alert"><AlertIcon/>{problem}</p>}
    </div>}
  </div>;
}
