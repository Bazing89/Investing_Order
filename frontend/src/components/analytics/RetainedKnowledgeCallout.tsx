import type { RetainedKnowledge } from "../../api/analytics";
import { AnalyticsIcon } from "./AnalyticsIcons";
import { plural } from "./panelShared";

/** "A", "A and B", "A, B and C". */
export const listNames = (names: string[]) => names.length <= 1
  ? names.join("")
  : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;

/** The most names the API sends; when it sends this many there may be more people. */
export const MAX_PEOPLE = 3;

/** ": A and B." for a full list, ", including A, B and C." when the list may be cut short. */
export const namedPeople = (people: string[]) => !people.length ? "."
  : people.length >= MAX_PEOPLE ? `, including ${listNames(people)}.` : `: ${listNames(people)}.`;

/** A banner for answers that came from colleagues who have left. Renders nothing until there is at least one. */
export function RetainedKnowledgeCallout({ retained }: { retained?: RetainedKnowledge }) {
  if (!retained || retained.answers <= 0) return null;
  const answers = plural(retained.answers, "answer");
  return <aside className="analytics-retained" aria-label="Retained knowledge">
    <AnalyticsIcon name="retained"/>
    <p><strong>{answers}</strong> came from the knowledge of colleagues who have left{namedPeople(retained.people)}</p>
  </aside>;
}
