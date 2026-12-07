import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { ChatSearch } from "../components/layout/ChatSearch";
import { listChats, type ChatList, type ChatSummary } from "../api/chats";

vi.mock("../api/chats", () => ({ listChats: vi.fn() }));
const run = <T,>(operation: (token: string) => Promise<T>) => operation("token");
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedOperation: () => run }));
const row = (id: string, title: string) => ({ id, title, updated_at: "2026-11-24T12:00:00Z" } as ChatSummary);
beforeEach(() => vi.mocked(listChats).mockReset());

it("searches, paginates, opens by keyboard, and refreshes when reopened", async () => {
  vi.mocked(listChats)
    .mockResolvedValueOnce({ items: [row("1", "Bridge handover")], next_cursor: "next" })
    .mockResolvedValueOnce({ items: [row("2", "Bridge decisions")], next_cursor: null })
    .mockResolvedValueOnce({ items: [row("2", "Renamed bridge")], next_cursor: null });
  const onOpen = vi.fn();
  const user = userEvent.setup();
  render(<ChatSearch visible onOpen={onOpen} />);
  await user.type(screen.getByRole("searchbox"), "bridge");
  await screen.findByRole("button", { name: /Bridge handover/ });
  expect(listChats).toHaveBeenLastCalledWith("token", null, 20, undefined, "bridge");
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await screen.findByRole("button", { name: /Bridge decisions/ });
  expect(listChats).toHaveBeenLastCalledWith("token", "next", 20, undefined, "bridge");
  await user.click(screen.getByRole("searchbox"));
  await user.keyboard("{ArrowDown}{Enter}");
  expect(onOpen).toHaveBeenCalledWith("1");
  expect(screen.queryByRole("button", { name: /Bridge handover/ })).not.toBeInTheDocument();
  await user.click(screen.getByRole("searchbox"));
  await screen.findByRole("button", { name: /Renamed bridge/ });
  await user.keyboard("{ArrowDown}{Escape}");
  expect(screen.getByRole("searchbox")).toHaveFocus();
  expect(screen.queryByRole("button", { name: /Renamed bridge/ })).not.toBeInTheDocument();
});

it("ignores an older response and clears the dropdown with the query", async () => {
  let resolveOld!: (value: ChatList) => void;
  vi.mocked(listChats).mockReturnValueOnce(new Promise(resolve => { resolveOld = resolve; }))
    .mockResolvedValueOnce({ items: [row("2", "Current result")], next_cursor: null });
  render(<ChatSearch visible onOpen={vi.fn()} />);
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "old" } });
  await waitFor(() => expect(listChats).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "new" } });
  await screen.findByRole("button", { name: /Current result/ });
  await act(async () => resolveOld({ items: [row("1", "Stale result")], next_cursor: null }));
  expect(screen.queryByText("Stale result")).not.toBeInTheDocument();
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "" } });
  expect(screen.queryByText("Current result")).not.toBeInTheDocument();
});

it("retries failures and shows an empty result without leaving stale matches", async () => {
  vi.mocked(listChats).mockRejectedValueOnce(new Error("Offline"))
    .mockResolvedValueOnce({ items: [], next_cursor: null });
  const user = userEvent.setup();
  render(<ChatSearch visible onOpen={vi.fn()} />);
  await user.type(screen.getByRole("searchbox"), "missing");
  await user.click(await screen.findByRole("button", { name: "Retry" }));
  expect(await screen.findByText("No matching chats.")).toBeVisible();
});
