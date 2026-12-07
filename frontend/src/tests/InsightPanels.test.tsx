import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { CommonQuestion, InterviewPatterns } from "../api/analytics";
import { CommonQuestionsPanel, InterviewPatternsPanel } from "../components/analytics/InsightPanels";

const idle = { isLoading: false, error: null };
const questions: CommonQuestion[] = [
  { question: "How dense should the boring program be?", asks: 3, conversations: 3, last_asked: "2026-11-28T10:00:00Z",
    personas: [{ persona_id: 1, persona: "Geotechnical Engineering Guide", persona_kind: "team" as const, asks: 2 }, { persona_id: null, persona: "No persona", persona_kind: null, asks: 1 }] },
  { question: "Who signs off the stormwater permit?", asks: 1, conversations: 1, last_asked: "2026-11-27T10:00:00Z", personas: [] },
];
const patterns: InterviewPatterns = {
  interviews: 1, answers: 4, avg_answer_words: 98.6, topics_covered: 2, topics_followed_up: 1, follow_up_rate: 0.5,
  topics: [{ topic: "Foundations", interviews: 1, answers: 3 }, { topic: "Drainage", interviews: 1, answers: 1 }],
};

describe("CommonQuestionsPanel", () => {
  it("ranks questions and shows who they were asked of", () => {
    render(<CommonQuestionsPanel questions={questions} {...idle}/>);
    const items = within(screen.getByRole("list", { name: "Common Questions" })).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(within(items[0]).getByText("01")).toBeInTheDocument();
    expect(within(items[0]).getByText("3")).toBeInTheDocument();
    // what people typed is a quotation
    expect(within(items[0]).getByText("How dense should the boring program be?").tagName).toBe("Q");
    expect(within(items[0]).getByText("Asked of Geotechnical Engineering Guide (2), No persona (1)")).toBeInTheDocument();
    // each name has its icon in front: people for the team persona, documents for no persona
    expect([...items[0].querySelectorAll(".persona-icon")].map(icon => icon.className)).toEqual(["persona-icon persona-icon--people", "persona-icon persona-icon--library"]);
    // no persona breakdown, no "Asked of" line
    expect(within(items[1]).queryByText(/Asked of/)).not.toBeInTheDocument();
  });
  it("shows loading, error and empty states", () => {
    const { rerender } = render(<CommonQuestionsPanel questions={undefined} isLoading error={null}/>);
    expect(screen.getByText("Loading questions…")).toBeInTheDocument();
    rerender(<CommonQuestionsPanel questions={undefined} isLoading={false} error="500"/>);
    expect(screen.getByText("Questions could not be loaded.")).toBeInTheDocument();
    rerender(<CommonQuestionsPanel questions={[]} {...idle}/>);
    expect(screen.getByText("No typed questions in this period yet.")).toBeInTheDocument();
  });
});

describe("InterviewPatternsPanel", () => {
  it("shows answer length, follow-ups and the most covered topics", () => {
    render(<InterviewPatternsPanel patterns={patterns} {...idle}/>);
    expect(screen.getByText("1 interview", { selector: ".analytics-badge" })).toBeInTheDocument();
    const stats = screen.getByLabelText("Interview answer summary");
    expect(within(stats).getByText("99 words")).toBeInTheDocument();
    expect(within(stats).getByText("50%")).toBeInTheDocument();
    expect(within(stats).getByText("1 of 2 topics")).toBeInTheDocument();
    const topics = within(screen.getByRole("list", { name: "Most covered interview topics" })).getAllByRole("listitem");
    expect(topics.map(li => within(li).getByText(/Foundations|Drainage/).textContent)).toEqual(["Foundations", "Drainage"]);
  });
  it("shows loading, error and empty states", () => {
    const { rerender } = render(<InterviewPatternsPanel patterns={undefined} isLoading error={null}/>);
    expect(screen.getByText("Loading interview patterns…")).toBeInTheDocument();
    rerender(<InterviewPatternsPanel patterns={undefined} isLoading={false} error="500"/>);
    expect(screen.getByText("Interview patterns could not be loaded.")).toBeInTheDocument();
    rerender(<InterviewPatternsPanel patterns={{ ...patterns, interviews: 0, answers: 0, avg_answer_words: null, topics_covered: 0, topics_followed_up: 0, follow_up_rate: null, topics: [] }} {...idle}/>);
    expect(screen.getByText("No interview answers in this period yet.")).toBeInTheDocument();
    expect(screen.getByText("0 interviews")).toBeInTheDocument();
  });
});
