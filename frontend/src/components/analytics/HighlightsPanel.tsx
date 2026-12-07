import { useId, useState, type CSSProperties } from "react";
import type { ChatAnalytics } from "../../api/analytics";
import { Icon } from "../ui/Icon";
import { Sparkle } from "../ui/Sparkle";
import { listNames, MAX_PEOPLE } from "./RetainedKnowledgeCallout";
import { count, during, Empty, percentOf, plural, rangeLabel, stateText, type PanelStatus } from "./panelShared";

const MAX_HIGHLIGHTS = 5;
// A smaller change in questions isn't worth a sentence.
const NOTABLE_CHANGE = 10;
const MAX_QUOTE = 80;

/** A question or title in curly quotes (the same ones the question lists get from <q>), cut at a word near MAX_QUOTE, with a period unless it already ends a sentence. */
function quoted(text: string) {
  const clean = text.trim().replace(/\s+/g, " ");
  const cut = clean.lastIndexOf(" ", MAX_QUOTE);
  const short = clean.length > MAX_QUOTE ? clean.slice(0, cut > 0 ? cut : MAX_QUOTE) + "…" : clean;
  return `“${short}”${/[.?!…]$/.test(short) ? "" : "."}`;
}

// the periods are named by their dates ("from 1 Nov to 30 Nov 2026"), so nobody has to work out
// what "the previous 30 days" means
function questionTrend(data: ChatAnalytics) {
  const { requests: current, previous: { requests: previous } } = data;
  const now = during(data.from, data.to), before = during(data.previous.from, data.previous.to);
  if (previous === 0) return current > 0 ? `${plural(current, "question")} ${current === 1 ? "was" : "were"} asked ${now}.` : null;
  if (current === 0) return `No questions were asked ${now} (${count(previous)} ${before}).`;
  const change = (current - previous) / previous;
  if (Math.round(Math.abs(change) * 100) < NOTABLE_CHANGE) return null;
  return `Questions ${change > 0 ? "rose" : "fell"} ${percentOf(Math.abs(change))} compared with ${rangeLabel(data.previous.from, data.previous.to)}.`;
}

/** Up to five plain sentences about the period, most important first. Each one appears only when its data has something to say. */
export function highlights(data: ChatAnalytics): string[] {
  const lines: (string | null)[] = [];
  lines.push(questionTrend(data));

  const { unanswered_total: missed, unanswered } = data.gaps;
  if (missed > 0) {
    const top = unanswered[0]?.question;
    lines.push(!top ? `${plural(missed, "question")} found no answer.`
      : missed === 1 ? `1 question found no answer: ${quoted(top)}`
      : `${count(missed)} questions found no answer; the most asked was ${quoted(top)}`);
  }

  const { answers, people } = data.retained;
  if (answers > 0) {
    const asked = plural(answers, "question");
    lines.push(people.length === 1 ? `Knowledge from ${people[0]}, who has left, answered ${asked}.`
      : people.length >= MAX_PEOPLE ? `Knowledge from colleagues who have left, including ${listNames(people)}, answered ${asked}.`
      : people.length > 1 ? `Knowledge from ${listNames(people)}, who have left, answered ${asked}.`
      : `Knowledge from colleagues who have left answered ${asked}.`);
  }

  const cited = data.citations.cited[0];
  if (cited && cited.answers > 0) lines.push(`The most cited document was “${cited.title}”, in ${plural(cited.answers, "answer")}.`);

  const { median_ms, replies_measured } = data.response_times;
  if (median_ms !== null && replies_measured > 0) lines.push(`Half of answers arrived in under ${(median_ms / 1000).toFixed(1)} seconds.`);

  const adoption = data.adoption;
  if (adoption && adoption.returning_users > 0 && adoption.active_users > 0) {
    lines.push(`${count(adoption.returning_users)} of ${plural(adoption.active_users, "active user")} also chatted ${during(data.previous.from, data.previous.to)}.`);
  }

  return lines.filter((line): line is string => !!line).slice(0, MAX_HIGHLIGHTS);
}

// every letter is its own span so a small wave can roll through the word when the page opens
// (styles in analytics-panels.css). the heading is named by its aria-label, so screen readers
// hear the word once instead of letter by letter, and copying it gives the word once too
const TITLE = "Highlights";
function WaveTitle({ id }: { id: string }) {
  return <h2 id={id} aria-label={TITLE}>
    <span aria-hidden="true">{[...TITLE].map((letter, i) => <span key={i} className="analytics-wave-letter" style={{ "--i": i } as CSSProperties}>{letter}</span>)}</span>
  </h2>;
}

/** A short list of what stood out this period, written from the numbers below it (no AI). */
export function HighlightsPanel({ data, isLoading, error, onClose }: PanelStatus & { data?: ChatAnalytics; onClose?: () => void }) {
  const headingId = useId();
  // closing only lasts while you're on the page: leaving analytics unmounts it, so it's back next time
  const [closed, setClosed] = useState(false);
  if (closed) return null;
  const ready = !isLoading && !error ? data : undefined;
  const lines = ready ? highlights(ready) : [];
  // the page moves focus somewhere sensible first, since this button is about to disappear
  function close() {
    onClose?.();
    setClosed(true);
  }
  return <section className="analytics-panel analytics-highlights" aria-labelledby={headingId}>
    <div className="analytics-panel-heading"><div className="analytics-highlights-title"><Sparkle/><WaveTitle id={headingId}/></div>
      <button type="button" className="analytics-close-button" aria-label="Close Highlights" onClick={close}><Icon name="close"/></button></div>
    {lines.length
      ? <ul className="analytics-highlight-list">{lines.map(line => <li key={line}>{line}</li>)}</ul>
      : <Empty icon="highlights" text={stateText({ isLoading, error }, "highlights", "Not enough activity this period for highlights.")}/>}
  </section>;
}
