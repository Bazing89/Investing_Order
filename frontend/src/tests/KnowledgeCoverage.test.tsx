import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { KnowledgeCoverage } from "../components/knowledge/KnowledgeCoverage";
import { ContributionDocumentsProvider } from "../workspace/ContributionDocuments";
import type { CoverageState } from "../api/knowledgeAssessment";
import type { DocumentRecord } from "../types";

const { api, run, source } = vi.hoisted(() => ({ api: vi.fn(), run: vi.fn(), source: { documents: [] as DocumentRecord[] } }));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api, useAuthenticatedOperation: () => run }));
vi.mock("../hooks/useDocuments", () => ({ useDocuments: () => ({ documents: source.documents, isLoading: false }) }));
const empty: CoverageState = {
  state: "queued", scope_label: "Documents for Jane", eligible: 1, pending: 0,
  failed: 0, unavailable: 0, result: null, analyzed: 0, message: null,
};
const checked: CoverageState = { ...empty, state: "current", result: {
  overall: "starting_point", preliminary: false, incomplete: false, assessed_at: "2026-11-26T01:00:00Z",
  topics: [{ topic: "Decisions", status: "partial", dimensions: ["example"], evidence: [{
    document_id: 1, section_id: 2, filename: "notes.md", heading: "Decision", page: null,
    quote: "We chose piles after reviewing the soil report.", source_kind: "document",
  }] }],
  suggestions: [{ topic: "Decisions", gap: "The outcome is unclear.", document_type: "Project retrospective", information: "Explain what happened after the decision." }],
} };

const doc = { id: 1, status: "ready", indexed_at: "2026-11-26", error: null,
  employee: { id: 1, full_name: "Jane" } } as DocumentRecord;
const view = () => <ContributionDocumentsProvider><KnowledgeCoverage /></ContributionDocumentsProvider>;

beforeEach(() => { api.mockReset(); source.documents = [doc]; api.mockResolvedValue(empty); });

it("automatically displays progress and results", async () => {
  render(view());
  expect(await screen.findByText(/Your document assessment is queued/)).toBeVisible();
  expect(screen.queryByRole("button", { name: /Check coverage/ })).toBeNull();
  api.mockResolvedValue(checked);
  fireEvent(window, new Event("focus"));
  expect(await screen.findByText("Useful starting point")).toBeVisible();
  expect(screen.getByText("Project retrospective")).toBeVisible();
  await userEvent.click(screen.getByText("View supporting evidence"));
  expect(screen.getByText("We chose piles after reviewing the soil report.")).toBeVisible();
  expect(api.mock.calls.every(([path]) => path === "/api/knowledge-assessments/current")).toBe(true);
});

it("hides outdated results immediately and ignores an old response after another upload", async () => {
  api.mockResolvedValue(checked);
  const rendered = render(view());
  await screen.findByText("Useful starting point");
  let finish!: (value: CoverageState) => void;
  api.mockImplementationOnce(() => new Promise<CoverageState>(resolve => { finish = resolve; }));
  fireEvent(window, new Event("focus"));
  source.documents = [doc, { ...doc, id: 2, status: "uploaded" }];
  api.mockResolvedValue({ ...empty, pending: 1 });
  rendered.rerender(view());
  expect(screen.queryByText("Useful starting point")).toBeNull();
  await act(async () => finish(checked));
  expect(await screen.findByText("1 document still processing.")).toBeVisible();
  expect(screen.queryByText("Useful starting point")).toBeNull();
});

it("reports a worker failure or status outage", async () => {
  api.mockResolvedValue({ ...empty, state: "failed", message: "Review unavailable. You can continue." });
  render(view());
  expect(await screen.findByText("Review unavailable. You can continue.")).toBeVisible();
  api.mockResolvedValue(empty);
  await userEvent.click(screen.getByRole("button", { name: "Retry assessment" }));
  expect(await screen.findByText(/Your document assessment is queued/)).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/knowledge-assessments/retry", {
    method: "POST", body: { contribution: true, combined: false },
  });
  api.mockRejectedValue(new Error("Offline"));
  fireEvent(window, new Event("focus"));
  await waitFor(() => expect(screen.getByText(/Document review is temporarily unavailable/)).toBeVisible());
});


it("shows only progress while the complete assessment is running", async () => {
  api.mockResolvedValue({ ...empty, state: "running" });
  render(view());
  expect(await screen.findByText("Assessing your documents and preparing suggestions.")).toBeVisible();
  expect(screen.queryByText("Useful starting point")).toBeNull();
  expect(screen.queryByText(/Basic check/)).toBeNull();
});


it.each([
  ["enough", "Enough to begin the interview"],
  ["more_information", "More information recommended"],
  ["unable_to_assess", "Unable to assess from these excerpts"],
])("displays the %s readiness verdict with its explanation", async (readiness, label) => {
  api.mockResolvedValue({ ...checked, result: {
    ...checked.result, mode: "ai", readiness,
    readiness_reason: "The excerpts describe a decision, its reasoning, and the result.",
    suggestions: [],
  } });
  render(view());
  expect(await screen.findByRole("heading", { name: label })).toBeVisible();
  expect(screen.getByText("The excerpts describe a decision, its reasoning, and the result.")).toBeVisible();
});


it("shows coverage weaknesses and next steps alongside a positive verdict", async () => {
  api.mockResolvedValue({ ...checked, result: {
    ...checked.result, mode: "ai", readiness: "enough",
    signals: {
      experience: { status: "supported", explanation: "Specific work situations described." },
      reasoning: { status: "supported", explanation: "Tradeoffs explained." },
      outcomes: { status: "partial", explanation: "Long-term outcomes need more detail." },
    },
  } });
  render(view());
  expect(await screen.findByText("Enough to begin the interview")).toBeVisible();
  expect(screen.getByText("Outcomes and lessons")).toBeVisible();
  expect(screen.getByText("Needs more detail")).toBeVisible();
  expect(screen.getByText("Ways to strengthen this further")).toBeVisible();
  expect(screen.getByText("Project retrospective")).toBeVisible();
});


it("renders longer assessment explanations and recommendations in full", async () => {
  const explanation = "The documents describe project constraints and the selected approach, but the excerpts do not explain how competing options were evaluated or what would make the same approach unsuitable elsewhere.";
  const information = "Add a short decision record describing the alternatives considered, the constraints that mattered, and the reasons for selecting the final approach. Include the observed outcome, any unexpected problems, and what you would recommend doing differently on a similar project.";
  api.mockResolvedValue({ ...checked, result: {
    ...checked.result, mode: "ai", readiness: "more_information", readiness_reason: explanation,
    suggestions: [{ topic: "Decision context", gap: explanation, document_type: "Decision record", information }],
  } });
  render(view());
  expect((await screen.findAllByText(explanation))).toHaveLength(2);
  expect(screen.getByText(information)).toBeVisible();
});
