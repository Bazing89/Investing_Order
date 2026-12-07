import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { useChatStream } from "../hooks/useChatStream";
import { MessageList } from "../components/MessageList";
import { describeSource } from "../components/chat/SourceList";
import { citedRanks, linkCitations } from "../components/chat/AnswerBody";
import type { ChatSource, StreamEvent } from "../types";

const streamChat = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({ ...await original<typeof import("../api/client")>(), streamChat }));
const getChat = vi.hoisted(() => vi.fn());
vi.mock("../api/chats", () => ({ getChat }));
const downloadDocument = vi.hoisted(() => vi.fn(async () => {}));
vi.mock("../api/documents", () => ({ downloadDocument }));
vi.mock("../auth/useAuthenticatedApi", () => ({
  useAuthenticatedOperation: () => (operation: (token: string) => Promise<unknown>) => operation("token"),
}));

afterEach(() => {
  streamChat.mockReset();
  getChat.mockReset();
  downloadDocument.mockClear();
});

const email: ChatSource = { rank: 1, score: 0.86, document_id: 9, document_ids: [9], filename: "Email_09.md", section: "What happened" };
const memo: ChatSource = { rank: 2, score: 0.83, document_id: 4, document_ids: [4], filename: "Known_Mistakes.md", section: "1. Del Norte" };
const summary: ChatSource = { rank: 3, score: 0.81, document_id: 9, document_ids: [9, 4], filename: "Summary: Email_09.md, Known_Mistakes.md", section: "Summary, level 1" };

// streamChat(token, history, onEvent, ...): replay these events, like the server would.
function replies(...events: StreamEvent[]) {
  streamChat.mockImplementation(async (_token: string, _history: unknown, onEvent: (event: StreamEvent) => void) => {
    for (const event of events) onEvent(event);
  });
}

const metadata = (answered: boolean, sources: ChatSource[]): StreamEvent =>
  ({ type: "metadata", conversation_id: "c1", message_id: "m1", answered, sources });

it("keeps the sources the server sent on the reply", async () => {
  replies(metadata(true, [email, memo]), { type: "token", content: "Three fill eras." }, { type: "done" });
  const { result } = renderHook(() => useChatStream(undefined, 11));
  await act(() => result.current.send("Why did Del Norte cost $3.2M?"));
  const reply = result.current.messages[1];
  expect(reply.content).toBe("Three fill eras.");
  expect(reply.sources).toEqual([email, memo]);
});

it("shows what a persona chat is searching until its reply starts", async () => {
  let onEvent!: (event: StreamEvent) => void;
  let finish!: () => void;
  streamChat.mockImplementation((_token: string, _history: unknown, handler: (event: StreamEvent) => void) => {
    onEvent = handler;
    return new Promise<void>(resolve => { finish = resolve; });
  });
  const { result } = renderHook(() => useChatStream(undefined, 11));
  let sending!: Promise<void>;
  await act(async () => { sending = result.current.send("How deep are the piles?"); });
  const shown = () => render(<MessageList isStreaming messages={result.current.messages} />);

  act(() => onEvent({ type: "status", message: "Searching: pile depth" }));
  const { unmount } = shown();
  expect(screen.getByText("Searching: pile depth…")).toBeInTheDocument();
  unmount();
  act(() => onEvent({ type: "token", content: "To rock." }));
  shown();
  expect(screen.queryByText(/Searching/)).toBeNull();
  expect(screen.getByText("To rock.")).toBeInTheDocument();
  await act(async () => { finish(); await sending; });
});

it("shows no sources on a refused answer", async () => {
  replies(metadata(false, [email]), { type: "token", content: "I couldn't find anything about that." }, { type: "done" });
  const { result } = renderHook(() => useChatStream(undefined, 11));
  await act(() => result.current.send("What's for lunch?"));
  expect(result.current.messages[1].sources).toBeUndefined();
});

it("keeps saved sources when a chat is reopened and skips incomplete ones", async () => {
  getChat.mockResolvedValue({
    id: "saved", title: "Del Norte", model: null, persona_id: 11, message_count: 2, usage_ms: 0, created_at: "", updated_at: "",
    messages: [
      { role: "user", content: "Why?", status: "complete", message_id: null, model: null, document_ids: [], sources: [], duration_ms: null, usage_ms: null, created_at: "" },
      { role: "assistant", content: "Fill.", status: "complete", message_id: "m1", model: null, document_ids: [9], sources: [email, { rank: 2, section: "no file" }], duration_ms: null, usage_ms: null, created_at: "" },
    ],
  });
  const { result } = renderHook(() => useChatStream(undefined, 11));
  await act(() => result.current.openChat("saved"));
  expect(result.current.messages[1].sources).toEqual([email]);
});

const titles = () => [...document.querySelectorAll(".source-card")].map(card =>
  `${card.querySelector(".source-card__index")?.textContent} ${card.querySelector(".source-card__title")?.textContent}`);

it("lists each rank once, in rank order, and downloads one on click", async () => {
  render(<MessageList messages={[
    { role: "user", content: "Why?" },
    { role: "assistant", content: "Fill [1][2].", sources: [memo, email, email] },
  ]} />);
  expect(titles()).toEqual(["1 Email 09", "2 Known Mistakes"]);
  await userEvent.click(document.querySelector<HTMLButtonElement>("button.source-card")!);
  expect(downloadDocument).toHaveBeenCalledWith("token", 9, "Email_09.md");
});

it("keeps different sections that share a file and heading, so each [n] has its card", () => {
  // two summaries whose first document is the same, and two windows of one long transcript
  const sources: ChatSource[] = [
    { ...summary, rank: 1, document_ids: [3, 5] },
    { ...summary, rank: 2, document_ids: [3, 7] },
    { ...email, rank: 3, section: "Transcript" },
    { ...email, rank: 4, section: "Transcript" },
  ];
  render(<MessageList messages={[{ role: "assistant", content: "A [1] B [2] C [3] D [4]", sources }]} />);
  expect(document.querySelectorAll(".source-card")).toHaveLength(4);
  expect([...document.querySelectorAll(".citation")].map(c => c.textContent)).toEqual(["1", "2", "3", "4"]);
});

it("shows why a download failed", async () => {
  downloadDocument.mockRejectedValueOnce(new Error("Document not found"));
  render(<MessageList messages={[{ role: "assistant", content: "Fill [1].", sources: [email] }]} />);
  await userEvent.click(document.querySelector<HTMLButtonElement>("button.source-card")!);
  expect(await screen.findByRole("alert")).toHaveTextContent("Document not found");
});

it("shows a summary as an overview, not a download", () => {
  render(<MessageList messages={[{ role: "assistant", content: "Fill [3].", sources: [summary] }]} />);
  expect(document.querySelector("button.source-card")).toBeNull();
  const card = screen.getByText("Overview").closest(".source-card");
  expect(card).toHaveAttribute("title", "Summarizes Email_09.md, Known_Mistakes.md");
});

it("shows nothing extra when an answer has no sources", () => {
  render(<MessageList messages={[{ role: "assistant", content: "Hello." }]} />);
  expect(screen.queryByText("Sources")).toBeNull();
});

it("gives sources readable titles", () => {
  const base = { rank: 1, score: 0.9, document_id: 1, section: "" };
  expect(describeSource({ ...base, filename: "Email_09_2022-03-21_del-norte-lessons-learned.md" }))
    .toEqual({ kind: "Email · Mar 2022", title: "Del Norte Lessons Learned", detail: "" });
  expect(describeSource({ ...base, filename: "QA_02_Tacit_Knowledge_and_Decision_Heuristics.md" }).title).toBe("Tacit Knowledge and Decision Heuristics");
  // a dated Q&A file is still titled by its question
  expect(describeSource({ ...base, filename: "QA_2022-05-01_project-handover.md", section: "Q21. What went wrong?" }))
    .toEqual({ kind: "Interview Q&A · May 2022", title: "What went wrong?", detail: "Project Handover" });
  // a Q&A file holds many questions, so its card is titled by the question
  expect(describeSource({ ...base, filename: "QA_04_Mistakes_Exceptions_Advice_and_Org_History.md", section: "Q21. What's your advice on ethics?" }))
    .toEqual({ kind: "Interview Q&A", title: "What's your advice on ethics?", detail: "Mistakes Exceptions Advice and Org History" });
  expect(describeSource({ ...base, filename: "Email_17_2024-07-22_cascade-harbor-go-no-go-for-the-arena.md" }).title).toBe("Cascade Harbor Go No Go for the Arena");
  // date first, no sequence number (Sarah Mitchell's transcripts)
  expect(describeSource({ ...base, filename: "transcript_2023-11-08_norwood_falls_client_remediation_strategy_meeting.md" }))
    .toEqual({ kind: "Meeting · Nov 2023", title: "Norwood Falls Client Remediation Strategy Meeting", detail: "" });
  // a leading number, and a date at the end (Karen Walsh's files)
  expect(describeSource({ ...base, filename: "01_Emails_Staffing_and_Utilization.md" }))
    .toEqual({ kind: "Email", title: "Staffing and Utilization", detail: "" });
  expect(describeSource({ ...base, filename: "03_Succession_Planning_Session_2025-11-18.md" }))
    .toEqual({ kind: "Document · Nov 2025", title: "Succession Planning Session", detail: "" });
  expect(describeSource({ ...base, filename: "the_QA_handbook.md" }).title).toBe("The QA Handbook");
  // an interview card is titled by its question
  const interview = { ...base, filename: "interview-0b7c2c1e-8f4a-4d7e-9a43-1c2b3d4e5f60.md" };
  expect(describeSource({ ...interview, section: "Next topic: Deciding go/no-go on a pursuit." }))
    .toEqual({ kind: "Interview", title: "Deciding go/no-go on a pursuit.", detail: "" });
  expect(describeSource({ ...interview, section: "" }).title).toBe("Interview Transcript");
});

it("starts collapsed and opens and closes with the arrow", async () => {
  render(<MessageList messages={[{ role: "assistant", content: "Fill [1][2].", sources: [email, memo] }]} />);
  const toggle = screen.getByRole("button", { name: /Sources/ });
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(document.querySelector(".answer-sources__grid")).not.toBeVisible();
  expect(toggle).toHaveTextContent("Email 09, Known Mistakes");
  await userEvent.click(toggle);
  expect(toggle).toHaveAttribute("aria-expanded", "true");
  expect(document.querySelector(".answer-sources__grid")).toBeVisible();
  await userEvent.click(toggle);
  expect(document.querySelector(".answer-sources__grid")).not.toBeVisible();
});

it("turns [n] in the answer into a citation for that source, and leaves other brackets alone", async () => {
  render(<MessageList messages={[{ role: "assistant", content: "Fill eras differ [1][2]. See item [7].", sources: [email, memo] }]} />);
  const citations = document.querySelectorAll(".citation");
  expect([...citations].map(c => c.textContent)).toEqual(["1", "2"]);
  expect(citations[1]).toHaveAttribute("aria-label", "Source 2: Known Mistakes");
  expect(screen.getByText(/See item \[7\]\./)).toBeInTheDocument();
  await userEvent.click(citations[1] as HTMLElement);
  expect(screen.getByRole("button", { name: /Sources/ })).toHaveAttribute("aria-expanded", "true");
  expect(screen.getByText("Known Mistakes").closest(".source-card")).toHaveClass("source-card--flash");
});

it("only links citation numbers, not links, reference definitions or code", () => {
  const ranks = new Set([1, 2]);
  expect(linkCitations("A [1] and [2](https://x.test) and [9]", ranks)).toBe("A [1](#source-1) and [2](https://x.test) and [9]");
  expect(linkCitations("[1]: https://x.test", ranks)).toBe("[1]: https://x.test");
  expect(linkCitations("use `arr[1]` then [2]", ranks)).toBe("use `arr[1]` then [2](#source-2)");
  expect(linkCitations("```\nx = arr[1]\n```\nso [1]", ranks)).toBe("```\nx = arr[1]\n```\nso [1](#source-1)");
  expect(linkCitations("~~~\nx = arr[1]\n~~~\n[2]", ranks)).toBe("~~~\nx = arr[1]\n~~~\n[2](#source-2)");
  // a fence still streaming in (not closed yet) hides everything after it
  expect(linkCitations("so [1]\n```py\nx = arr[1]", ranks)).toBe("so [1](#source-1)\n```py\nx = arr[1]");
  // a fence indented inside a list item is still code
  expect(linkCitations("- item\n\n  ```\n  a[1]\n  ```\nok [1]", ranks)).toBe("- item\n\n  ```\n  a[1]\n  ```\nok [1](#source-1)");
  // ``` in the middle of a sentence isn't a fence, so later citations still link
  expect(linkCitations("Wrap it in ``` fences [1] and later [2].", ranks)).toBe("Wrap it in ``` fences [1](#source-1) and later [2](#source-2).");
});

it.each([[[email]], [undefined]])("doesn't load images from a reply (sources: %j)", sources => {
  render(<MessageList messages={[{ role: "assistant", content: "Hi ![x](https://evil.test/p?q=secret)", sources }]} />);
  expect(document.querySelector("img")).toBeNull();
});

it("opens outside links in a new tab and keeps in-app links in this one", () => {
  render(<MessageList messages={[{ role: "assistant", content: "See [docs](https://x.test) or [personas](#/personas)." }]} />);
  expect(screen.getByRole("link", { name: "docs" })).toHaveAttribute("rel", "noopener noreferrer");
  expect(screen.getByRole("link", { name: "docs" })).toHaveAttribute("target", "_blank");
  expect(screen.getByRole("link", { name: "personas" })).not.toHaveAttribute("target");
});

it("shows only the cited sources with their original numbers", async () => {
  const third: ChatSource = { ...memo, rank: 3, document_id: 5, document_ids: [5], filename: "Playbook.md" };
  render(<MessageList messages={[{ role: "assistant", content: "Fill eras differ [2]. Also [3].", sources: [email, memo, third] }]} />);
  const toggle = screen.getByRole("button", { name: /Sources/ });
  expect(toggle.querySelector(".answer-sources__count")).toHaveTextContent("2");
  await userEvent.click(toggle);
  expect(titles()).toEqual(["2 Known Mistakes", "3 Playbook"]);
});

it("hides retrieved sources until the reply contains a matching inline citation", () => {
  const reply = (content: string, streaming: boolean) => <MessageList isStreaming={streaming}
    messages={[{ role: "assistant", content, sources: [email, memo] }]} />;
  const view = render(reply("Hi! How can I help?", false));
  expect(screen.queryByText("Sources")).toBeNull();
  view.rerender(reply("See [7] and [2", true));
  expect(screen.queryByText("Sources")).toBeNull();
  view.rerender(reply("See [7] and [2].", true));
  expect(titles()).toEqual(["2 Known Mistakes"]);
});

it("previews a source's excerpt when its citation is hovered or focused", async () => {
  const quoted = { ...memo, excerpt: "Del Norte used three eras of fill placement." };
  render(<MessageList messages={[{ role: "assistant", content: "Fill eras differ [2].", sources: [email, quoted] }]} />);
  const badge = document.querySelector<HTMLElement>(".citation")!;
  await userEvent.hover(badge);
  const preview = screen.getByRole("tooltip");
  expect(preview).toHaveTextContent("Known Mistakes");
  expect(preview).toHaveTextContent("Del Norte used three eras of fill placement.");
  expect(badge).toHaveAttribute("aria-describedby", preview.id);
  await userEvent.unhover(badge);
  expect(screen.queryByRole("tooltip")).toBeNull();
  badge.focus();
  expect(await screen.findByRole("tooltip")).toBeInTheDocument();
  await userEvent.keyboard("{Escape}");
  expect(screen.queryByRole("tooltip")).toBeNull();
});

it("only counts citations outside code as cited", () => {
  expect([...citedRanks("`arr[1]` and [2]", new Set([1, 2]))]).toEqual([2]);
  expect([...citedRanks("- x\n\n  ```\n  a[1]\n  ```\n[2]", new Set([1, 2]))]).toEqual([2]);
});

it("keeps a focused badge's preview open, and closes it when the page scrolls", async () => {
  render(<MessageList messages={[{ role: "assistant", content: "Fill eras differ [2].", sources: [email, memo] }]} />);
  const badge = document.querySelector<HTMLElement>(".citation")!;
  badge.focus();
  await userEvent.hover(badge);
  await userEvent.unhover(badge);
  expect(screen.getByRole("tooltip")).toBeInTheDocument();
  fireEvent.scroll(window);
  expect(screen.queryByRole("tooltip")).toBeNull();
});

it("fits the preview on a narrow phone", async () => {
  const width = window.innerWidth;
  window.innerWidth = 300;
  try {
    render(<MessageList messages={[{ role: "assistant", content: "Fill eras differ [2].", sources: [email, memo] }]} />);
    await userEvent.hover(document.querySelector<HTMLElement>(".citation")!);
    expect(screen.getByRole("tooltip")).toHaveStyle({ width: "276px", left: "12px" });
  } finally {
    window.innerWidth = width;
  }
});
