import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { Persona } from "../api/personas";
import { ChatPage } from "../pages/ChatPage";

const getSuggestedQuestions = vi.hoisted(() => vi.fn());
vi.mock("../api/personas", async original => ({ ...await original<typeof import("../api/personas")>(), getSuggestedQuestions }));
const run = vi.hoisted(() => (operation: (token: string) => Promise<unknown>) => operation("token"));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedOperation: () => run }));

// the page's surroundings are stood in for: the picked persona and the chat it sends to
const workspace = vi.hoisted(() => ({ persona: null as Persona | null }));
vi.mock("../workspace/WorkspaceState", () => ({
  useWorkspaceState: () => ({ text: "", setText: vi.fn(), draftSession: 0, persona: workspace.persona }),
}));
const send = vi.hoisted(() => vi.fn());
vi.mock("../workspace/ChatSession", () => ({
  useChatSession: () => ({ messages: [], isLoading: false, isStreaming: false, error: null, send, stop: vi.fn() }),
}));
vi.mock("../components/personas/PersonaPicker", () => ({ PersonaPicker: () => null }));
vi.mock("../components/chat/PreviewComposer", () => ({ PreviewComposer: () => null }));

afterEach(() => { getSuggestedQuestions.mockReset(); send.mockReset(); });

const john = (id: number, published = true): Persona => ({
  id, name: "John Smith", kind: "individual", description: "Geotechnical engineer, venues.", visibility: "public",
  published, ready: true, source_count: 3, indexed_count: 3, contributors: [], can_manage: true, can_review: false, can_share: false,
});

it("offers a published persona's starter questions and asks one on click", async () => {
  workspace.persona = john(10);
  getSuggestedQuestions.mockResolvedValue({ questions: ["What did John learn from Del Norte?"] });
  render(<ChatPage />);

  expect(screen.getByRole("heading", { name: "Ask John Smith" })).toBeInTheDocument();
  expect(screen.getByText("Geotechnical engineer, venues.")).toBeInTheDocument();
  await userEvent.click(await screen.findByRole("button", { name: /What did John learn from Del Norte\?/ }));
  expect(send).toHaveBeenCalledWith("What did John learn from Del Norte?");
});

it("shows the persona prompt, and asks for nothing, for a draft or no persona", () => {
  workspace.persona = john(11, false);
  const { unmount } = render(<ChatPage />);
  expect(screen.getByRole("heading", { name: "Whose experience can help?" })).toBeInTheDocument();
  unmount();

  workspace.persona = null;
  render(<ChatPage />);
  expect(screen.getByRole("heading", { name: "Whose experience can help?" })).toBeInTheDocument();
  expect(getSuggestedQuestions).not.toHaveBeenCalled();
});

it("asks for no starter questions for a paused persona, since it can't answer", () => {
  workspace.persona = { ...john(14), paused: true };
  render(<ChatPage />);
  expect(screen.getByRole("heading", { name: "Whose experience can help?" })).toBeInTheDocument();
  expect(getSuggestedQuestions).not.toHaveBeenCalled();
});

it("labels a role or team persona as shared knowledge, keeping its own name", () => {
  const people = [{ id: 1, full_name: "Ana Ruiz", discipline: null, title: null }, { id: 2, full_name: "Raj Patel", discipline: null, title: null }];
  workspace.persona = { ...john(12), kind: "team", name: "Regional Operations Director", contributors: people };
  getSuggestedQuestions.mockResolvedValue({ questions: [] });
  render(<ChatPage />);
  expect(screen.getByRole("heading", { name: "Ask Regional Operations Director" })).toBeInTheDocument();
  expect(screen.getByText("Shared knowledge · 2 people")).toBeInTheDocument();
});

it("doesn't label one person's persona", () => {
  workspace.persona = john(13);
  getSuggestedQuestions.mockResolvedValue({ questions: [] });
  render(<ChatPage />);
  expect(screen.queryByText(/Shared knowledge/)).toBeNull();
});
