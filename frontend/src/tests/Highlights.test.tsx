import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ChatAnalytics } from "../api/analytics";
import { HighlightsPanel, highlights } from "../components/analytics/HighlightsPanel";
import { during, rangeLabel } from "../components/analytics/panelShared";

const idle = { isLoading: false, error: null };

const base: ChatAnalytics = {
  from: "2026-11-01", to: "2026-11-30", scope: "own", conversations: 0, requests: 0, answered: 0, answered_rate: null, usage_ms: 0, used_personas: 0,
  persona_users: [], personas: [], topics: [], questions: [],
  interviews: { interviews: 0, answers: 0, avg_answer_words: null, topics_covered: 0, topics_followed_up: 0, follow_up_rate: null, topics: [] },
  active_users: 0, outcomes: { answered: 0, no_answer: 0, error: 0, cancelled: 0 },
  previous: { from: "2026-10-02", to: "2026-10-31", conversations: 0, requests: 0, answered: 0, answered_rate: null, usage_ms: 0, used_personas: 0, active_users: 0 },
  daily: [], gaps: { unanswered_total: 0, unanswered: [], interview_gaps_total: 0, interview_gaps: [] },
  citations: { answers_with_citations: 0, cited: [], sources: 0, sources_cited: 0, never_cited: [] },
  pilot: { interviews_measured: 0, avg_interview_minutes: null, drafts_measured: 0, median_hours_to_draft: null, topics_summarized: 0, topics_fully_captured: 0, published_personas: 0, working_personas: 0 },
  adoption: null, review: { draft: 0, in_review: 0, approved: 0, rejected: 0, published: 0, avg_review_hours: null, reviews_measured: 0 },
  response_times: { replies_measured: 0, median_ms: null, p95_ms: null }, retained: { answers: 0, personas: 0, people: [] },
  depth: { conversations: 0, single_turn: 0, multi_turn: 0, avg_questions: null, short: 0, medium: 0, long: 0 },
};
const withRequests = (requests: number, previous: number): ChatAnalytics => ({ ...base, requests, previous: { ...base.previous, requests: previous } });
const unanswered = (question: string) => ({ question, asks: 2, persona_id: 1, persona: "Geo Guide", persona_kind: "team" as const, last_asked: "2026-11-20T10:00:00Z" });

const busy: ChatAnalytics = {
  ...withRequests(14, 10),
  gaps: { ...base.gaps, unanswered_total: 3, unanswered: [unanswered("Who approves pile changes?")] },
  retained: { answers: 4, personas: 1, people: ["John Smith"] },
  citations: { ...base.citations, cited: [{ document_id: 1, title: "Pile Design Guide", answers: 6, last_cited: "2026-11-20T10:00:00Z" }] },
  response_times: { replies_measured: 12, median_ms: 7800, p95_ms: 15000 },
  adoption: { active_users: 5, returning_users: 3, new_users: 2, weekly: [] },
};

describe("highlights", () => {
  it("writes every sentence, most important first, and stops at five", () => {
    expect(highlights(busy)).toEqual([
      "Questions rose 40% compared with 2 Oct to 31 Oct 2026.",
      "3 questions found no answer; the most asked was “Who approves pile changes?”",
      "Knowledge from John Smith, who has left, answered 4 questions.",
      "The most cited document was “Pile Design Guide”, in 6 answers.",
      "Half of answers arrived in under 7.8 seconds.",
    ]);
    // the sixth sentence (returning users) shows once a higher one drops out
    expect(highlights({ ...busy, response_times: base.response_times })).toContain("3 of 5 active users also chatted from 2 Oct to 31 Oct 2026.");
  });
  it("skips small changes and names the periods by their dates", () => {
    expect(highlights(withRequests(11, 10))).toEqual(["Questions rose 10% compared with 2 Oct to 31 Oct 2026."]);
    expect(highlights(withRequests(9, 10))).toEqual(["Questions fell 10% compared with 2 Oct to 31 Oct 2026."]);
    expect(highlights(withRequests(109, 100))).toEqual([]);
    expect(highlights(withRequests(12, 0))).toEqual(["12 questions were asked from 1 Nov to 30 Nov 2026."]);
    expect(highlights(withRequests(1, 0))).toEqual(["1 question was asked from 1 Nov to 30 Nov 2026."]);
    expect(highlights(withRequests(0, 5))).toEqual(["No questions were asked from 1 Nov to 30 Nov 2026 (5 from 2 Oct to 31 Oct 2026)."]);
  });
  it("uses singulars, several names, and no quote when there is no question", () => {
    const one = highlights({ ...base,
      gaps: { ...base.gaps, unanswered_total: 1, unanswered: [unanswered("how deep are the piles")] },
      retained: { answers: 1, personas: 2, people: ["Ann Lee", "John Smith"] },
      citations: { ...base.citations, cited: [{ document_id: 1, title: "Memo", answers: 1, last_cited: "2026-11-20T10:00:00Z" }] },
      adoption: { active_users: 1, returning_users: 1, new_users: 0, weekly: [] } });
    expect(one).toEqual([
      "1 question found no answer: “how deep are the piles”.",
      "Knowledge from Ann Lee and John Smith, who have left, answered 1 question.",
      "The most cited document was “Memo”, in 1 answer.",
      "1 of 1 active user also chatted from 2 Oct to 31 Oct 2026.",
    ]);
    expect(highlights({ ...base, gaps: { ...base.gaps, unanswered_total: 2 }, retained: { answers: 2, personas: 1, people: [] } }))
      .toEqual(["2 questions found no answer.", "Knowledge from colleagues who have left answered 2 questions."]);
  });
  it("says including for three names, since the API sends at most three, and groups big counts", () => {
    expect(highlights({ ...base, retained: { answers: 1200, personas: 4, people: ["A", "B", "C"] } }))
      .toEqual(["Knowledge from colleagues who have left, including A, B and C, answered 1,200 questions."]);
    expect(highlights({ ...base, gaps: { ...base.gaps, unanswered_total: 1500, unanswered: [unanswered("Who signs off?")] } }))
      .toEqual(["1,500 questions found no answer; the most asked was “Who signs off?”"]);
  });
  it("shortens a long question at a word", () => {
    const long = "Why did the team choose driven piles over drilled shafts for the riverside warehouse foundation in the end";
    const [line] = highlights({ ...base, gaps: { ...base.gaps, unanswered_total: 1, unanswered: [unanswered(long)] } });
    expect(line).toBe("1 question found no answer: “Why did the team choose driven piles over drilled shafts for the riverside…”");
  });
  it("returns nothing for an empty period and the panel says so", () => {
    expect(highlights(base)).toEqual([]);
    const { rerender } = render(<HighlightsPanel data={base} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Highlights" })).toBeInTheDocument();
    expect(screen.getByText("Not enough activity this period for highlights.")).toBeInTheDocument();
    rerender(<HighlightsPanel data={busy} {...idle}/>);
    expect(screen.getAllByRole("listitem")).toHaveLength(5);
    rerender(<HighlightsPanel data={busy} isLoading={false} error="500"/>);
    expect(screen.getByText("Highlights could not be loaded.")).toBeInTheDocument();
  });
});

describe("closing Highlights", () => {
  it("has the twinkling sparkle before the title, and the x closes it until you come back to the page", async () => {
    const { unmount } = render(<HighlightsPanel data={busy} {...idle}/>);
    const heading = screen.getByRole("heading", { name: "Highlights" });
    // the sparkle comes right before the title, like the suggested questions in chat
    expect(heading.previousElementSibling).toHaveClass("starter-sparkle");
    await userEvent.setup().click(screen.getByRole("button", { name: "Close Highlights" }));
    expect(screen.queryByRole("heading", { name: "Highlights" })).not.toBeInTheDocument();
    // leaving analytics unmounts the page, so coming back shows it again
    unmount();
    render(<HighlightsPanel data={busy} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Highlights" })).toBeInTheDocument();
  });
  it("lets the page move focus before the close button goes away", async () => {
    const onClose = vi.fn();
    render(<HighlightsPanel data={busy} {...idle} onClose={onClose}/>);
    await userEvent.setup().click(screen.getByRole("button", { name: "Close Highlights" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("Highlights title wave", () => {
  it("splits the word into letters for the wave but keeps one plain name for screen readers", () => {
    render(<HighlightsPanel data={busy} {...idle}/>);
    const heading = screen.getByRole("heading", { name: "Highlights" });
    const letters = heading.querySelectorAll(".analytics-wave-letter");
    expect([...letters].map(l => l.textContent).join("")).toBe("Highlights");
    expect(letters[0].parentElement).toHaveAttribute("aria-hidden", "true");
    // the name comes from the label, so copying the title gives the word once, not twice
    expect(heading.textContent).toBe("Highlights");
  });
});

describe("range wording", () => {
  it("names one day, a range and a range across new year", () => {
    expect(rangeLabel("2026-11-30", "2026-11-30")).toBe("30 Nov 2026");
    expect(rangeLabel("2026-11-01", "2026-11-30")).toBe("1 Nov to 30 Nov 2026");
    expect(rangeLabel("2025-12-28", "2026-01-03")).toBe("28 Dec 2025 to 3 Jan 2026");
    expect(during("2026-11-30", "2026-11-30")).toBe("on 30 Nov 2026");
    expect(during("2026-11-01", "2026-11-30")).toBe("from 1 Nov to 30 Nov 2026");
  });
  it("says on for a one day highlight", () => {
    const today = { ...withRequests(3, 0), from: "2026-11-30", to: "2026-11-30", previous: { ...base.previous, from: "2026-11-29", to: "2026-11-29" } };
    expect(highlights(today)[0]).toBe("3 questions were asked on 30 Nov 2026.");
  });
});
