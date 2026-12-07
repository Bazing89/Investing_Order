import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AnalyticsRange, ChatAnalytics } from "../api/analytics";
import { PersonaDirectoryPage } from "../pages/PersonaDirectoryPage";
import { AnalyticsPage, needsKnowledge, rankPersonas } from "../pages/AnalyticsPage";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

vi.mock("../hooks/usePersonas", () => ({ usePersonas: () => ({ personas: [
  { id: 11, name: "Foundation Guide", description: "Foundations", kind: "team", published: true, source_count: 2, indexed_count: 1, contributors: [] },
  { id: 22, name: "Water Guide", description: "Stormwater", kind: "individual", published: true, source_count: 3, indexed_count: 3, contributors: [] },
], loading: false, error: null, reload: vi.fn() }) }));
// the signed-in role, which the page only uses until the first summary arrives
const auth = vi.hoisted(() => ({ role: "user" }));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "u1", role: auth.role } }) }));
const captureApi = vi.hoisted(() => vi.fn(async () => ({ items: [], next_cursor: null, scope: "own" })));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => captureApi }));

describe("PersonaDirectoryPage", () => {
  it("filters by search and clears", async () => {
    const user = userEvent.setup();
    render(<WorkspaceStateProvider><PersonaDirectoryPage /></WorkspaceStateProvider>);
    await user.type(screen.getByLabelText("Search Persona Library"), "stormwater");
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(1);
    await user.clear(screen.getByLabelText("Search Persona Library"));
    await user.type(screen.getByLabelText("Search Persona Library"), "zzz");
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(2);
  });
});

const noInterviews: ChatAnalytics["interviews"] = { interviews: 0, answers: 0, avg_answer_words: null, topics_covered: 0, topics_followed_up: 0, follow_up_rate: null, topics: [] };
// the panels added on top of the original summary, empty unless a test fills them in
const insights = (days: number, scope: "all" | "own") => ({
  active_users: scope === "all" ? 2 : 1,
  outcomes: { answered: 0, no_answer: 0, error: 0, cancelled: 0 },
  previous: { from: "2026-09-04", to: "2026-10-03", conversations: 0, requests: 0, answered: 0, answered_rate: null, usage_ms: 0, used_personas: 0, active_users: 0 },
  daily: Array.from({ length: days }, (_, i) => ({ day: `2026-10-${String(i + 1).padStart(2, "0")}`, conversations: 0, questions: 0, answered: 0, unanswered: 0 })).slice(0, 3),
  gaps: { unanswered_total: 0, unanswered: [], interview_gaps_total: 0, interview_gaps: [] },
  citations: { answers_with_citations: 0, cited: [], sources: 0, sources_cited: 0, never_cited: [] },
  pilot: { interviews_measured: 0, avg_interview_minutes: null, drafts_measured: 0, median_hours_to_draft: null, topics_summarized: 0, topics_fully_captured: 0, published_personas: 0, working_personas: 0 },
  adoption: scope === "all" ? { active_users: 2, returning_users: 1, new_users: 1, weekly: [] } : null,
  review: { draft: 0, in_review: 0, approved: 0, rejected: 0, published: 0, avg_review_hours: null, reviews_measured: 0 },
  response_times: { replies_measured: 0, median_ms: null, p95_ms: null },
  retained: { answers: 0, personas: 0, people: [] },
  depth: days === 7
    ? { conversations: 0, single_turn: 0, multi_turn: 0, avg_questions: null, short: 0, medium: 0, long: 0 }
    : { conversations: 10, single_turn: 4, multi_turn: 6, avg_questions: 2.4, short: 3, medium: 5, long: 2 },
});
const summary = (days: number): ChatAnalytics => days === 7
  ? { from: "2026-10-27", to: "2026-11-02", scope: "own", conversations: 34, requests: 33, answered: 30, answered_rate: 30 / 33, usage_ms: 45 * 60_000, used_personas: 2,
      personas: [], topics: [], persona_users: [], questions: [], interviews: noInterviews, ...insights(7, "own") }
  : { from: "2026-10-04", to: "2026-11-02", scope: "all", conversations: 128, requests: 120, answered: 110, answered_rate: 110 / 120, usage_ms: (2 * 60 + 5) * 60_000, used_personas: 3,
      personas: [], topics: [{ topic: "Foundation decisions", conversations: 12, questions: 18 }],
      questions: [{ question: "Why did we pick piles?", asks: 4, conversations: 3, last_asked: "2026-11-02T10:00:00Z", personas: [{ persona_id: 11, persona: "Geotechnical Engineering Guide", persona_kind: "team" as const, asks: 4 }] }],
      interviews: { ...noInterviews, interviews: 2, answers: 9, avg_answer_words: 87.4, topics_covered: 4, topics_followed_up: 3, follow_up_rate: 0.75, topics: [{ topic: "Staffing across offices", interviews: 1, answers: 5 }] },
      persona_users: [
        { persona_id: 11, persona: "Geotechnical Engineering Guide", persona_kind: "team" as const, user_id: "u1", user: "Jane", conversations: 12, messages: 31, requests: 14, answered: 13, answered_rate: 13 / 14, errors: 1, usage_ms: 40 * 60_000, last_used: "2026-11-02T15:30:00Z" },
        { persona_id: 22, persona: "Civil Engineering Guide", persona_kind: "team" as const, user_id: "u2", user: "boss@example.com", conversations: 6, messages: 9, requests: 0, answered: 0, answered_rate: null, errors: 0, usage_ms: 0, last_used: "2026-11-01T09:00:00Z" },
      ], ...insights(30, "all") };

const hook = vi.hoisted(() => ({ result: vi.fn() }));
vi.mock("../hooks/useChatAnalytics", () => ({ useChatAnalytics: hook.result }));
const csv = vi.hoisted(() => ({ download: vi.fn() }));
vi.mock("../lib/csv", async original => ({ ...await original<typeof import("../lib/csv")>(), downloadCsv: csv.download }));
vi.mock("../hooks/useEmbeddingMap", () => ({ useEmbeddingMap: () => ({ data: null, isLoading: false, progress: null, error: null, generate: vi.fn() }) }));
// the 7 day summary for { days: 7 }, the 30 day one for anything else
const loaded = (range: AnalyticsRange) => ({ data: summary("days" in range ? range.days : 30), isLoading: false, error: null, reload: vi.fn() });

describe("analytics", () => {
  beforeEach(() => { hook.result.mockImplementation(loaded); auth.role = "user"; });
  afterEach(() => { vi.useRealTimers(); });

  it("renders the API summary and admin usage details", async () => {
    render(<AnalyticsPage />);
    expect(hook.result).toHaveBeenLastCalledWith({ days: 30 });
    expect(screen.getByRole("heading", { name: "Organization Analytics" })).toBeInTheDocument();
    expect(screen.getByText("128")).toBeInTheDocument();
    expect(screen.getByText("92%")).toBeInTheDocument();
    expect(screen.getByText("2h 5m")).toBeInTheDocument();
    expect(screen.getByText("Admin View")).toBeInTheDocument();
    expect(screen.getByText("Showing every user's activity")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Conversations by persona" })).not.toBeInTheDocument();
    const topics = screen.getByRole("table", { name: "Common Topics" });
    expect(within(topics).getByRole("rowheader", { name: "Foundation decisions" })).toBeInTheDocument();
    expect(within(topics).getByText("18")).toBeInTheDocument();
    expect(screen.getByText("4 Oct to 2 Nov 2026")).toBeInTheDocument();
    const questions = screen.getByRole("list", { name: "Common Questions" });
    expect(within(questions).getByText("Why did we pick piles?")).toBeInTheDocument();
    expect(within(questions).getByText("Asked of Geotechnical Engineering Guide")).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("87 words")).toBeInTheDocument();
    expect(screen.queryByText("Not yet available")).not.toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Knowledge captured" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByText("Usage Details"));
    const table = screen.getByRole("table", { name: "Persona usage by user" });
    const rows = within(table).getAllByRole("row");
    expect(within(table).getByRole("columnheader", { name: "User" })).toBeInTheDocument();
    expect(within(table).getByRole("columnheader", { name: "Messages" })).toBeInTheDocument();
    expect(within(table).queryByRole("columnheader", { name: "Requests" })).not.toBeInTheDocument();
    expect(rows).toHaveLength(3);
    expect(within(rows[1]).getByRole("rowheader", { name: "Geotechnical Engineering Guide" })).toBeInTheDocument();
    expect(within(rows[1]).getByText("Jane")).toBeInTheDocument();
    expect(within(rows[1]).getByText("13 of 14 (93%)")).toBeInTheDocument();
    expect(within(rows[1]).getByText("40m")).toBeInTheDocument();
    expect(within(rows[1]).getByText("31")).toBeInTheDocument();
    expect(within(rows[2]).getByRole("rowheader", { name: "Civil Engineering Guide" })).toBeInTheDocument();
    expect(within(rows[2]).getByText("9")).toBeInTheDocument();
    expect(screen.queryByText("All documents")).not.toBeInTheDocument();
    expect(within(rows[2]).getByText("boss@example.com")).toBeInTheDocument();
    expect(within(rows[2]).getByText("0 of 0 (n/a)")).toBeInTheDocument();
  });
  it("asks for the selected date range", async () => {
    const user = userEvent.setup(); render(<AnalyticsPage />);
    await user.selectOptions(screen.getByLabelText(/Date Range/), "7");
    expect(hook.result).toHaveBeenLastCalledWith({ days: 7 });
    expect(screen.getByText("34")).toBeInTheDocument();
    expect(screen.getByText("91%")).toBeInTheDocument();
    expect(screen.getByText("45m")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your Analytics" })).toBeInTheDocument();
    expect(screen.queryByText("Admin View")).not.toBeInTheDocument();
    expect(screen.getByText("27 Oct to 2 Nov 2026")).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Common Topics" })).getByText("No topics recorded in this period yet.")).toBeInTheDocument();
    expect(screen.getByText("No typed questions in this period yet.")).toBeInTheDocument();
    expect(screen.getByText("No interview answers in this period yet.")).toBeInTheDocument();
  });
  it("shows n/a and empty panels when there is no usage", async () => {
    hook.result.mockReturnValue({ ...loaded({ days: 30 }), data: { ...summary(30), conversations: 0, requests: 0, answered: 0, answered_rate: null, usage_ms: 0, used_personas: 0, persona_users: [], topics: [] } });
    render(<AnalyticsPage />);
    expect(screen.getByText("n/a")).toBeInTheDocument();
    expect(screen.getByText("No chats in this period. Try a longer date range.")).toBeInTheDocument();
    await userEvent.click(screen.getByText("Usage Details"));
    expect(within(screen.getByRole("table", { name: "Persona usage by user" })).getByText("No personas used yet.")).toBeInTheDocument();
  });
  it("asks for picked dates and refuses a backwards range", async () => {
    // only Date is faked, so the last 30 days end on 2 Nov like the mocked summary
    vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-11-02T12:00:00Z"));
    const user = userEvent.setup(); render(<AnalyticsPage />);
    await user.selectOptions(screen.getByLabelText(/Date Range/), "custom");
    // it starts from the range just asked for (the last 30 days), so nothing is asked for again yet
    expect(screen.getByLabelText("From")).toHaveValue("2026-10-04");
    expect(screen.getByLabelText("To")).toHaveValue("2026-11-02");
    expect(hook.result).toHaveBeenLastCalledWith({ days: 30 });
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-10-20" } });
    expect(hook.result).toHaveBeenLastCalledWith({ start: "2026-10-20", end: "2026-11-02" });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-10-10" } });
    expect(screen.getByRole("alert")).toHaveTextContent("The start date has to be on or before the end date.");
    expect(hook.result).toHaveBeenLastCalledWith({ start: "2026-10-20", end: "2026-11-02" });
  });
  it("puts Your Analytics in the toolbar row and Organization Analytics on top, never both", async () => {
    const user = userEvent.setup(); render(<AnalyticsPage />);
    // the admin view (30 day summary): the title sits above the toolbar, which has the pill
    const org = screen.getByRole("heading", { level: 1, name: "Organization Analytics" });
    expect(org.closest(".analytics-toolbar")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Your Analytics" })).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText(/Date Range/), "7");
    // a regular user (7 day summary): the title takes the pill's place in the toolbar row
    const own = screen.getByRole("heading", { level: 1, name: "Your Analytics" });
    expect(own.closest(".analytics-toolbar")).not.toBeNull();
    expect(screen.queryByRole("heading", { name: "Organization Analytics" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });
  it("shows an admin the organization view while the first summary loads", () => {
    auth.role = "admin";
    hook.result.mockReturnValue({ data: null, isLoading: true, error: null, reload: vi.fn() });
    render(<AnalyticsPage />);
    expect(screen.getByRole("heading", { name: "Organization Analytics" })).toBeInTheDocument();
    expect(screen.getByText("Admin View")).toBeInTheDocument();
  });
  it("gives an executive their own view, like any regular user", () => {
    auth.role = "executive";
    hook.result.mockImplementation(() => loaded({ days: 7 }));
    render(<AnalyticsPage />);
    expect(screen.getByRole("heading", { name: "Your Analytics" })).toBeInTheDocument();
    expect(screen.queryByText("Admin View")).not.toBeInTheDocument();
  });
  it("keeps Adoption in place for an admin while a new range loads", () => {
    // the hook keeps the last summary while the next one loads, the page just hides its numbers
    hook.result.mockReturnValue({ ...loaded({ days: 30 }), isLoading: true });
    render(<AnalyticsPage />);
    expect(screen.getByRole("heading", { name: "Adoption" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Response Times" })).toBeInTheDocument();
  });
  it("only plays the intro animations for the first load after the page opens", () => {
    vi.useFakeTimers();
    render(<AnalyticsPage />);
    const page = screen.getByRole("main");
    expect(page).toHaveClass("analytics-intro");
    act(() => { vi.advanceTimersByTime(1600); });
    expect(page).not.toHaveClass("analytics-intro");
  });
  it("moves keyboard focus to the page title when Highlights is closed", async () => {
    render(<AnalyticsPage />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Close Highlights" }));
    expect(screen.queryByRole("heading", { name: "Highlights" })).not.toBeInTheDocument();
    expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1, name: "Organization Analytics" }));
  });
  it("goes by the role until the first answer arrives", () => {
    hook.result.mockReturnValue({ data: null, isLoading: true, error: null, reload: vi.fn() });
    render(<AnalyticsPage />);
    expect(screen.getByRole("heading", { name: "Your Analytics" })).toBeInTheDocument();
    expect(screen.queryByText("Admin View")).not.toBeInTheDocument();
  });
  it("shows the error with a retry", async () => {
    const reload = vi.fn();
    hook.result.mockReturnValue({ data: null, isLoading: false, error: "The server returned 500.", reload });
    const user = userEvent.setup(); render(<AnalyticsPage />);
    expect(screen.getByRole("alert")).toHaveTextContent("The server returned 500.");
    expect(screen.getByText("Questions could not be loaded.")).toBeInTheDocument();
    expect(screen.getByText("Interview patterns could not be loaded.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(reload).toHaveBeenCalled();
  });
  it("loads capture records only when expanded", async () => {
    captureApi.mockClear();
    render(<AnalyticsPage />);
    expect(captureApi).not.toHaveBeenCalled();
    await userEvent.click(screen.getByText("Knowledge Capture", { exact: true }));
    expect(await screen.findByText("No knowledge captured in this period.")).toBeInTheDocument();
    expect(captureApi).toHaveBeenCalledWith("/api/analytics/captures?days=30&limit=25");
    expect(screen.queryByRole("button", { name: "Next Captures" })).not.toBeInTheDocument();
  });
  it("adds up each persona across users and flags one that misses too often", () => {
    const row = (persona_id: number, persona: string, conversations: number, requests: number, answered: number) =>
      ({ persona_id, persona, persona_kind: "team" as const, user_id: `u${conversations}`, user: "x", conversations, messages: 0, requests, answered, answered_rate: requests ? answered / requests : null, errors: 1, usage_ms: 0, last_used: "2026-11-02T00:00:00Z" });
    const ranked = rankPersonas([row(1, "Geo", 2, 4, 1), row(1, "Geo", 3, 2, 1), row(2, "Civil", 4, 2, 0)]);
    expect(ranked.map(([id, p]) => [id, p.conversations, p.requests, p.answered, p.errors])).toEqual([[1, 5, 6, 2, 2], [2, 4, 2, 0, 1]]);
    // 2 of 6 answered is under the bar; 0 of 2 isn't enough questions to judge
    expect(needsKnowledge(ranked[0][1])).toBe(true);
    expect(needsKnowledge(ranked[1][1])).toBe(false);
  });
  it("shows each persona's answer rate, the flag, the retained knowledge banner and admin-only adoption", () => {
    const data = summary(30);
    hook.result.mockReturnValue({ ...loaded({ days: 30 }), data: { ...data,
      persona_users: [{ ...data.persona_users[1], persona_kind: "individual", requests: 5, answered: 1, answered_rate: 0.2 }],
      retained: { answers: 4, personas: 1, people: ["John Smith"] } } });
    render(<AnalyticsPage />);
    const personas = screen.getByRole("heading", { name: "Most Used Personas" }).closest("section")!;
    expect(within(personas).getByText("Civil Engineering Guide")).toBeInTheDocument();
    // an individual persona gets the one person icon in front of its name
    expect(within(personas).getByText("Civil Engineering Guide").querySelector(".persona-icon--person")).toBeInTheDocument();
    expect(within(personas).getByText(/20% answered \(1 of 5\)/)).toBeInTheDocument();
    expect(within(personas).getByText("Needs More Knowledge")).toBeInTheDocument();
    expect(screen.getByRole("complementary")).toHaveTextContent("John Smith");
    expect(screen.getByRole("heading", { name: "Adoption" })).toBeInTheDocument();
  });
  it("ends a regular user's page at their questions, keeping the pilot and admin panels for the organization view", async () => {
    const user = userEvent.setup(); render(<AnalyticsPage />);
    // the admin view (30 day summary) has them all
    for (const name of ["Pilot Success Measures", "Conversation Depth", "Response Times", "Persona Review Pipeline", "Adoption"]) {
      expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    }
    expect(screen.getByText("Usage Details")).toBeInTheDocument();
    expect(screen.getByText("Knowledge Capture", { exact: true })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "3D Embedding Map" })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText(/Date Range/), "7");
    for (const name of ["Pilot Success Measures", "Conversation Depth", "Response Times", "Persona Review Pipeline", "Adoption"]) {
      expect(screen.queryByRole("heading", { name })).not.toBeInTheDocument();
    }
    expect(screen.queryByText("Usage Details")).not.toBeInTheDocument();
    expect(screen.queryByText("Knowledge Capture", { exact: true })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "3D Embedding Map" })).not.toBeInTheDocument();
    // their own questions and interviews stay
    expect(screen.getByRole("heading", { name: "Common Questions" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Interview Answer Patterns" })).toBeInTheDocument();
  });
  it("exports the usage details as CSV", async () => {
    csv.download.mockClear();
    render(<AnalyticsPage />);
    await userEvent.click(screen.getByText("Usage Details"));
    await userEvent.click(screen.getByRole("button", { name: "Export CSV" }));
    expect(csv.download).toHaveBeenCalledTimes(1);
    const [filename, rows] = csv.download.mock.calls[0];
    expect(filename).toBe("persona-usage-2026-10-04-to-2026-11-02.csv");
    expect(rows[0]).toEqual(["Persona", "User", "Conversations", "Messages", "Questions", "Answered", "Answer Rate", "Errors", "Time in Chat (Minutes)", "Last Used"]);
    expect(rows[1]).toEqual(["Geotechnical Engineering Guide", "Jane", 12, 31, 14, 13, "93%", 1, 40, "2026-11-02T15:30:00Z"]);
    expect(rows).toHaveLength(3);
  });
});
