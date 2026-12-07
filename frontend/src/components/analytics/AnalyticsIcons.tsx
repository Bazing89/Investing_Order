import type { ReactNode } from "react";
import "../../styles/analytics-icons.css";

export type AnalyticsIconName =
  | "questions" | "answerRate" | "personas" | "time" | "activity" | "outcomes" | "responseTime" | "gaps" | "citations"
  | "topics" | "depth" | "interview" | "pilot" | "adoption" | "review" | "highlights" | "retained";

// soft tinted fill for one part of an icon. the css swaps currentColor for the accent
const tint = { className: "analytics-icon-accent", fill: "currentColor", fillOpacity: 0.18 } as const;
// a lighter stroke for the "not yet" part of a shape
const faint = { className: "analytics-icon-faint", strokeOpacity: 0.35 } as const;

// all drawn on a 24x24 grid, stroke only, kept inside about 2.5 to 21.5
const shapes: Record<AnalyticsIconName, ReactNode> = {
  // speech bubble with a question mark
  questions: <>
    <path d="M7 4.5h10a3.5 3.5 0 0 1 3.5 3.5v5a3.5 3.5 0 0 1-3.5 3.5h-5.5L7 20v-3.5a3.5 3.5 0 0 1-3.5-3.5V8A3.5 3.5 0 0 1 7 4.5Z"/>
    <path d="M10 8.75a2 2 0 1 1 2.75 1.85c-.5.2-.75.6-.75 1.15v.25M12 14.25h.01"/>
  </>,
  // progress ring most of the way round, with a check
  answerRate: <>
    <path {...faint} d="M3.5 12A8.5 8.5 0 0 1 12 3.5"/>
    <path d="M12 3.5a8.5 8.5 0 1 1-8.5 8.5"/>
    <path d="m8.5 12.25 2.5 2.5 4.75-5"/>
  </>,
  // a person with a small speech bubble: someone you can talk to
  personas: <>
    <path d="M9 11.25a3.25 3.25 0 1 0 0-6.5 3.25 3.25 0 0 0 0 6.5ZM3 20a6 6 0 0 1 12 0"/>
    <path {...tint} d="M16 3.5h3.5A1.5 1.5 0 0 1 21 5v2.5A1.5 1.5 0 0 1 19.5 9H18l-2 1.75V9a1.5 1.5 0 0 1-1.5-1.5V5A1.5 1.5 0 0 1 16 3.5Z"/>
  </>,
  // clock with the first quarter shaded as time spent
  time: <>
    <path {...tint} stroke="none" d="M12 12V3.5A8.5 8.5 0 0 1 20.5 12Z"/>
    <path d="M12 20.5a8.5 8.5 0 1 0 0-17 8.5 8.5 0 0 0 0 17Z"/>
    <path d="M12 7v5h3.5"/>
  </>,
  // daily bars on a baseline, busiest day tinted
  activity: <>
    <rect x="5.5" y="13" width="3" height="7.5" rx="1"/>
    <rect {...tint} x="10.5" y="5" width="3" height="15.5" rx="1"/>
    <rect x="15.5" y="9.5" width="3" height="11" rx="1"/>
    <path d="M3.5 20.5h17"/>
  </>,
  // donut split into answered, no answer and error
  outcomes: <>
    <path {...tint} stroke="none" d="M12 3.5A8.5 8.5 0 1 1 6.54 18.51L9.75 14.68A3.5 3.5 0 1 0 12 8.5Z"/>
    <path d="M12 20.5a8.5 8.5 0 1 0 0-17 8.5 8.5 0 0 0 0 17ZM12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z"/>
    <path d="M12 8.5v-5M9.75 14.68l-3.21 3.83M8.97 10.25 4.64 7.75"/>
  </>,
  // stopwatch, elapsed part shaded up to the hand
  responseTime: <>
    <path {...tint} stroke="none" d="M12 13.5v-7a7 7 0 0 1 4.95 2.05Z"/>
    <path d="M12 20.5a7 7 0 1 0 0-14 7 7 0 0 0 0 14Z"/>
    <path d="M10 2.75h4M12 2.75V6.5M17.4 8.1l1.35-1.35M12 13.5l2.75-2.75"/>
  </>,
  // magnifier looking for a question mark
  gaps: <>
    <path d="M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13ZM15.25 15.25l5.25 5.25"/>
    <path d="M8.9 9a1.6 1.6 0 1 1 2.2 1.48c-.4.17-.6.5-.6.92v.1M10.5 13.6h.01"/>
  </>,
  // page with a folded corner and a quote on it
  citations: <>
    <path d="M6 3.5h8l4.5 4.5v11a1.5 1.5 0 0 1-1.5 1.5H6a1.5 1.5 0 0 1-1.5-1.5V5A1.5 1.5 0 0 1 6 3.5Z"/>
    <path d="M14 3.5V7a1 1 0 0 0 1 1h3.5M8 8h3.5"/>
    <path {...tint} d="M8 11.5h2.5V14c0 1.1-.6 1.9-1.75 2.25M8 11.5V14h2.5M12.5 11.5H15V14c0 1.1-.6 1.9-1.75 2.25M12.5 11.5V14H15"/>
  </>,
  // label tag
  topics: <>
    <path d="M3.5 12.1V5A1.5 1.5 0 0 1 5 3.5h7.1a1.5 1.5 0 0 1 1.06.44l7.4 7.4a1.5 1.5 0 0 1 0 2.12l-7.1 7.1a1.5 1.5 0 0 1-2.12 0l-7.4-7.4A1.5 1.5 0 0 1 3.5 12.1Z"/>
    <circle {...tint} cx="8" cy="8" r="1.5"/>
  </>,
  // two bubbles going back and forth
  depth: <>
    <path d="M4.5 4h8A1.5 1.5 0 0 1 14 5.5v5a1.5 1.5 0 0 1-1.5 1.5H8l-3 2.5V12h-.5A1.5 1.5 0 0 1 3 10.5v-5A1.5 1.5 0 0 1 4.5 4Z"/>
    <path d="M14 9.5h5.5A1.5 1.5 0 0 1 21 11v5a1.5 1.5 0 0 1-1.5 1.5H19V20l-3-2.5h-4.5A1.5 1.5 0 0 1 10 16v-4"/>
  </>,
  // microphone on a stand
  interview: <>
    <path {...tint} d="M9 6a3 3 0 0 1 6 0v5a3 3 0 0 1-6 0V6Z"/>
    <path d="M5.5 10.5v.5a6.5 6.5 0 0 0 13 0v-.5M12 17.5v3M9 20.5h6"/>
  </>,
  // target with an arrow in the middle
  pilot: <>
    <path d="M11 20.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15Z"/>
    <path {...tint} d="M11 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z"/>
    <path d="M11 13h.01M11 13l7-7M18 6V3M18 6h3"/>
  </>,
  // two people
  adoption: <>
    <path d="M9 11.25a3.25 3.25 0 1 0 0-6.5 3.25 3.25 0 0 0 0 6.5ZM3 20a6 6 0 0 1 12 0"/>
    <path d="M16 10.25a2.75 2.75 0 1 0 0-5.5M16.5 13.25a4.75 4.75 0 0 1 4.5 4.75V20"/>
  </>,
  // clipboard with a check
  review: <>
    <path d="M8 4.5H6.5A1.5 1.5 0 0 0 5 6v13.5A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5V6a1.5 1.5 0 0 0-1.5-1.5H16"/>
    <path {...tint} d="M9 3h6a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z"/>
    <path d="m9 13.25 2 2 4-4"/>
  </>,
  // a big spark, a small one and a dot
  highlights: <>
    <path {...tint} d="M10 6.5c.6 4.2 2.8 6.4 7 7-4.2.6-6.4 2.8-7 7-.6-4.2-2.8-6.4-7-7 4.2-.6 6.4-2.8 7-7Z"/>
    <path d="M18 3c.2 1.4.8 2.1 2.5 2.5-1.7.4-2.3 1.1-2.5 2.5-.2-1.4-.8-2.1-2.5-2.5 1.7-.4 2.3-1.1 2.5-2.5ZM19.5 18.5h.01"/>
  </>,
  // open book with a bookmark: knowledge that was kept
  retained: <>
    <path d="M12 7c-1.6-1.3-3.7-2-6-2-.9 0-1.8.1-2.5.3v13.5c.7-.2 1.6-.3 2.5-.3 2.3 0 4.4.7 6 2"/>
    <path d="M12 7c1.6-1.3 3.7-2 6-2 .9 0 1.8.1 2.5.3v13.5c-.7-.2-1.6-.3-2.5-.3-2.3 0-4.4.7-6 2V7Z"/>
    <path {...tint} d="M15.5 5.75V11l1.25-1L18 11V5"/>
  </>,
};

export const ANALYTICS_ICON_NAMES = Object.keys(shapes) as AnalyticsIconName[];

// decorative only, so screen readers skip it and the heading or label next to it does the talking
export function AnalyticsIcon({ name, size = 20 }: { name: AnalyticsIconName; size?: number }) {
  return <svg className="analytics-icon" data-icon={name} viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor"
    strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {shapes[name]}
  </svg>;
}
