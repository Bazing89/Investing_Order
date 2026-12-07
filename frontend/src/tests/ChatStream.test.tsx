import { act, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useChatStream } from "../hooks/useChatStream";
import { MessageList } from "../components/MessageList";
import { ApiError } from "../api/client";

const streamChat = vi.hoisted(() => vi.fn(async () => {}));
vi.mock("../api/client", async (original) => ({ ...await original<typeof import("../api/client")>(), streamChat }));
const getChat = vi.hoisted(() => vi.fn(async () => ({
  id: "saved-chat", title: "Why piles?", model: null, persona_id: 11 as number | null, message_count: 2, usage_ms: 0, created_at: "", updated_at: "",
  messages: [
    { role: "user", content: "Why piles?", status: "complete", message_id: null, model: null, document_ids: [], sources: [], duration_ms: null, usage_ms: null, created_at: "" },
    { role: "assistant", content: "Because clay.", status: "complete", message_id: "m1", model: "gpt-5.5", document_ids: [], sources: [], duration_ms: 900, usage_ms: 900, created_at: "" },
  ],
})));
vi.mock("../api/chats", () => ({ getChat }));
vi.mock("../auth/useAuthenticatedApi", () => ({
  useAuthenticatedOperation: () => (operation: (token: string) => Promise<unknown>) => operation("token"),
}));

afterEach(() => {
  streamChat.mockReset();
  getChat.mockClear();
});

// The conversation id is the 7th argument of streamChat.
const sentIds = () => streamChat.mock.calls.map(call => (call as unknown[])[6]);

it("files the first turn of a project draft and clears the destination for a regular new chat", async () => {
  const { result } = renderHook(() => useChatStream(undefined, 22));
  act(() => result.current.reset("project-a"));
  await act(() => result.current.send("Project question"));
  await act(() => result.current.send("Follow up"));
  act(() => result.current.reset());
  await act(() => result.current.send("Unfiled question"));
  expect(streamChat.mock.calls.map(call => (call as unknown[])[8])).toEqual(["project-a", undefined, undefined]);
  expect(sentPersonas()).toEqual(Array(3).fill(22));
  const [first, second, third] = sentIds();
  expect(first).toEqual(expect.any(String));
  expect(second).toBe(first);
  expect(third).not.toBe(first);
});

// The persona is the 8th argument of streamChat.
const sentPersonas = () => streamChat.mock.calls.map(call => (call as unknown[])[7]);

it("keeps the persona a chat started with until a new chat", async () => {
  const { result, rerender } = renderHook(({ persona }) => useChatStream(undefined, persona),
    { initialProps: { persona: 11 as number | undefined } });
  expect(result.current.personaLocked).toBe(false);
  await act(() => result.current.send("Piles?"));
  expect(result.current.personaLocked).toBe(true);
  expect(result.current.chatPersona).toBe(11);
  // picking another persona mid-chat doesn't change what this chat sends
  rerender({ persona: 22 });
  await act(() => result.current.send("Borings?"));
  act(() => result.current.reset());
  expect(result.current.personaLocked).toBe(false);
  await act(() => result.current.send("Drainage?"));
  expect(sentPersonas()).toEqual([11, 11, 22]);
});

it("keeps a saved chat without a persona on all documents", async () => {
  getChat.mockResolvedValueOnce({ ...await getChat(), persona_id: null });
  getChat.mockClear();
  const { result } = renderHook(() => useChatStream(undefined, 22));
  await act(() => result.current.openChat("saved-chat"));
  await act(() => result.current.send("And the depth?"));
  expect(sentPersonas()).toEqual([undefined]);
});

it("does not broaden a saved persona when the server reports it unavailable", async () => {
  streamChat.mockRejectedValue(new ApiError("Persona is not published", 409));
  const { result } = renderHook(() => useChatStream(undefined, 22));
  await act(() => result.current.openChat("saved-chat"));
  await act(() => result.current.send("Question"));
  expect(result.current.error).toBe("Persona is not published");
  expect(result.current.chatPersona).toBe(11);
  await act(() => result.current.send("Try again"));
  expect(sentPersonas()).toEqual([11, 11]);
});

it("reopens a saved chat and continues the same conversation", async () => {
  const { result } = renderHook(() => useChatStream(undefined, 22));
  await act(() => result.current.openChat("saved-chat"));
  expect(getChat).toHaveBeenCalledWith("token", "saved-chat");
  expect(result.current.messages).toEqual([
    { role: "user", content: "Why piles?", status: "complete" },
    { role: "assistant", content: "Because clay.", status: "complete", messageId: "m1" },
  ]);
  await act(() => result.current.send("And the depth?"));
  expect(sentIds()).toEqual(["saved-chat"]);
  // The saved history is sent along, so the model sees the earlier turns.
  expect((streamChat.mock.calls[0] as unknown[])[1]).toHaveLength(3);
  expect(result.current.chatPersona).toBe(11);
  expect(result.current.personaLocked).toBe(true);
  expect(sentPersonas()).toEqual([11]);
});

it("regenerates a saved reply in place and keeps it on failure", async () => {
  const { result } = renderHook(() => useChatStream());
  await act(() => result.current.openChat("saved-chat"));
  streamChat.mockRejectedValueOnce(new Error("Offline"));
  await act(() => result.current.regenerate(1));
  expect(result.current.messages[1].content).toBe("Because clay.");
  streamChat.mockImplementationOnce(async (...args: unknown[]) => {
    const emit = args[2] as (event: import("../types").StreamEvent) => void;
    expect(args[9]).toBe("m1");
    emit({ type: "metadata", answered: true, message_id: "m2", conversation_id: "saved-chat", sources: [] });
    emit({ type: "token", content: "The borings showed clay." });
    emit({ type: "done" });
  });
  await act(() => result.current.regenerate(1));
  expect(result.current.messages.map(message => message.content)).toEqual(["Why piles?", "The borings showed clay."]);
  expect(result.current.messages[1].messageId).toBe("m2");
  expect(result.current.error).toBeNull();
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: Error) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

it.each(["error", "cancelled"])("keeps an empty %s reply for display but excludes it from requests", async status => {
  const chat = await getChat();
  chat.messages[1] = { ...chat.messages[1], content: "", status };
  getChat.mockResolvedValueOnce(chat);
  const { result } = renderHook(() => useChatStream());
  await act(() => result.current.openChat(chat.id));
  render(<MessageList messages={result.current.messages} />);
  expect(screen.getByText(status === "error" ? "Reply failed." : "Reply cancelled.")).toBeInTheDocument();
  await act(() => result.current.send("Try again"));
  expect((streamChat.mock.calls[0] as unknown[])[1]).toEqual([
    { role: "user", content: "Why piles?", status: "complete" },
    { role: "user", content: "Try again" },
  ]);
});

it.each([false, true])("ignores old chat loads and blocks sending (newer finishes first: %s)", async newerFirst => {
  const chat = await getChat();
  const first = deferred<typeof chat>();
  const second = deferred<typeof chat>();
  getChat.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
  const { result } = renderHook(() => useChatStream());
  let firstLoad!: Promise<void>;
  let secondLoad!: Promise<void>;
  act(() => { firstLoad = result.current.openChat("first"); });
  act(() => { secondLoad = result.current.openChat("second"); });
  expect(result.current.isLoading).toBe(true);
  expect(result.current.messages).toEqual([]);
  await act(() => result.current.send("Too early"));
  expect(streamChat).not.toHaveBeenCalled();
  if (!newerFirst) {
    await act(async () => { first.resolve({ ...chat, id: "first" }); await firstLoad; });
    expect(result.current.isLoading).toBe(true);
    expect(result.current.messages).toEqual([]);
  }
  await act(async () => { second.resolve({ ...chat, id: "second" }); await secondLoad; });
  if (newerFirst) {
    await act(async () => { first.resolve({ ...chat, id: "first" }); await firstLoad; });
  }
  expect(result.current.isLoading).toBe(false);
  await act(() => result.current.send("Continue"));
  expect(sentIds()).toEqual(["second"]);
});

it.each([false, true])("ignores a stale history result after New chat (failure: %s)", async fails => {
  const chat = await getChat();
  const pending = deferred<typeof chat>();
  getChat.mockReturnValueOnce(pending.promise);
  const { result } = renderHook(() => useChatStream());
  let load!: Promise<void>;
  act(() => { load = result.current.openChat(chat.id); });
  act(() => result.current.reset());
  await act(async () => {
    if (fails) pending.reject(new Error("Old load failed"));
    else pending.resolve(chat);
    await load;
  });
  expect(result.current.messages).toEqual([]);
  expect(result.current.error).toBeNull();
  expect(result.current.isLoading).toBe(false);
  await act(() => result.current.send("New question"));
  expect(sentIds()[0]).not.toBe(chat.id);
});

it("ignores old stream events and cleanup after switching chats", async () => {
  const pending = deferred<void>();
  streamChat.mockReturnValueOnce(pending.promise);
  const { result } = renderHook(() => useChatStream());
  let sending!: Promise<void>;
  act(() => { sending = result.current.send("Old question"); });
  const onEvent = (streamChat.mock.calls[0] as unknown[])[2] as (event: unknown) => void;
  await act(() => result.current.openChat("saved-chat"));
  act(() => { onEvent({ type: "token", content: "Stale answer" }); });
  await act(async () => { pending.resolve(); await sending; });
  expect(result.current.messages[1].content).toBe("Because clay.");
  expect(result.current.isStreaming).toBe(false);
});

it("keeps attachments for follow-ups and clears them for a new conversation", async () => {
  const { result } = renderHook(() => useChatStream());
  act(() => result.current.setAttachments([{ id: 42, filename: "Report.pdf" }]));
  await act(() => result.current.send("Summarize"));
  await act(() => result.current.send("What else?"));
  act(() => result.current.reset());
  expect(result.current.attachments).toEqual([]);
  await act(() => result.current.send("New conversation"));
  expect(streamChat.mock.calls.map(call => (call as unknown[])[4])).toEqual([[42], [42], []]);
});

it("restores a saved conversation's attachments without leaking the previous selection", async () => {
  const saved = await getChat();
  getChat.mockResolvedValueOnce({ ...saved, messages: saved.messages.map(message => ({ ...message, document_ids: message.role === "user" ? [51] : [] })) } as Awaited<ReturnType<typeof getChat>>);
  const { result } = renderHook(() => useChatStream());
  act(() => result.current.setAttachments([{ id: 42, filename: "Other.pdf" }]));
  await act(() => result.current.openChat("saved-chat"));
  await act(() => result.current.send("Follow up"));
  expect((streamChat.mock.calls[0] as unknown[])[4]).toEqual([51]);
});
