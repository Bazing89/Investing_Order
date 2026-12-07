import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ChatPage, SHRINK_AT } from "../pages/ChatPage";

// the page's surroundings are stood in for: an open chat with some messages, or none
const session = vi.hoisted(() => ({ messages: [] as { role: string; content: string }[] }));
vi.mock("../workspace/ChatSession", () => ({
  useChatSession: () => ({ messages: session.messages, isLoading: false, isStreaming: false, error: null, send: vi.fn(), stop: vi.fn() }),
}));
vi.mock("../workspace/WorkspaceState", () => ({
  useWorkspaceState: () => ({ text: "", setText: vi.fn(), draftSession: 0, persona: null }),
}));
vi.mock("../components/personas/PersonaPicker", () => ({ PersonaPicker: () => <div>John Smith</div> }));
vi.mock("../components/chat/PreviewComposer", () => ({ PreviewComposer: () => null }));
vi.mock("../components/MessageList", () => ({ MessageList: () => <p>A long answer</p> }));

afterEach(() => { session.messages = []; window.scrollY = 0; });

const header = () => document.querySelector(".chat-top")!;

function scrollTo(y: number) {
  act(() => {
    window.scrollY = y;
    fireEvent.scroll(window);
  });
}

it("shrinks the header once you scroll down and opens it again at the top, with no button", () => {
  session.messages = [{ role: "user", content: "Why?" }, { role: "assistant", content: "Fill." }];
  render(<ChatPage />);
  expect(screen.queryByRole("button")).toBeNull();
  expect(header()).not.toHaveClass("is-minimized");

  // a nudge isn't enough; scrolling on down shrinks it
  scrollTo(40);
  expect(header()).not.toHaveClass("is-minimized");
  scrollTo(SHRINK_AT + 1);
  expect(header()).toHaveClass("is-minimized");

  // the page shifting up as the header shrinks doesn't open it again; only the top does
  scrollTo(SHRINK_AT - 45);
  expect(header()).toHaveClass("is-minimized");
  scrollTo(0);
  expect(header()).not.toHaveClass("is-minimized");
});

it("always shows the header in full on an empty chat, since there's nothing to scroll", () => {
  render(<ChatPage />);
  scrollTo(SHRINK_AT + 200);
  expect(header()).not.toHaveClass("is-minimized");
});
