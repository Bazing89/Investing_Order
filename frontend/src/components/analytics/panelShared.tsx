import type { ReactNode } from "react";
import { AnalyticsIcon, type AnalyticsIconName } from "./AnalyticsIcons";
import "../../styles/analytics-panels.css";

/** Loading and error state every panel receives from the page. */
export type PanelStatus = { isLoading: boolean; error: string | null };

// One locale for every date in these panels, matching the page header ("28 Nov").
const LOCALE = "en-GB";

/** A timestamp as "28 Nov" in the viewer's time zone. */
export const shortDate = (iso: string) => new Date(iso).toLocaleDateString(LOCALE, { month: "short", day: "numeric" });

/** A YYYY-MM-DD day as "28 Nov", read as UTC so it never shifts a day. */
export const dayLabel = (day: string) => new Date(day + "T00:00:00Z").toLocaleDateString(LOCALE, { month: "short", day: "numeric", timeZone: "UTC" });

/** "4 Oct to 2 Nov 2026", with both years when the range crosses one, or just "30 Nov 2026" for one day. */
export function rangeLabel(from: string, to: string) {
  const year = (day: string) => day.slice(0, 4);
  if (from === to) return `${dayLabel(to)} ${year(to)}`;
  return `${dayLabel(from)}${year(from) === year(to) ? "" : ` ${year(from)}`} to ${dayLabel(to)} ${year(to)}`;
}

/** The same range for the middle of a sentence: "from 1 Nov to 30 Nov 2026", or "on 30 Nov 2026" for one day. */
export const during = (from: string, to: string) => `${from === to ? "on" : "from"} ${rangeLabel(from, to)}`;

/** A count with thousands grouped: "1,234". */
export const count = (n: number) => n.toLocaleString("en-US");

export const plural = (n: number, word: string, many = word + "s") => `${count(n)} ${n === 1 ? word : many}`;

/** A 0 to 1 rate as a whole percent that only reaches 100 when the rate is exactly 1, so 199 of 200 is 99. */
export function wholePercent(rate: number) {
  const rounded = Math.round(rate * 100);
  return rounded >= 100 && rate < 1 ? 99 : rounded;
}

/**
 * A rate as "45%". Never "100%" unless it is exactly 1 and never "0%" unless it is exactly 0:
 * a small rate above zero reads "<1%". Rates above 1 (growth) are allowed.
 */
export function percentOf(rate: number) {
  if (!Number.isFinite(rate)) return "n/a";
  const whole = wholePercent(rate);
  return whole === 0 && rate > 0 ? "<1%" : `${count(whole)}%`;
}

/** Time in chat like the page: "0m", "<1m", "45m", "1h 5m". */
export function formatUsage(ms: number) {
  const minutes = Math.floor(ms / 60000);
  if (minutes < 1) return ms > 0 ? "<1m" : "0m";
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours}h ${minutes % 60}m` : `${minutes}m`;
}

/** Hours as "Under a minute", "45 minutes", "1 hour" or "6.5 hours". */
export function formatHours(hours: number) {
  if (hours * 60 < 1) return "Under a minute";
  const minutes = Math.round(hours * 60);
  // 59.6 minutes rounds to 60, which reads better as an hour.
  if (minutes < 60) return plural(minutes, "minute");
  const rounded = Math.round(hours * 10) / 10;
  return `${count(rounded)} ${rounded === 1 ? "hour" : "hours"}`;
}

/** The message for a panel with nothing to show: loading, failed, or honestly empty. */
export const stateText = ({ isLoading, error }: PanelStatus, what: string, empty: string) =>
  isLoading ? `Loading ${what}…` : error ? `${what[0].toUpperCase()}${what.slice(1)} could not be loaded.` : empty;

// the panel's icon in a soft badge above the message
export function Empty({ icon, text }: { icon: AnalyticsIconName; text: string }) {
  return <div className="analytics-empty">
    <span className="analytics-empty-badge" aria-hidden="true"><AnalyticsIcon name={icon} size={22}/></span>
    <p>{text}</p>
  </div>;
}

/** Text only screen readers announce. */
export function SrOnly({ children }: { children: ReactNode }) {
  return <span className="analytics-sr-only">{children}</span>;
}

/**
 * Diagonal stripes for "not answered" marks, so they differ from answered ones by pattern as well as colour.
 * `id` must be unique on the page; use svgId(useId()).
 */
export function HatchPattern({ id }: { id: string }) {
  return <pattern id={id} patternUnits="userSpaceOnUse" width="4" height="4" patternTransform="rotate(45)">
    <rect className="analytics-hatch-fill" width="4" height="4"/>
    <rect className="analytics-hatch-line" width="2" height="4"/>
  </pattern>;
}

/** A useId value made safe for an SVG url(#id) reference. */
export const svgId = (id: string) => "hatch-" + id.replace(/[^a-zA-Z0-9_-]/g, "");

/** Bar width as a percent of the largest value, never dividing by zero. */
export const share = (value: number, most: number) => `${Math.max(0, Math.min(100, value / Math.max(1, most) * 100))}%`;
