import type { PageChunk } from "./types";
export function retrievePages(
  question: string,
  pages: PageChunk[],
  limit = 6,
): PageChunk[] {
  const tokens = [
    ...new Set(question.toLowerCase().match(/[a-z0-9]{2,}/g) ?? []),
  ];
  const expanded = [...tokens];
  if (/gsp|glp|guideline|funding/i.test(question))
    expanded.push("guideline", "premium", "gsp", "glp");
  if (/fee|cost|drag|expense/i.test(question))
    expanded.push("expense", "coi", "mortality", "charge");
  if (/switch|nar|benefit/i.test(question))
    expanded.push("option", "benefit", "switch", "risk");
  const ranked = pages
    .filter((p) => p.text.trim())
    .map((p) => ({
      page: p,
      score: expanded.reduce(
        (s, t) => s + (p.text.toLowerCase().split(t).length - 1),
        0,
      ),
    }))
    .sort((a, b) => b.score - a.score || a.page.pageNumber - b.page.pageNumber);
  return ranked.slice(0, limit).map((r) => r.page);
}
export function citationsAreValid(answer: string, pages: PageChunk[]): boolean {
  const matches = [...answer.matchAll(/\[Page (\d+)\]/g)];
  return (
    matches.length > 0 &&
    answer.split(/\n\s*\n/).every((p) => !p.trim() || /\[Page \d+\]/.test(p)) &&
    matches.every((m) => pages.some((p) => p.pageNumber === Number(m[1])))
  );
}
