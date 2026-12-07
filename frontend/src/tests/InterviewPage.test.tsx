import { InterviewStatusBar } from "../components/knowledge/InterviewStatusBar";
vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "owner" } }) }));
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { InterviewStateProvider } from "../workspace/InterviewState";
import { InterviewPage } from "../pages/InterviewPage";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

import { ApiError } from "../api/client";

const api = vi.hoisted(() => vi.fn());
vi.mock("../auth/useAuthenticatedApi", () => ({
  useAuthenticatedApi: () => api,
  useAuthenticatedOperation: () => vi.fn(),
}));

beforeEach(() => { api.mockReset(); sessionStorage.clear(); window.location.hash = "#/interview?step=interview&interview=abc"; });

it.each(["manual", "agent"])("resumes a %s interview, preserves a failed answer and completes it", async (mode) => {
  const saved = { subject: "Project knowledge interview", role: "Regional Operations Director", answer_mode: mode, next_question: "What helped?", current_topic: 1, user_id: "owner", interview_id: "abc", status: "in_progress", topics: ["What happened?", "What helped?"],
    turns: [{ question: "What happened?", answer: "A late handover" }] };
  let rejectAnswer!: (reason: Error) => void;
  const responses = vi.fn().mockResolvedValueOnce(saved)
    .mockImplementationOnce(() => new Promise((_, reject) => { rejectAnswer = reject; }))
    .mockResolvedValueOnce({ ...saved, status: mode === "agent" ? "completed" : "in_progress", turns: [...saved.turns, { question: "What helped?", answer: "A checklist" }] })
    .mockResolvedValueOnce({ ...saved, status: "completed" });
  api.mockImplementation((path: string, ...args: unknown[]) => path.startsWith("/api/interviews?") ? Promise.resolve({ items: [saved] }) : responses(path, ...args));
  const user = userEvent.setup();
  render(<WorkspaceStateProvider><InterviewStateProvider interviewId="abc"><InterviewPage interviewId="abc" /></InterviewStateProvider></WorkspaceStateProvider>);
  await screen.findByText("A late handover");
  expect(screen.getByRole("heading", { name: "Regional Operations Director interview" })).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Attach" }));
  expect(window.location.hash).toBe("#/interview?step=documents&interview=abc");
  window.location.hash = "#/interview?step=interview&interview=abc";
  const input = screen.getByRole("textbox", { name: "Interview response" });
  await user.type(input, "A checklist");
  await user.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByText("Thinking…")).toBeVisible();
  expect(screen.getByText("A checklist")).toBeVisible();
  expect(screen.getByText("A late handover")).toBeVisible();
  await act(async () => rejectAnswer(new Error("Unable to save")));
  expect(await screen.findByRole("alert")).toHaveTextContent("Unable to save");
  expect(screen.getByRole("textbox", { name: "Interview response" })).toHaveValue("A checklist");
  await user.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByRole("heading", { name: "Interview complete" })).toBeInTheDocument();
  expect(window.location.hash).toBe("#/interview?step=interview&interview=abc");
  await user.click(screen.getByRole("button", { name: "View transcript" }));
  expect(window.location.hash).toBe("#/interview?step=review&interview=abc");
  expect(api).toHaveBeenCalledWith(`/api/interviews/abc/${mode === "manual" ? "turns" : "answer"}`, { method: "POST", timeoutMs: 120_000,
    body: mode === "manual" ? { question: "What helped?", answer: "A checklist", current_topic: 1 } : { turn: 1, answer: "A checklist", question: "What helped?" } });
  if (mode === "agent") expect(api.mock.calls.some(([path]) => path.endsWith("/complete"))).toBe(false);
});


it("replaces the open question without submitting the answer draft", async () => {
  const saved = { answer_mode: "agent", next_question: "Which project?", current_topic: 0, user_id: "owner",
    interview_id: "abc", status: "in_progress", topics: ["Handover"], turns: [] };
  api.mockImplementation(async (path: string) => path.includes("?") ? { items: [saved] }
    : path.endsWith("/regenerate") ? { ...saved, next_question: "Which handover stands out?" } : saved);
  render(<WorkspaceStateProvider><InterviewStateProvider interviewId="abc"><InterviewPage interviewId="abc" /></InterviewStateProvider></WorkspaceStateProvider>);
  const input = await screen.findByRole("textbox", { name: "Interview response" });
  await userEvent.type(input, "My draft");
  await userEvent.click(screen.getByRole("button", { name: "Regenerate response" }));
  expect(await screen.findByText("Which handover stands out?")).toBeVisible();
  expect(input).toHaveValue("My draft");
  expect(screen.queryByText("Which project?")).toBeNull();
  expect(screen.queryByText(/message regenerated/i)).toBeNull();
});

it("keeps following up on one topic and restores the exact next question and draft after refresh", async () => {
  let record = { user_id: "owner", interview_id: "abc", answer_mode: "agent", status: "in_progress", current_topic: 0,
    next_question: "Which decision?", topics: ["Decisions"], turns: [] as { question: string; answer: string }[] };
  api.mockImplementation(async (path: string, options?: { body: { answer: string } }) => {
    if (path.includes("?")) return { items: [record] };
    if (path.endsWith("/answer")) record = { ...record, next_question: "Why did you decide that?", turns: [{ question: record.next_question, answer: options!.body.answer }] };
    return record;
  });
  const flow = () => <WorkspaceStateProvider userId="owner"><InterviewStateProvider interviewId="abc"><InterviewPage interviewId="abc" /></InterviewStateProvider></WorkspaceStateProvider>;
  const user = userEvent.setup();
  const first = render(flow());
  await user.type(await screen.findByRole("textbox", { name: "Interview response" }), "We declined the bid");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Why did you decide that?");
  expect(screen.getByText(/Topic 1 of 1/)).toBeVisible();
  expect(api.mock.calls.some(([path]) => path.endsWith("/complete"))).toBe(false);
  await user.type(screen.getByRole("textbox", { name: "Interview response" }), "The scope was unclear");
  first.unmount();
  render(flow());
  expect(await screen.findByRole("textbox", { name: "Interview response" })).toHaveValue("The scope was unclear");
  await user.click(screen.getByRole("button", { name: "Finish and review" }));
  expect(screen.getByRole("button", { name: "Submit answer and finish" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Discard draft and finish" })).toBeVisible();
});

it.each([0, 409])("reconciles an uncertain save (%s) without submitting the old answer to the next question", async (status) => {
  let record = { user_id: "owner", interview_id: "abc", answer_mode: "agent", status: "in_progress", current_topic: 0,
    next_question: "Which decision?", topics: ["Decisions"], turns: [] as { question: string; answer: string }[] };
  api.mockImplementation(async (path: string) => {
    if (path.includes("?")) return { items: [record] };
    if (path.endsWith("/answer")) {
      record = { ...record, next_question: "Why?", turns: [{ question: "Which decision?", answer: "A different answer from another tab" }] };
      throw new ApiError("Refresh required", status);
    }
    return record;
  });
  const user = userEvent.setup();
  render(<WorkspaceStateProvider><InterviewStateProvider interviewId="abc"><InterviewPage interviewId="abc" /></InterviewStateProvider></WorkspaceStateProvider>);
  await user.type(await screen.findByRole("textbox", { name: "Interview response" }), "My unsaved answer");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Why?");
  expect(screen.getByText("My unsaved answer")).toBeVisible();
  expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  expect(api.mock.calls.filter(([path]) => path.endsWith("/answer"))).toHaveLength(1);
});


it("ticks while answering, freezes during generation, and resumes from saved time without resetting on polling", () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "performance"] });
  try {
    const props = { clockMs: 10000, updatedAt: "first", intervalLimitMs: 300000, running: true, topicIndex: 1, topicCount: 2, answers: 0 };
    const view = render(<InterviewStatusBar {...props} />);
    act(() => vi.advanceTimersByTime(10000));
    expect(screen.getByRole("timer")).toHaveTextContent("00:20");
    view.rerender(<InterviewStatusBar {...props} running={false} />);
    act(() => vi.advanceTimersByTime(60000));
    expect(screen.getByRole("timer")).toHaveTextContent("00:20");
    const saved = { ...props, clockMs: 20000, updatedAt: "second", answers: 1 };
    view.rerender(<InterviewStatusBar {...saved} />);
    act(() => vi.advanceTimersByTime(5000));
    view.rerender(<InterviewStatusBar {...saved} />);
    act(() => vi.advanceTimersByTime(5000));
    expect(screen.getByRole("timer")).toHaveTextContent("00:30");
    view.unmount();
  } finally { vi.useRealTimers(); }
});

it("restores the server interval on remount and caps it before saving", () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "performance"] });
  try {
    const props = { clockMs: 20000, updatedAt: "2026-11-24T12:00:00Z", serverTime: "2026-11-24T12:02:00Z",
      intervalLimitMs: 300000, running: true, topicIndex: 1, topicCount: 2, answers: 0 };
    const first = render(<InterviewStatusBar {...props} />);
    expect(screen.getByRole("timer")).toHaveTextContent("02:20");
    first.unmount();
    const view = render(<InterviewStatusBar {...props} serverTime="2026-11-24T12:03:00Z" />);
    expect(screen.getByRole("timer")).toHaveTextContent("03:20");
    act(() => vi.advanceTimersByTime(600000));
    expect(screen.getByRole("timer")).toHaveTextContent("05:20");
    view.rerender(<InterviewStatusBar {...props} running={false} />);
    act(() => vi.advanceTimersByTime(60000));
    expect(screen.getByRole("timer")).toHaveTextContent("05:20");
    view.rerender(<InterviewStatusBar {...props} clockMs={320000} updatedAt="2026-11-24T12:14:00Z" serverTime="2026-11-24T12:14:00Z" />);
    expect(screen.getByRole("timer")).toHaveTextContent("05:20");
    view.unmount();
  } finally { vi.useRealTimers(); }
});
