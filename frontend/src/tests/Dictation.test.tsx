vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "owner" } }) }));
import { ChatSidebar } from "../components/layout/ChatSidebar";
import { ChatPage } from "../pages/ChatPage";
import { ChatSessionProvider } from "../workspace/ChatSession";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { InterviewStateProvider } from "../workspace/InterviewState";
import { InterviewPage } from "../pages/InterviewPage";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

vi.mock("../api/chats", () => ({
  listChats: async () => ({ items: [{ id: "b", title: "Saved chat B" }] }),
  getChat: async () => ({ id: "b", messages: [{ role: "user", content: "Earlier question in B", status: "complete" }] }),
}));
vi.mock("../auth/useAuthenticatedApi", () => {
  const run = (operation: (token: string) => Promise<unknown>) => operation("token");
  const api = async (path: string) => path === "/api/projects" ? [] : path === "/api/interviews/draft"
      ? { user_id: "owner", interview_id: "draft", answer_mode: "unstarted", next_question: "What happened?", current_topic: 0, topics: ["What happened?"], turns: [], status: "in_progress" } : { items: [] };
  return { useAuthenticatedOperation: () => run, useAuthenticatedApi: () => api };
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

class Engine {
  static session: Engine;
  stop = vi.fn();
  abort = vi.fn();
  onend!: () => void;
  onresult!: (event: { resultIndex: number; results: { isFinal: boolean; 0: { transcript: string } }[] }) => void;
  start() { Engine.session = this; }
}


it("resumes after a browser disconnect, stops on the second click and appends each final phrase once", async () => {
  vi.stubGlobal("webkitSpeechRecognition", Engine);
  const user = userEvent.setup();
  render(<WorkspaceStateProvider><InterviewStateProvider interviewId="draft"><InterviewPage interviewId="draft" /></InterviewStateProvider></WorkspaceStateProvider>);
  const draft = await screen.findByRole("textbox", { name: "Interview response" });
  await user.click(screen.getByRole("button", { name: "Start dictation" }));
  const firstSession = Engine.session;
  act(() => firstSession.onend());
  await waitFor(() => expect(Engine.session).not.toBe(firstSession));
  const session = Engine.session;
  await user.type(draft, "Project");
  await user.click(screen.getByRole("button", { name: "Stop dictation" }));
  expect(session.stop).toHaveBeenCalledOnce();
  const event = { resultIndex: 0, results: [{ isFinal: true, 0: { transcript: "handover" } }] };
  act(() => {
    session.onresult(event);
    session.onresult(event);
    session.onend();
    session.onresult({ resultIndex: 1, results: [...event.results, ...event.results] });
  });
  expect(draft).toHaveValue("Project handover");
  expect(screen.getByRole("button", { name: "Start dictation" })).toBeEnabled();
});

it("clears a dictated draft on saved-chat selection and ignores late recognition results", async () => {
  vi.stubGlobal("webkitSpeechRecognition", Engine);
  const user = userEvent.setup();
  render(<WorkspaceStateProvider><ChatSessionProvider>
    <ChatSidebar /><ChatPage />
  </ChatSessionProvider></WorkspaceStateProvider>);
  await user.click(screen.getByRole("button", { name: "Start dictation" }));
  const session = Engine.session;
  const phrase = { isFinal: true, 0: { transcript: "Project detail from A" } };
  act(() => session.onresult({ resultIndex: 0, results: [phrase] }));
  expect(screen.getByRole("textbox", { name: "Message" })).toHaveValue("Project detail from A");

  await user.click(await screen.findByRole("button", { name: "Saved chat B" }));
  await screen.findByText("Earlier question in B");
  expect(session.abort).toHaveBeenCalledOnce();
  const draft = screen.getByRole("textbox", { name: "Message" });
  const send = screen.getByRole("button", { name: "Send" });
  expect(draft).toHaveValue("");
  expect(send).toBeDisabled();

  act(() => session.onresult({ resultIndex: 1, results: [phrase, { isFinal: true, 0: { transcript: "Late detail" } }] }));
  expect(draft).toHaveValue("");
  expect(send).toBeDisabled();
});

