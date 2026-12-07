vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "owner", role: "admin", name: "Olivia Owner" } }) }));
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { MyKnowledgePage } from "../pages/MyKnowledgePage";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";
import { ContributionDocumentsProvider } from "../workspace/ContributionDocuments";
import { useHashRoute } from "../routing/routes";
import type { InterviewRecord } from "../workspace/InterviewState";
import { ApiError } from "../api/client";

const api = vi.hoisted(() => vi.fn());
const run = vi.hoisted(() => <T,>(fn: (token: string) => Promise<T>) => fn("token"));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api, useAuthenticatedOperation: () => run }));
vi.mock("../api/documents", () => ({ listDocuments: vi.fn(async () => []), uploadDocuments: vi.fn(async () => []), deleteDocument: vi.fn() }));

const makeInterview = (id: string): InterviewRecord => ({
  answer_mode: "manual", next_question: null, current_topic: 0, employee_id: 1, updated_at: "2026-11-24", summary: null,
  user_id: "owner", interview_id: id, subject: id, status: "completed", confirmed_at: null, document_id: null,
  topics: ["Handover"], clock_ms: 1000, turns: [{ id: 1, question: "What helped?", answer: id + " answer" }],
  persona_target: "individual", persona_id: null, persona_status: null, persona_error: null,
});
let records: InterviewRecord[];

beforeEach(() => {
  api.mockReset();
  records = [makeInterview("first")];
  window.location.hash = "#/interview?step=review&interview=first";
  api.mockImplementation(async (path: string, options?: { method: string }) => {
    if (path.includes("/api/interviews?")) return { items: records };
    if (path === "/api/interviews/topics") return [{ role: "Director", topics: ["Handover"] }];
    if (path === "/api/interviews/profile") return { full_name: "Olivia Owner", title: "Director of Operations" };
    const record = records.find(item => path === `/api/interviews/${item.interview_id}`);
    if (record && options?.method === "DELETE") { records = records.filter(item => item !== record); return; }
    if (record) return structuredClone(record);
    if (path === "/api/documents/7") return { filename: "transcript.md", status: "ready" };
    throw new Error("Unexpected request " + path);
  });
});

function RoutePage() {
  const route = useHashRoute();
  return <MyKnowledgePage interviewId={route.interviewId} step={route.step} />;
}
function renderFlow() {
  return render(<WorkspaceStateProvider><ContributionDocumentsProvider><RoutePage /></ContributionDocumentsProvider></WorkspaceStateProvider>);
}

it("keeps a confirmed interview's steps and uploads accessible and offers a new interview", async () => {
  records[0].confirmed_at = "2026-11-24";
  window.location.hash = "#/interview?step=interview&interview=first";
  renderFlow();
  await screen.findByRole("button", { name: "View transcript" });
  expect(screen.getByRole("button", { name: "Start a new interview" })).toBeEnabled();
  const steps = within(screen.getByRole("navigation", { name: "Contribution steps" }));
  for (const button of steps.getAllByRole("button")) expect(button).toBeEnabled();
  await userEvent.click(steps.getByRole("button", { name: /Documents/ }));
  expect(await screen.findByLabelText("Upload documents")).toBeEnabled();
  await userEvent.click(steps.getByRole("button", { name: /Preparation/ }));
  await userEvent.click(await screen.findByRole("button", { name: "View transcript" }));
  expect(await screen.findByDisplayValue("first answer")).toHaveAttribute("readonly");
  expect(api.mock.calls.filter(([path]) => path === "/api/interviews/first")).toHaveLength(1);
});

it("starts a new interview once the earlier ones are confirmed, and still opens them", async () => {
  records[0].confirmed_at = "2026-11-24";
  window.location.hash = "#/interview?step=interview&interview=first";
  renderFlow();
  await userEvent.click(await screen.findByRole("button", { name: "Start a new interview" }));
  // no id and nothing unfinished: a fresh setup instead of jumping back to the old interview
  expect(await screen.findByRole("button", { name: "Begin preparation" })).toBeEnabled();
  expect(window.location.hash).toBe("#/interview?step=preparation");
  const picker = screen.getByLabelText("Saved interviews");
  expect(picker).toHaveValue("");
  expect(within(picker).getByRole("option", { name: "New interview" })).toBeInTheDocument();
  await userEvent.selectOptions(picker, "first");
  expect(window.location.hash).toBe("#/interview?step=preparation&interview=first");
});

it("resumes an unfinished interview instead of setting up another", async () => {
  // completed but not confirmed: it still needs reviewing, so it opens on review
  window.location.hash = "#/interview";
  renderFlow();
  await waitFor(() => expect(window.location.hash).toBe("#/interview?step=review&interview=first"));
  expect(screen.queryByRole("button", { name: "Start a new interview" })).not.toBeInTheDocument();
});

it("opens older interviews without deleting or mixing their transcripts", async () => {
  records.push(makeInterview("older"));
  renderFlow();
  await screen.findByDisplayValue("first answer");
  await userEvent.selectOptions(screen.getByLabelText("Saved interviews"), "older");
  expect(await screen.findByDisplayValue("older answer")).toBeVisible();
  expect(screen.queryByDisplayValue("first answer")).not.toBeInTheDocument();
  expect(api.mock.calls.some(([, options]) => options?.method === "DELETE")).toBe(false);
});

it("loads history beyond the first page", async () => {
  records = Array.from({ length: 101 }, (_, i) => makeInterview(i === 0 ? "first" : `older-${i}`));
  const fallback = api.getMockImplementation()!;
  api.mockImplementation((path: string, ...args: unknown[]) => {
    if (path.includes("/api/interviews?")) {
      const offset = Number(new URL(path, "http://localhost").searchParams.get("offset") ?? 0);
      return Promise.resolve({ items: records.slice(offset, offset + 100) });
    }
    return fallback(path, ...args);
  });
  renderFlow();
  const selector = await screen.findByLabelText("Saved interviews");
  expect(within(selector).getAllByRole("option")).toHaveLength(101);
  await userEvent.selectOptions(selector, "older-100");
  expect(await screen.findByDisplayValue("older-100 answer")).toBeVisible();
});

it("returns to preparation after deleting the only interview", async () => {
  renderFlow();
  await userEvent.click(await screen.findByRole("button", { name: "Delete interview" }));
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete interview" }));
  expect(await screen.findByRole("button", { name: "Begin preparation" })).toBeEnabled();
  expect(records).toEqual([]);
});

it("preserves local edits across background refreshes and refresh failures", async () => {
  renderFlow();
  const editor = await screen.findByDisplayValue("first answer");
  fireEvent.change(editor, { target: { value: "My unsaved correction" } });
  records[0].turns[0].answer = "Other tab changed it";
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  expect(editor).toHaveValue("My unsaved correction");
  api.mockRejectedValueOnce(new Error("Offline")).mockRejectedValueOnce(new Error("Offline"));
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  expect(screen.getByDisplayValue("My unsaved correction")).toBeVisible();
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  expect(screen.getByDisplayValue("My unsaved correction")).toBeVisible();
});

it("refreshes external completion and confirmation without permitting another interview", async () => {
  records[0].status = "in_progress";
  records[0].turns = [];
  window.location.hash = "#/interview?step=interview&interview=first";
  renderFlow();
  await screen.findByRole("textbox", { name: "Interview response" });
  records[0] = makeInterview("first");
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  await userEvent.click(await screen.findByRole("button", { name: "View transcript" }));
  const editor = await screen.findByDisplayValue("first answer");
  expect(editor).not.toHaveAttribute("readonly");
  records[0].confirmed_at = "2026-11-24";
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  expect(await screen.findByDisplayValue("first answer")).toHaveAttribute("readonly");
});

it("refreshes history after deletion and selects a remaining interview", async () => {
  records.push(makeInterview("older"));
  renderFlow();
  await userEvent.click(await screen.findByRole("button", { name: "Delete interview" }));
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete interview" }));
  expect(await screen.findByDisplayValue("older answer")).toBeVisible();
  expect(records.map(item => item.interview_id)).toEqual(["older"]);
});

it("does not open setup when the interview lookup fails", async () => {
  window.location.hash = "#/interview?step=interview";
  api.mockRejectedValueOnce(new Error("Offline"));
  renderFlow();
  expect(await screen.findByRole("alert")).toHaveTextContent("Offline");
  expect(screen.queryByRole("button", { name: "Start interview" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Retry" }));
  await screen.findByRole("button", { name: "View transcript" });
});

it("ignores a late response from the previous interview", async () => {
  records.push(makeInterview("older"));
  renderFlow();
  await screen.findByDisplayValue("first answer");
  const fallback = api.getMockImplementation()!;
  let resolve!: (value: InterviewRecord) => void;
  api.mockImplementation((path: string, ...args: unknown[]) => path === "/api/interviews/first"
    ? new Promise(done => { resolve = done; }) : fallback(path, ...args));
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  await userEvent.selectOptions(screen.getByLabelText("Saved interviews"), "older");
  await screen.findByDisplayValue("older answer");
  await act(async () => resolve(makeInterview("first")));
  await waitFor(() => expect(screen.queryByDisplayValue("first answer")).not.toBeInTheDocument());
});

it("clears a deleted transcript after a 404 refresh and returns to preparation", async () => {
  renderFlow();
  await screen.findByDisplayValue("first answer");
  const fallback = api.getMockImplementation()!;
  records = [];
  api.mockImplementation((path: string, ...args: unknown[]) => path === "/api/interviews/first"
    ? Promise.reject(new ApiError("Interview not found", 404)) : fallback(path, ...args));
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  expect(await screen.findByRole("alert")).toHaveTextContent("no longer available");
  expect(screen.queryByDisplayValue("first answer")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Confirm transcript" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete interview" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Choose another interview" }));
  expect(await screen.findByRole("button", { name: "Begin preparation" })).toBeEnabled();
});

it("stays on setup when a profile's interview belongs to another account", async () => {
  records = [];
  window.location.hash = "#/interview?step=interview";
  const fallback = api.getMockImplementation()!;
  api.mockImplementation((path: string, ...args: unknown[]) => path === "/api/interviews"
    ? Promise.reject(new ApiError("Your employee profile already has an interview under another account. Contact an administrator for help.", 409))
    : fallback(path, ...args));
  renderFlow();
  await userEvent.selectOptions(await screen.findByLabelText("Role"), "Director");
  await userEvent.click(screen.getByLabelText("Handover"));
  await userEvent.click(screen.getByRole("button", { name: "Start interview" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("another account");
  expect(window.location.hash).toBe("#/interview?step=interview");
  expect(screen.getByRole("heading", { name: "Olivia Owner, Director of Operations" })).toBeVisible();
});

it("saves typed profile fields when the interview starts, with no per-field save", async () => {
  records = [];
  window.location.hash = "#/interview?step=interview";
  let saved = { full_name: "Olivia Owner", title: null as string | null, discipline: "Civil" as string | null, office: null as string | null };
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: { method?: string; body?: Partial<typeof saved> }) => {
    if (path === "/api/interviews" && options?.method === "POST") return makeInterview("started");
    if (path !== "/api/interviews/profile") return fallback(path, options);
    if (options?.method !== "PUT") return saved;
    if (options.body?.full_name === "Jane Doe") throw new ApiError("An employee named Jane Doe already exists.", 409);
    saved = { ...saved, ...options.body };
    return saved;
  });
  renderFlow();
  // saved values are read-only with a pencil, missing ones are typed straight in
  expect(await screen.findByLabelText("Name")).toHaveValue("Olivia Owner");
  expect(screen.getByLabelText("Name")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("Discipline")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("Job title")).not.toHaveAttribute("readonly");
  expect(screen.queryByRole("button", { name: /^Save/ })).not.toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Role"), "Director");
  await userEvent.click(screen.getByLabelText("Handover"));
  // a job title is needed; the office is optional
  expect(screen.getByRole("button", { name: "Start interview" })).toBeDisabled();
  await userEvent.type(screen.getByLabelText("Job title"), "  Principal ");
  expect(screen.getByRole("heading", { name: "Olivia Owner, Principal" })).toBeVisible();
  expect(api).not.toHaveBeenCalledWith("/api/interviews/profile", expect.objectContaining({ method: "PUT" }));
  // a taken name: the profile save is refused and nothing starts
  await userEvent.click(screen.getByRole("button", { name: "Edit name" }));
  const name = screen.getByLabelText("Name");
  expect(name).not.toHaveAttribute("readonly");
  await userEvent.clear(name);
  await userEvent.type(name, "Jane Doe");
  await userEvent.click(screen.getByRole("button", { name: "Start interview" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("already exists");
  expect(api).not.toHaveBeenCalledWith("/api/interviews", expect.anything());
  // cancelling the edit puts the saved name back; start saves only what changed, then starts
  await userEvent.click(screen.getByRole("button", { name: "Cancel editing name" }));
  expect(name).toHaveValue("Olivia Owner");
  await userEvent.type(screen.getByLabelText("Office"), "Chicago, IL");
  await userEvent.click(screen.getByRole("button", { name: "Start interview" }));
  await waitFor(() => expect(window.location.hash).toBe("#/interview?step=interview&interview=started"));
  expect(api).toHaveBeenCalledWith("/api/interviews/profile", { method: "PUT", body: { title: "Principal", office: "Chicago, IL" } });
  const order = api.mock.calls.map(([path, options]) => `${(options as { method?: string } | undefined)?.method ?? "GET"} ${path}`);
  expect(order.lastIndexOf("PUT /api/interviews/profile")).toBeLessThan(order.lastIndexOf("POST /api/interviews"));
});

it("shows another user's draft read-only and hides owner actions", async () => {
  records[0].user_id = "someone-else";
  renderFlow();
  expect(await screen.findByDisplayValue("first answer")).toHaveAttribute("readonly");
  expect(screen.getByText(/Read-only interview/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Confirm transcript" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete interview" })).not.toBeInTheDocument();
  expect(screen.queryByLabelText("Upload documents")).not.toBeInTheDocument();
});

it("shows another user's in-progress interview without answering or finish controls", async () => {
  records[0].user_id = "someone-else";
  records[0].status = "in_progress";
  records[0].turns = [];
  window.location.hash = "#/interview?step=interview&interview=first";
  renderFlow();
  await screen.findByText("This interview is available for viewing only.");
  expect(screen.queryByRole("textbox", { name: "Interview response" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Finish interview" })).not.toBeInTheDocument();
  records[0].turns = makeInterview("first").turns;
  await act(async () => { window.dispatchEvent(new Event("focus")); });
  expect(screen.getByText("first answer")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Finish interview" })).not.toBeInTheDocument();
});

it("does not let an admin rebuild another user's removed transcript", async () => {
  records[0].user_id = "someone-else";
  records[0].confirmed_at = "2026-11-24";
  window.location.hash = "#/interview?step=processing&interview=first";
  renderFlow();
  await screen.findByText(/Only the owner can rebuild/);
  expect(screen.queryByRole("button", { name: "Rebuild transcript" })).not.toBeInTheDocument();
});

it("lets an admin read indexing failure without offering the owner's retry action", async () => {
  records[0].user_id = "someone-else";
  records[0].confirmed_at = "2026-11-24";
  records[0].document_id = 7;
  const fallback = api.getMockImplementation()!;
  api.mockImplementation((path: string, ...args: unknown[]) => path === "/api/documents/7"
    ? Promise.resolve({ status: "failed", error: "Embedding unavailable" }) : fallback(path, ...args));
  window.location.hash = "#/interview?step=processing&interview=first";
  renderFlow();
  expect(await screen.findByRole("alert")).toHaveTextContent("Embedding unavailable");
  expect(screen.queryByRole("button", { name: "Retry indexing" })).not.toBeInTheDocument();
  expect(api.mock.calls.some(([, options]) => options?.method)).toBe(false);
});
