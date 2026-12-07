import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type {
  Adoption, AnswerOutcomes, DailyActivity, DocumentCitations, KnowledgeGaps, PeriodTotals, PilotMeasures,
  ResponseTimes, RetainedKnowledge, ReviewFunnel,
} from "../api/analytics";
import { ActivityChart, labelIndexes } from "../components/analytics/ActivityChart";
import { AdoptionPanel } from "../components/analytics/AdoptionPanel";
import { CitationsPanel } from "../components/analytics/CitationsPanel";
import { KnowledgeGapsPanel } from "../components/analytics/KnowledgeGapsPanel";
import { MetricTiles, relativeChange, type TileTotals } from "../components/analytics/MetricTiles";
import { OutcomesPanel } from "../components/analytics/OutcomesPanel";
import { PilotMeasuresPanel } from "../components/analytics/PilotMeasuresPanel";
import { ResponseTimesPanel } from "../components/analytics/ResponseTimesPanel";
import { RetainedKnowledgeCallout } from "../components/analytics/RetainedKnowledgeCallout";
import { ReviewPipelinePanel } from "../components/analytics/ReviewPipelinePanel";
import { formatHours, percentOf } from "../components/analytics/panelShared";
import { titleCase } from "../components/knowledge/CaptureReport";
import { downloadCsv, toCsv } from "../lib/csv";

const idle = { isLoading: false, error: null };
const loading = { isLoading: true, error: null };
const failed = { isLoading: false, error: "500" };

const current: TileTotals = { conversations: 25, requests: 40, answered: 34, answered_rate: 0.85, usage_ms: 65 * 60000, used_personas: 3 };
const previous: PeriodTotals = { from: "2026-10-02", to: "2026-10-31", conversations: 20, requests: 30, answered: 24, answered_rate: 0.8,
  usage_ms: 50 * 60000, used_personas: 4, active_users: 5 };

const tile = (label: string) => screen.getByText(label, { selector: "dt" }).parentElement as HTMLElement;

describe("MetricTiles", () => {
  it("shows the four totals with their changes", () => {
    render(<MetricTiles data={current} previous={previous} days={30} {...idle}/>);
    expect(within(tile("Conversations")).getByText("25")).toBeInTheDocument();
    expect(within(tile("Conversations")).getByText("+25% vs previous 30 days")).toHaveClass("analytics-change-up");
    expect(within(tile("Answer Rate")).getByText("85%")).toBeInTheDocument();
    expect(within(tile("Answer Rate")).getByText("34 of 40 questions answered")).toBeInTheDocument();
    // 85% against 80% is five points, not a 6% relative change
    expect(within(tile("Answer Rate")).getByText("+5 pts vs previous 30 days")).toBeInTheDocument();
    expect(within(tile("Personas in Use")).getByText("3")).toBeInTheDocument();
    expect(within(tile("Personas in Use")).getByText("-25% vs previous 30 days")).toHaveClass("analytics-change-down");
    expect(within(tile("Time in Chat")).getByText("1h 5m")).toBeInTheDocument();
    // time in chat is up 30% but its colour stays neutral
    expect(within(tile("Time in Chat")).getByText("+30% vs previous 30 days")).toHaveClass("analytics-change-neutral");
  });
  it("shows No change, New, nothing for zeros, and point drops", () => {
    render(<MetricTiles days={7} {...idle}
      data={{ conversations: 20, requests: 10, answered: 0, answered_rate: 0, usage_ms: 0, used_personas: 2 }}
      previous={{ ...previous, conversations: 20, answered_rate: 0.5, usage_ms: 0, used_personas: 0 }}/>);
    expect(within(tile("Conversations")).getByText("No change vs previous 7 days")).toHaveClass("analytics-change-flat");
    expect(within(tile("Personas in Use")).getByText("New")).toHaveClass("analytics-change-new");
    expect(within(tile("Time in Chat")).getByText("0m")).toBeInTheDocument();
    expect(within(tile("Time in Chat")).queryByText(/vs previous|New/)).not.toBeInTheDocument();
    expect(within(tile("Answer Rate")).getByText("-50 pts vs previous 7 days")).toBeInTheDocument();
  });
  it("keeps a decimal for changes under 1% and formats short chat time", () => {
    render(<MetricTiles days={30} {...idle} data={{ ...current, conversations: 1001, usage_ms: 30000 }} previous={{ ...previous, conversations: 1000 }}/>);
    expect(within(tile("Conversations")).getByText("+0.1% vs previous 30 days")).toBeInTheDocument();
    expect(within(tile("Time in Chat")).getByText("<1m")).toBeInTheDocument();
  });
  it("never rounds a change up to 100% unless it is exactly 100%", () => {
    expect(relativeChange(1, 250, 30)?.text).toBe("-99% vs previous 30 days");
    expect(relativeChange(1999, 1000, 30)?.text).toBe("+99% vs previous 30 days");
    expect(relativeChange(0, 250, 30)?.text).toBe("-100% vs previous 30 days");
    expect(relativeChange(2000, 1000, 30)?.text).toBe("+100% vs previous 30 days");
    expect(relativeChange(3000, 1000, 30)?.text).toBe("+200% vs previous 30 days");
  });
  it("says day for a one day range and never shows +0.0%", () => {
    expect(relativeChange(3, 2, 1)?.text).toBe("+50% vs previous 1 day");
    expect(relativeChange(2, 2, 1)?.text).toBe("No change vs previous 1 day");
    expect(relativeChange(2501, 2500, 30)?.text).toBe("+<0.1% vs previous 30 days");
    expect(relativeChange(36_000_000, 36_010_000, 30)?.text).toBe("-<0.1% vs previous 30 days");
  });
  it("shows placeholders while loading and after an error", () => {
    const { rerender } = render(<MetricTiles data={current} previous={previous} days={30} {...loading}/>);
    expect(within(tile("Conversations")).queryByText("25")).not.toBeInTheDocument();
    expect(screen.queryByText(/vs previous/)).not.toBeInTheDocument();
    rerender(<MetricTiles data={current} previous={previous} days={30} {...failed}/>);
    expect(screen.getByText("Totals could not be loaded.")).toBeInTheDocument();
    expect(screen.queryByText("85%")).not.toBeInTheDocument();
  });
});

const daily: DailyActivity[] = Array.from({ length: 30 }, (_, i) => {
  const day = new Date(Date.UTC(2026, 10, 1 + i)).toISOString().slice(0, 10);
  return i === 27 ? { day, conversations: 3, questions: 5, answered: 4, unanswered: 1 }
    : i === 2 ? { day, conversations: 1, questions: 2, answered: 2, unanswered: 0 }
    : { day, conversations: 0, questions: 0, answered: 0, unanswered: 0 };
});

describe("ActivityChart", () => {
  it("draws stacked days with tooltips, a summary and a text table", () => {
    const { container } = render(<ActivityChart daily={daily} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Daily Activity" })).toBeInTheDocument();
    const chart = screen.getByRole("img");
    expect(chart).toHaveAccessibleName(/1 Nov to 30 Nov: 7 questions, 6 answered, 1 not answered\. Busiest day 28 Nov with 5 questions/);
    const busiest = container.querySelector('[data-day="2026-11-28"]')!;
    expect(busiest.querySelector("title")!.textContent).toBe("28 Nov: 5 questions, 4 answered, 1 not answered");
    expect(busiest.querySelector(".analytics-bar-answered")).not.toBeNull();
    expect(busiest.querySelector(".analytics-bar-unanswered")).not.toBeNull();
    // about six day labels for 30 days, starting on the first
    const labels = [...chart.querySelectorAll("text")].map(t => t.textContent).filter(t => /Nov/.test(t ?? ""));
    expect(labels).toEqual(["1 Nov", "6 Nov", "11 Nov", "16 Nov", "21 Nov", "26 Nov"]);
    // y axis max
    expect(within(chart).getByText("5")).toBeInTheDocument();
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows.map(r => r.textContent)).toEqual(["DayQuestionsAnsweredNot Answered", "3 Nov220", "28 Nov541"]);
    expect(screen.getByText("Days with Questions")).toBeInTheDocument();
    expect(screen.getByText("Not Answered", { selector: ".analytics-chart-legend span" })).toBeInTheDocument();
    expect(screen.getByText("Not Answered counts replies with no answer and replies that failed with an error.")).toBeInTheDocument();
    // not answered bars are hatched, not told apart by colour alone
    expect(busiest.querySelector(".analytics-bar-unanswered")!.getAttribute("style")).toMatch(/url\(#hatch-/);
    // every day's bars sit in one stack that grows in from the axis, further along the chart = later
    const stacks = [...container.querySelectorAll(".analytics-bar-stack")];
    expect(stacks).toHaveLength(30);
    expect(busiest.querySelector(".analytics-bar-stack .analytics-bar-answered")).not.toBeNull();
    expect((stacks[0] as SVGElement).style.getPropertyValue("--d")).toBe("0.000");
    expect((stacks[27] as SVGElement).style.getPropertyValue("--d")).toBe("0.900");
  });
  it("pins the first and last day labels to the plot edges", () => {
    const week = daily.slice(0, 7);
    render(<ActivityChart daily={week} {...idle}/>);
    const labels = [...screen.getByRole("img").querySelectorAll("text")].filter(t => /Nov/.test(t.textContent ?? ""));
    expect(labels.map(l => [l.textContent, l.getAttribute("text-anchor")])).toEqual([
      ["1 Nov", "start"], ["3 Nov", "middle"], ["5 Nov", "middle"], ["7 Nov", "end"],
    ]);
  });
  it("groups big counts and widens the gutter so a 7 digit axis label fits", () => {
    const big = daily.map((d, i) => i === 27 ? { ...d, questions: 1234567, answered: 1000000, unanswered: 234567 } : d);
    render(<ActivityChart daily={big} {...idle}/>);
    const chart = screen.getByRole("img");
    const label = within(chart).getByText("1,234,567");
    // the label is right aligned at x, so x must leave room for nine characters
    expect(Number(label.getAttribute("x"))).toBeGreaterThanOrEqual(9 * 6);
    expect(chart).toHaveAccessibleName(/1,234,569 questions, 1,000,002 answered, 234,567 not answered/);
  });
  it("thins labels for any range", () => {
    expect(labelIndexes(7)).toEqual([0, 2, 4, 6]);
    expect(labelIndexes(90)).toHaveLength(6);
    expect(labelIndexes(0)).toEqual([]);
  });
  it("shows loading, error and empty states", () => {
    const { rerender } = render(<ActivityChart daily={undefined} {...loading}/>);
    expect(screen.getByText("Loading daily activity…")).toBeInTheDocument();
    rerender(<ActivityChart daily={undefined} {...failed}/>);
    expect(screen.getByText("Daily activity could not be loaded.")).toBeInTheDocument();
    rerender(<ActivityChart daily={daily.map(d => ({ ...d, questions: 0, answered: 0, unanswered: 0 }))} {...idle}/>);
    expect(screen.getByText("No questions in this period yet.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});

describe("OutcomesPanel", () => {
  const outcomes: AnswerOutcomes = { answered: 30, no_answer: 8, error: 2, cancelled: 3 };
  it("shows the answer rate, counts and the stopped note", () => {
    render(<OutcomesPanel outcomes={outcomes} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Answer Outcomes" })).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("Answered", { selector: ".analytics-donut span" })).toBeInTheDocument();
    expect(screen.queryByText(/completed/i)).not.toBeInTheDocument();
    expect(screen.getByRole("img")).toHaveAccessibleName("75% answered of 40 replies: 30 answered, 8 no answer, 2 errors");
    const legend = screen.getByLabelText("Answer outcome counts");
    expect([...legend.querySelectorAll("div")].map(row => row.textContent)).toEqual(["Answered30", "No Answer8", "Error2"]);
    expect(screen.getByText("3 stopped by the asker, not counted")).toBeInTheDocument();
    expect(screen.getByText("40 replies")).toBeInTheDocument();
  });
  it("draws the segments through a mask that shows the full ring even without any css", () => {
    const { container } = render(<OutcomesPanel outcomes={outcomes} {...idle}/>);
    const masked = container.querySelector("g[mask]")!;
    const id = masked.getAttribute("mask")!.match(/^url\(#(.+)\)$/)![1];
    const ring = container.querySelector(`mask[id="${id}"] circle`)!;
    expect(ring).toHaveClass("analytics-donut-reveal");
    // white shows through a mask and black hides, so these can't be left to the stylesheet
    expect([ring.getAttribute("fill"), ring.getAttribute("stroke"), ring.getAttribute("stroke-dasharray")]).toEqual(["none", "#fff", "100 100"]);
    expect(masked.querySelectorAll("circle")).toHaveLength(3);
  });
  it("never rounds a rate with failures up to 100%", () => {
    render(<OutcomesPanel outcomes={{ answered: 1999, no_answer: 1, error: 0, cancelled: 0 }} {...idle}/>);
    expect(screen.getByText("99%")).toBeInTheDocument();
    expect(screen.getByText("2,000 replies")).toBeInTheDocument();
    expect(screen.getByLabelText("Answer outcome counts")).toHaveTextContent("Answered1,999");
  });
  it("leaves the note out with no stopped replies and handles states", () => {
    const { rerender } = render(<OutcomesPanel outcomes={{ ...outcomes, cancelled: 0 }} {...idle}/>);
    expect(screen.queryByText(/stopped by the asker/)).not.toBeInTheDocument();
    rerender(<OutcomesPanel outcomes={undefined} {...loading}/>);
    expect(screen.getByText("Loading answer outcomes…")).toBeInTheDocument();
    rerender(<OutcomesPanel outcomes={outcomes} {...failed}/>);
    expect(screen.getByText("Answer outcomes could not be loaded.")).toBeInTheDocument();
    rerender(<OutcomesPanel outcomes={{ answered: 0, no_answer: 0, error: 0, cancelled: 1 }} {...idle}/>);
    expect(screen.getByText("No finished replies in this period yet.")).toBeInTheDocument();
    expect(screen.getByText("1 stopped by the asker, not counted")).toBeInTheDocument();
  });
});

const gaps: KnowledgeGaps = {
  unanswered_total: 7,
  unanswered: [
    { question: "What is the pile test schedule?", asks: 4, persona_id: 2, persona: "Foundations Lead", persona_kind: "team" as const, last_asked: "2026-11-28T15:00:00Z" },
    { question: "Who approves the dewatering plan?", asks: 1, persona_id: null, persona: "No persona", persona_kind: null, last_asked: "2026-11-20T15:00:00Z" },
  ],
  interview_gaps_total: 2,
  interview_gaps: [
    { interview_id: "a1", subject: "Jane Doe", topic: "Drainage", gap: "How the outfall permit was renewed" },
    { interview_id: "a2", subject: "Interview", topic: "Contracts", gap: "Which vendors need sign-off" },
  ],
};

describe("KnowledgeGapsPanel", () => {
  it("lists unanswered questions and interview gaps", () => {
    render(<KnowledgeGapsPanel gaps={gaps} {...idle}/>);
    expect(screen.getByRole("heading", { level: 2, name: "Knowledge Gaps" })).toBeInTheDocument();
    expect(screen.getByText("Ask these in the next interview")).toBeInTheDocument();
    const unanswered = within(screen.getByRole("list", { name: "Unanswered questions" })).getAllByRole("listitem");
    expect(unanswered).toHaveLength(2);
    expect(within(unanswered[0]).getByText("What is the pile test schedule?").tagName).toBe("Q");
    expect(unanswered[0].querySelector("strong")).toHaveTextContent("4 asks");
    expect(within(unanswered[0]).getByText("Asked of Foundations Lead, last 28 Nov")).toBeInTheDocument();
    // a team persona gets the people icon, a chat with no persona the documents one
    expect(unanswered[0].querySelector(".persona-icon--people")).toBeInTheDocument();
    expect(unanswered[1].querySelector(".persona-icon--library")).toBeInTheDocument();
    expect(screen.getByText("Showing 2 of 7")).toBeInTheDocument();
    const flagged = within(screen.getByRole("list", { name: "Flagged in interviews" })).getAllByRole("listitem");
    expect(within(flagged[0]).getByText("Drainage")).toBeInTheDocument();
    expect(within(flagged[0]).getByText("How the outfall permit was renewed")).toBeInTheDocument();
    expect(within(flagged[0]).getByText("Interview with Jane Doe")).toBeInTheDocument();
    expect(within(flagged[1]).getByText("Interview")).toBeInTheDocument();
    // all interview gaps are shown, so no "Showing" line for them
    expect(screen.queryByText("Showing 2 of 2")).not.toBeInTheDocument();
    expect(screen.getByText("9 gaps")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 3 }).map(h => h.textContent)).toEqual(["Unanswered Questions", "Flagged in Interviews"]);
  });
  it("says so when one part is empty, and when both are", () => {
    const { rerender } = render(<KnowledgeGapsPanel gaps={{ ...gaps, interview_gaps: [], interview_gaps_total: 0 }} {...idle}/>);
    expect(screen.getByText("No gaps flagged in interviews in this period.")).toBeInTheDocument();
    rerender(<KnowledgeGapsPanel gaps={{ unanswered: [], unanswered_total: 0, interview_gaps: [], interview_gaps_total: 0 }} {...idle}/>);
    expect(screen.getByText("No gaps found in this period.")).toBeInTheDocument();
    rerender(<KnowledgeGapsPanel gaps={undefined} {...loading}/>);
    expect(screen.getByText("Loading knowledge gaps…")).toBeInTheDocument();
    rerender(<KnowledgeGapsPanel gaps={gaps} {...failed}/>);
    expect(screen.getByText("Knowledge gaps could not be loaded.")).toBeInTheDocument();
  });
});

const citations: DocumentCitations = {
  answers_with_citations: 12,
  cited: [
    { document_id: 1, title: "Pile Load Test Report.pdf", answers: 8, last_cited: "2026-11-29T10:00:00Z" },
    { document_id: 2, title: "Drainage Memo.docx", answers: 3, last_cited: "2026-11-21T10:00:00Z" },
  ],
  sources: 9,
  sources_cited: 2,
  // the API sends at most 5 of the 7 uncited sources
  never_cited: Array.from({ length: 5 }, (_, i) => ({ document_id: 10 + i, title: `Old Spec ${i + 1}.pdf`, persona_id: 2, persona: "Foundations Lead", persona_kind: "team" as const })),
};

describe("CitationsPanel", () => {
  it("shows coverage, the most cited and the never cited", () => {
    render(<CitationsPanel citations={citations} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Document Citations" })).toBeInTheDocument();
    expect(screen.getByText("2 of 9 (22%)")).toBeInTheDocument();
    expect(screen.getByText("12 answers cited a document")).toBeInTheDocument();
    const cited = within(screen.getByRole("list", { name: "Most cited documents" })).getAllByRole("listitem");
    expect(within(cited[0]).getByText("Pile Load Test Report.pdf")).toBeInTheDocument();
    expect(cited[0].querySelector("strong")).toHaveTextContent("8 answers");
    expect(within(cited[0]).getByText("Last cited 29 Nov")).toBeInTheDocument();
    expect(screen.getByText("Answers with Citations")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Not Cited in This Period" })).toBeInTheDocument();
    expect(screen.getByText("Persona sources no answer cited in the selected period. They may have been cited before it.")).toBeInTheDocument();
    const never = screen.getByRole("list", { name: "Not cited in this period" });
    expect(within(never).getAllByRole("listitem")).toHaveLength(5);
    expect(within(never).getByText("Old Spec 5.pdf")).toBeInTheDocument();
    expect(within(never).getAllByText("Foundations Lead")[0].querySelector(".persona-icon--people")).toBeInTheDocument();
    expect(screen.getByText("Showing the first 5 of 7 uncited sources.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
  it("handles empty parts and states", () => {
    const { rerender } = render(<CitationsPanel citations={{ ...citations, cited: [], answers_with_citations: 1, sources_cited: 9, never_cited: [] }} {...idle}/>);
    expect(screen.getByText("No answers cited a document in this period.")).toBeInTheDocument();
    expect(screen.getByText("Every source was cited at least once in this period.")).toBeInTheDocument();
    expect(screen.getByText("1 answer cited a document")).toBeInTheDocument();
    rerender(<CitationsPanel citations={{ answers_with_citations: 0, cited: [], sources: 0, sources_cited: 0, never_cited: [] }} {...idle}/>);
    expect(screen.getByText("No published persona sources yet")).toBeInTheDocument();
    expect(screen.getByText("No persona sources to check.")).toBeInTheDocument();
    rerender(<CitationsPanel citations={undefined} {...loading}/>);
    expect(screen.getByText("Loading document citations…")).toBeInTheDocument();
    rerender(<CitationsPanel citations={citations} {...failed}/>);
    expect(screen.getByText("Document citations could not be loaded.")).toBeInTheDocument();
  });
});

const pilot: PilotMeasures = {
  interviews_measured: 3, avg_interview_minutes: 14.6, drafts_measured: 4, median_hours_to_draft: 30.25,
  topics_summarized: 12, topics_fully_captured: 5, published_personas: 3, working_personas: 2,
};
const card = (title: string) => screen.getByRole("heading", { level: 3, name: title }).closest("li") as HTMLElement;

describe("PilotMeasuresPanel", () => {
  it("judges each measure against its target", () => {
    render(<PilotMeasuresPanel pilot={pilot} {...idle}/>);
    expect(screen.getByRole("heading", { level: 2, name: "Pilot Success Measures" })).toBeInTheDocument();
    expect(within(card("Average Interview Duration")).getByText("15 minutes")).toBeInTheDocument();
    expect(within(card("Average Interview Duration")).getByText("On Track")).toBeInTheDocument();
    expect(within(card("Average Interview Duration")).getByText("From 3 interviews")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("30.3 hours")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("Above Target")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("From 4 drafts")).toBeInTheDocument();
    // 5 of 12 is not a majority
    expect(within(card("Topics Fully Captured")).getByText("5 of 12 (42%)")).toBeInTheDocument();
    expect(within(card("Topics Fully Captured")).getByText("Below Target")).toBeInTheDocument();
    expect(within(card("Working Personas")).getByText("2 of 3")).toBeInTheDocument();
    expect(within(card("Working Personas")).getByText("On Track")).toBeInTheDocument();
  });
  it("judges the rounded numbers the cards show", () => {
    const { rerender } = render(<PilotMeasuresPanel pilot={{ ...pilot, avg_interview_minutes: 9.6, median_hours_to_draft: 24.04 }} {...idle}/>);
    // 9.6 shows as 10 minutes and 24.04 as 24 hours, so both are on track, not just under or over
    expect(within(card("Average Interview Duration")).getByText("10 minutes")).toBeInTheDocument();
    expect(within(card("Average Interview Duration")).getByText("On Track")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("24 hours")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("On Track")).toBeInTheDocument();
    rerender(<PilotMeasuresPanel pilot={{ ...pilot, avg_interview_minutes: 0.3 }} {...idle}/>);
    expect(within(card("Average Interview Duration")).getByText("Under a minute")).toBeInTheDocument();
    expect(within(card("Average Interview Duration")).getByText("Below Target")).toBeInTheDocument();
  });
  it("says Not Enough Data when nothing was measured", () => {
    render(<PilotMeasuresPanel {...idle} pilot={{ interviews_measured: 0, avg_interview_minutes: null, drafts_measured: 0, median_hours_to_draft: null,
      topics_summarized: 0, topics_fully_captured: 0, published_personas: 0, working_personas: 0 }}/>);
    expect(screen.getAllByText("Not Enough Data")).toHaveLength(4);
    expect(screen.queryByText(/null|NaN/)).not.toBeInTheDocument();
    expect(within(card("Average Interview Duration")).getByText("From 0 interviews")).toBeInTheDocument();
  });
  it("flags short interviews and few working personas, and handles states", () => {
    const { rerender } = render(<PilotMeasuresPanel pilot={{ ...pilot, avg_interview_minutes: 6, median_hours_to_draft: 0.5, working_personas: 1 }} {...idle}/>);
    expect(within(card("Average Interview Duration")).getByText("Below Target")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("30 minutes")).toBeInTheDocument();
    expect(within(card("Time to Draft Persona")).getByText("On Track")).toBeInTheDocument();
    expect(within(card("Working Personas")).getByText("Below Target")).toBeInTheDocument();
    rerender(<PilotMeasuresPanel pilot={undefined} {...loading}/>);
    expect(screen.getByText("Loading pilot success measures…")).toBeInTheDocument();
    rerender(<PilotMeasuresPanel pilot={pilot} {...failed}/>);
    expect(screen.getByText("Pilot success measures could not be loaded.")).toBeInTheDocument();
  });
});

const adoption: Adoption = {
  active_users: 9, returning_users: 6, new_users: 3,
  weekly: [{ week_start: "2026-11-17", users: 4 }, { week_start: "2026-11-24", users: 7 }],
};

describe("AdoptionPanel", () => {
  it("shows users and a weekly chart", () => {
    render(<AdoptionPanel adoption={adoption} {...idle}/>);
    const stats = screen.getByLabelText("Adoption summary");
    expect([...stats.querySelectorAll("dt")].map(dt => [dt.textContent, dt.nextElementSibling?.textContent]))
      .toEqual([["Active Users", "9"], ["New Users", "3"], ["Returning Users", "6"]]);
    // only dt and dd inside each group
    expect(stats.querySelectorAll(":scope > div > :not(dt):not(dd)")).toHaveLength(0);
    expect(screen.getByText("First chat in this period", { selector: "dd" })).toBeInTheDocument();
    const chart = screen.getByRole("img");
    expect(chart).toHaveAccessibleName("Users per week: Week of 17 Nov: 4 users; Week of 24 Nov: 7 users");
    expect(screen.getByText("Weeks start on Monday. The first and last weeks may be partial.")).toBeInTheDocument();
    expect(within(chart).getByText("24 Nov")).toBeInTheDocument();
    expect([...chart.querySelectorAll("title")].map(t => t.textContent)).toEqual(["Week of 17 Nov: 4 users", "Week of 24 Nov: 7 users"]);
  });
  it("renders nothing for non-admins", () => {
    const { container } = render(<AdoptionPanel adoption={null} {...idle}/>);
    expect(container).toBeEmptyDOMElement();
  });
  it("shows loading, error and empty states", () => {
    const { rerender } = render(<AdoptionPanel adoption={undefined} {...loading}/>);
    expect(screen.getByText("Loading adoption…")).toBeInTheDocument();
    rerender(<AdoptionPanel adoption={undefined} {...failed}/>);
    expect(screen.getByText("Adoption could not be loaded.")).toBeInTheDocument();
    rerender(<AdoptionPanel adoption={{ active_users: 0, returning_users: 0, new_users: 0, weekly: [] }} {...idle}/>);
    expect(screen.getByText("No active users in this period yet.")).toBeInTheDocument();
  });
});

const review: ReviewFunnel = { draft: 2, in_review: 1, approved: 0, rejected: 1, published: 4, avg_review_hours: 5.25, reviews_measured: 3 };

describe("ReviewPipelinePanel", () => {
  it("shows each stage in order with rejected and the review time", () => {
    render(<ReviewPipelinePanel review={review} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Persona Review Pipeline" })).toBeInTheDocument();
    const stages = within(screen.getByRole("list", { name: "Review stages" })).getAllByRole("listitem");
    expect(stages.map(li => li.querySelector(".analytics-stage")!.textContent)).toEqual(["Draft2", "In Review1", "Approved0", "Published4"]);
    expect(screen.getAllByText("→")).toHaveLength(3);
    expect(screen.getByText("Rejected").nextElementSibling).toHaveTextContent("1");
    expect(screen.getByText("5.3 hours (3 reviews)")).toBeInTheDocument();
    expect(screen.getByText("4 personas")).toBeInTheDocument();
  });
  it("doesn't count a published persona twice", () => {
    render(<ReviewPipelinePanel review={{ ...review, draft: 0, in_review: 0, approved: 5, rejected: 0, published: 5 }} {...idle}/>);
    expect(screen.getByText("5 personas")).toBeInTheDocument();
  });
  it("says when no reviews were decided, and handles states", () => {
    const { rerender } = render(<ReviewPipelinePanel review={{ ...review, avg_review_hours: null, reviews_measured: 0 }} {...idle}/>);
    expect(screen.getByText("No reviews decided in this period.")).toBeInTheDocument();
    rerender(<ReviewPipelinePanel review={{ draft: 0, in_review: 0, approved: 0, rejected: 0, published: 0, avg_review_hours: null, reviews_measured: 0 }} {...idle}/>);
    expect(screen.getByText("No personas in review yet.")).toBeInTheDocument();
    rerender(<ReviewPipelinePanel review={undefined} {...loading}/>);
    expect(screen.getByText("Loading the review pipeline…")).toBeInTheDocument();
    rerender(<ReviewPipelinePanel review={review} {...failed}/>);
    expect(screen.getByText("The review pipeline could not be loaded.")).toBeInTheDocument();
  });
});

describe("ResponseTimesPanel", () => {
  const times: ResponseTimes = { replies_measured: 24, median_ms: 4240, p95_ms: 812 };
  it("shows median and 95th percentile in seconds", () => {
    render(<ResponseTimesPanel responseTimes={times} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Response Times" })).toBeInTheDocument();
    expect(screen.getByText("Median").nextElementSibling).toHaveTextContent("4.2s");
    expect(screen.getByText("95th Percentile").nextElementSibling).toHaveTextContent("0.8s");
    expect(screen.getByText("From 24 answered replies")).toBeInTheDocument();
    expect(screen.getByText("No-answer replies skip the model, so they're not included.")).toBeInTheDocument();
  });
  it("never prints null and handles states", () => {
    const { rerender } = render(<ResponseTimesPanel responseTimes={{ replies_measured: 1, median_ms: 1500, p95_ms: null }} {...idle}/>);
    expect(screen.getByText("From 1 answered reply")).toBeInTheDocument();
    expect(screen.getByText("95th Percentile").nextElementSibling).toHaveTextContent("n/a");
    rerender(<ResponseTimesPanel responseTimes={{ replies_measured: 0, median_ms: null, p95_ms: null }} {...idle}/>);
    expect(screen.getByText("No answered replies in this period yet.")).toBeInTheDocument();
    expect(screen.queryByText(/null/)).not.toBeInTheDocument();
    rerender(<ResponseTimesPanel responseTimes={undefined} {...loading}/>);
    expect(screen.getByText("Loading response times…")).toBeInTheDocument();
    rerender(<ResponseTimesPanel responseTimes={times} {...failed}/>);
    expect(screen.getByText("Response times could not be loaded.")).toBeInTheDocument();
  });
});

describe("RetainedKnowledgeCallout", () => {
  const retained: RetainedKnowledge = { answers: 12, personas: 2, people: ["Jane Doe", "John Smith"] };
  it("names the colleagues whose knowledge answered questions", () => {
    render(<RetainedKnowledgeCallout retained={retained}/>);
    expect(screen.getByRole("complementary", { name: "Retained knowledge" }))
      .toHaveTextContent("12 answers came from the knowledge of colleagues who have left: Jane Doe and John Smith.");
  });
  it("lists three names and handles one answer with no names", () => {
    const { rerender } = render(<RetainedKnowledgeCallout retained={{ answers: 3, personas: 3, people: ["A", "B", "C"] }}/>);
    // the API sends at most three names, so three may not be everyone
    expect(screen.getByRole("complementary")).toHaveTextContent("3 answers came from the knowledge of colleagues who have left, including A, B and C.");
    rerender(<RetainedKnowledgeCallout retained={{ answers: 1, personas: 1, people: [] }}/>);
    expect(screen.getByRole("complementary")).toHaveTextContent(/^1 answer came from the knowledge of colleagues who have left\.$/);
  });
  it("renders nothing without answers or data", () => {
    const { container, rerender } = render(<RetainedKnowledgeCallout retained={{ answers: 0, personas: 1, people: ["Jane Doe"] }}/>);
    expect(container).toBeEmptyDOMElement();
    rerender(<RetainedKnowledgeCallout retained={undefined}/>);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("toCsv", () => {
  it("quotes commas, quotes and line breaks and joins rows with CRLF", () => {
    expect(toCsv([["Persona", "Question", "Asks"], ["Lead, Foundations", 'Say "hi"', 3], ["Multi\nline", null, undefined]]))
      .toBe('Persona,Question,Asks\r\n"Lead, Foundations","Say ""hi""",3\r\n"Multi\nline",,');
  });
  it("guards text that a spreadsheet would run as a formula", () => {
    expect(toCsv([["=SUM(A1)", "+1", "-2", "@cmd", "\tx", "a=b"]])).toBe("'=SUM(A1),'+1,'-2,'@cmd,'\tx,a=b");
    // a quoted field keeps the guard inside the quotes
    expect(toCsv([['=HYPERLINK("x")']])).toBe('"\'=HYPERLINK(""x"")"');
    // real numbers are left alone
    expect(toCsv([[-5, 0.5, true]])).toBe("-5,0.5,true");
  });
  it("guards formulas after leading spaces and in fullwidth forms", () => {
    expect(toCsv([["  =SUM(A1)", " +1", "\u3000-2", " @cmd"]])).toBe("'  =SUM(A1),' +1,'\u3000-2,' @cmd");
    expect(toCsv([["\uFF1D1+1", "\uFF0B1", "\uFF0D1", "\uFF20x"]])).toBe("'\uFF1D1+1,'\uFF0B1,'\uFF0D1,'\uFF20x");
    expect(toCsv([["\rx", "plain text", "  spaced", "x-1"]])).toBe("\"'\rx\",plain text,  spaced,x-1");
  });
});

describe("downloadCsv", () => {
  afterEach(() => vi.restoreAllMocks());
  it("downloads a CSV blob through a temporary link", async () => {
    vi.useFakeTimers();
    const created: Blob[] = [];
    const createObjectURL = vi.fn((blob: Blob) => { created.push(blob); return "blob:csv"; });
    const revokeObjectURL = vi.fn();
    const original = { createObjectURL: URL.createObjectURL, revokeObjectURL: URL.revokeObjectURL };
    Object.assign(URL, { createObjectURL, revokeObjectURL });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      expect(this.download).toBe("gaps.csv");
      expect(this.href).toBe("blob:csv");
      expect(document.body.contains(this)).toBe(true);
    });
    downloadCsv("gaps", [["a", "b"], [1, 2]]);
    expect(click).toHaveBeenCalledTimes(1);
    expect(document.querySelector("a[download]")).toBeNull();
    expect(created[0].type).toBe("text/csv;charset=utf-8");
    expect(revokeObjectURL).not.toHaveBeenCalled();
    vi.runAllTimers();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:csv");
    vi.useRealTimers();
    Object.assign(URL, original);
    // decoding as text drops the byte order mark, so check the raw bytes for it
    const buffer = await new Promise<ArrayBuffer>(resolve => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as ArrayBuffer);
      reader.readAsArrayBuffer(created[0]);
    });
    const bytes = new Uint8Array(buffer);
    expect([...bytes.slice(0, 3)]).toEqual([0xef, 0xbb, 0xbf]);
    expect(new TextDecoder().decode(bytes.slice(3))).toBe("a,b\r\n1,2");
  });
});

describe("percentOf", () => {
  it("only shows 100% and 0% for exact rates", () => {
    expect(percentOf(1)).toBe("100%");
    expect(percentOf(0)).toBe("0%");
    expect(percentOf(199 / 200)).toBe("99%");
    expect(percentOf(0.9999)).toBe("99%");
    expect(percentOf(1 / 200)).toBe("1%");
    expect(percentOf(1 / 1000)).toBe("<1%");
    expect(percentOf(0.854)).toBe("85%");
  });
  it("allows growth above 100% and never prints NaN", () => {
    expect(percentOf(12.5)).toBe("1,250%");
    expect(percentOf(Number.NaN)).toBe("n/a");
  });
});

describe("formatHours", () => {
  it("says under a minute instead of rounding up to a minute", () => {
    expect(formatHours(0)).toBe("Under a minute");
    expect(formatHours(0.5 / 60)).toBe("Under a minute");
    expect(formatHours(1 / 60)).toBe("1 minute");
    expect(formatHours(0.75)).toBe("45 minutes");
  });
  it("turns 60 rounded minutes into an hour and keeps one decimal", () => {
    expect(formatHours(0.999)).toBe("1 hour");
    expect(formatHours(59.4 / 60)).toBe("59 minutes");
    expect(formatHours(1)).toBe("1 hour");
    expect(formatHours(6.54)).toBe("6.5 hours");
    expect(formatHours(1234.5)).toBe("1,234.5 hours");
  });
});

describe("titleCase", () => {
  it("capitalizes words split on spaces and keeps small words lowercase", () => {
    expect(titleCase("in review")).toBe("In Review");
    expect(titleCase("waiting for the employee")).toBe("Waiting for the Employee");
    expect(titleCase("don't stop")).toBe("Don't Stop");
    expect(titleCase("sign in")).toBe("Sign In");
    expect(titleCase("document")).toBe("Document");
  });
});
