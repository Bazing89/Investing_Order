vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "owner", role: "user" } }) }));
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { MyKnowledgePage } from "../pages/MyKnowledgePage";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";
import { ContributionDocumentsProvider } from "../workspace/ContributionDocuments";
import type { InterviewRecord } from "../workspace/InterviewState";

const api = vi.hoisted(() => vi.fn());
const run = vi.hoisted(() => <T,>(fn: (token: string) => Promise<T>) => fn("token"));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api, useAuthenticatedOperation: () => run }));
vi.mock("../api/documents", () => ({ listDocuments: vi.fn(async () => []), uploadDocuments: vi.fn(async () => []), deleteDocument: vi.fn() }));

let record: InterviewRecord;
const persona = {
  id: 5, name: "Jane", kind: "individual", description: null, visibility: "private", published: false, ready: false,
  source_count: 1, indexed_count: 0, contributors: [], can_manage: true, can_review: true, can_share: true, profile: null,
};

beforeEach(() => {
  api.mockReset();
  record = {
    answer_mode: "manual", next_question: null, current_topic: 0, employee_id: 1, updated_at: "2026-11-24", summary: null,
    user_id: "owner", interview_id: "first", subject: "first", status: "completed", confirmed_at: "2026-11-24", document_id: 7,
    topics: ["Handover"], clock_ms: 1000, turns: [{ id: 1, question: "What helped?", answer: "Notes" }],
    persona_target: "individual", persona_id: 5, persona_status: "drafted", persona_error: null,
  };
  window.location.hash = "#/interview?step=sharing&interview=first";
  api.mockImplementation(async (path: string, options?: { method?: string; body?: unknown }) => {
    if (path.includes("/api/interviews?")) return { items: [record] };
    if (path === "/api/interviews/first") return structuredClone(record);
    if (path === "/api/personas/5") return persona;
    if (path === "/api/personas/5/revisions") return [{ number: 1, status: "draft", profile: "## Who this is", updated_at: "x" }];
    if (path === "/api/personas/5/sharing") return { availability: "private", published: false, users: [] };
    if (path.startsWith("/api/users/search")) return [{ user_id: "bob", name: "Bob", email: "bob@example.com" }];
    if (path === "/api/personas/5/make-available" && options?.method === "POST") return { ...persona, published: true };
    throw new Error("Unexpected request " + path);
  });
});

function renderSharing() {
  return render(<WorkspaceStateProvider><ContributionDocumentsProvider>
    <MyKnowledgePage interviewId="first" step="sharing" />
  </ContributionDocumentsProvider></WorkspaceStateProvider>);
}

it("makes the persona available to the colleagues picked", async () => {
  renderSharing();
  // five mocked calls load first, which can pass the default 1s wait when the whole suite runs at once
  const button = await screen.findByRole("button", { name: "Make available" }, { timeout: 4000 });
  // nothing is chosen until the interviewee picks an availability
  expect(button).toBeDisabled();
  await userEvent.click(screen.getByRole("radio", { name: /Named colleagues/ }));
  expect(button).toBeDisabled();
  await userEvent.type(screen.getByLabelText("Search colleagues"), "bo");
  await userEvent.click(await screen.findByRole("button", { name: /Bob/ }));
  expect(button).toBeEnabled();
  await userEvent.click(button);
  expect(await screen.findByText("Jane is available to Bob.")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Return home" }));
  expect(window.location.hash).toBe("#/home");
  expect(api).toHaveBeenCalledWith("/api/personas/5/make-available",
    { method: "POST", body: { availability: "named", user_ids: ["bob"] } });
});

it("waits for the persona to be built before offering sharing", async () => {
  record.persona_status = "building";
  record.persona_id = null;
  renderSharing();
  expect(await screen.findByText(/Building your persona/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Make available" })).not.toBeInTheDocument();
});
