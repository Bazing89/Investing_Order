import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { SidebarProjects } from "../components/layout/SidebarProjects";
import { SidebarChatList } from "../components/layout/SidebarChatList";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";
import type { ChatPersona } from "../api/chats";

const api = vi.hoisted(() => vi.fn());
const list = vi.hoisted(() => vi.fn());
vi.mock("../api/chats", () => ({ listChats: list }));
vi.mock("../auth/useAuthenticatedApi", () => {
  const run = (fn: (token: string) => unknown) => fn("token");
  return { useAuthenticatedApi: () => api, useAuthenticatedOperation: () => run };
});
// whether a reply is streaming, which a test can flip to make the sidebar reload its labels
const session = vi.hoisted(() => ({ isStreaming: false }));
vi.mock("../workspace/ChatSession", () => ({
  useChatSession: () => ({ isStreaming: session.isStreaming, forgetProject: vi.fn(), clearIfDeleted: () => false }),
}));

afterEach(() => { api.mockReset(); list.mockReset(); session.isStreaming = false; });

const chats = [
  { id: "c1", title: "Del Norte fill", project_id: null, persona_id: 1, updated_at: "2026-11-28T10:00:00Z" },
  { id: "c2", title: "Go/no-go gates", project_id: null, persona_id: 2, updated_at: "2026-11-28T09:00:00Z" },
  { id: "c3", title: "Any documents", project_id: null, persona_id: null, updated_at: "2026-11-28T08:00:00Z" },
];

// the server: who the chats are with, and the list narrowed by ?persona=
function serve(personas: ChatPersona[] = [
  { persona_id: 1, name: "John Smith", kind: "individual", chats: 1 },
  { persona_id: 2, name: "Business Development & Strategy", kind: "team", chats: 1 },
  { persona_id: null, name: null, kind: null, chats: 1 },
]) {
  api.mockImplementation(async (path: string) => (path === "/api/chats/personas" ? personas : []));
  list.mockImplementation(async (_token, _before, _limit, _project, _q, persona) => ({
    items: chats.filter(c => persona === undefined || (persona === "none" ? c.persona_id === null : c.persona_id === persona)),
    next_cursor: null,
  }));
}

const recents = () => screen.getAllByRole("button").filter(b => b.classList.contains("recent-chat"));

it("shows who each chat is with under its title, and keeps the title as its name", async () => {
  serve();
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);

  const row = await screen.findByRole("button", { name: "Del Norte fill" });
  expect(await within(row).findByText("John Smith")).toBeInTheDocument();
  expect(row).toHaveAccessibleDescription("John Smith");
  expect(within(screen.getByRole("button", { name: "Any documents" })).getByText("All documents")).toBeInTheDocument();
});

// opens the filter menu and picks the item whose name starts with `label`
async function pick(user: ReturnType<typeof userEvent.setup>, label: RegExp) {
  await user.click(await screen.findByRole("button", { name: "Filter chats by persona" }));
  await user.click(screen.getByRole("menuitem", { name: label }));
}

const chip = () => screen.queryByRole("button", { name: /^Showing chats with/ });

it("narrows Recents to one persona, or to chats with all documents", async () => {
  const user = userEvent.setup();
  serve();
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  await user.click(await screen.findByRole("button", { name: "Filter chats by persona" }));
  // each persona and how many chats; the current choice is marked
  expect(screen.getAllByRole("menuitem").map(i => i.textContent)).toEqual([
    "All personas", "John Smith1", "Business Development & Strategy1", "All documents1",
  ]);
  expect(screen.getByRole("menuitem", { name: "All personas" })).toHaveAttribute("aria-current", "true");
  await user.keyboard("{Escape}");

  await pick(user, /Business Development/);
  await waitFor(() => expect(recents().map(b => b.getAttribute("aria-label"))).toEqual(["Go/no-go gates"]));
  expect(list).toHaveBeenLastCalledWith("token", null, 30, undefined, undefined, 2);
  expect(chip()).toHaveTextContent("Business Development & Strategy");
  expect(screen.getByRole("button", { name: "Filter chats by persona" })).toHaveClass("is-active");

  await pick(user, /^All documents/);
  await waitFor(() => expect(recents().map(b => b.getAttribute("aria-label"))).toEqual(["Any documents"]));
  expect(list).toHaveBeenLastCalledWith("token", null, 30, undefined, undefined, "none");

  // the chip clears the filter
  await user.click(chip()!);
  await waitFor(() => expect(recents()).toHaveLength(3));
  expect(chip()).toBeNull();
});

it("puts an icon before each chat's persona: one person, a team, or the documents icon", async () => {
  serve();
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  // the icon that starts the line under each title
  const icon = (title: string) => screen.getByRole("button", { name: title }).querySelector(".recent-chat__persona > :first-child");
  await waitFor(() => expect(icon("Del Norte fill")).toHaveClass("persona-icon--person"));
  expect(icon("Go/no-go gates")).toHaveClass("persona-icon--people");
  expect(icon("Any documents")).toHaveClass("persona-icon--library");
});

it("has no filter when every chat is with the same persona", async () => {
  serve([{ persona_id: 1, name: "John Smith", kind: "individual", chats: 3 }]);
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  await screen.findByRole("button", { name: "Del Norte fill" });
  await waitFor(() => expect(api).toHaveBeenCalledWith("/api/chats/personas"));
  expect(screen.queryByRole("button", { name: "Filter chats by persona" })).toBeNull();
});

it("still lists chats when the persona names can't load", async () => {
  serve();
  api.mockImplementation(async (path: string) => {
    if (path === "/api/chats/personas") throw new Error("offline");
    return [];
  });
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  const row = await screen.findByRole("button", { name: "Del Norte fill" });
  await waitFor(() => expect(api).toHaveBeenCalledWith("/api/chats/personas"));
  expect(within(row).queryByText("John Smith")).toBeNull();
  expect(screen.queryByRole("button", { name: "Filter chats by persona" })).toBeNull();
});

it("calls a persona you can't see any more an unavailable persona", async () => {
  serve([{ persona_id: 1, name: null, kind: null, chats: 1 }, { persona_id: null, name: null, kind: null, chats: 2 }]);
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  const row = await screen.findByRole("button", { name: "Del Norte fill" });
  expect(await within(row).findByText("Unavailable persona")).toBeInTheDocument();
  // its kind isn't sent either, so there's no icon to guess
  expect(row.querySelector(".persona-icon")).toBeNull();
});

it("forgets a filter whose persona has no chats left, so it can't switch itself back on", async () => {
  const user = userEvent.setup();
  serve();
  const page = () => <WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>;
  const { rerender } = render(page());
  await pick(user, /Business Development/);
  await waitFor(() => expect(recents()).toHaveLength(1));

  // the last chat with persona 2 is gone: after the next reply, the labels reload without it
  serve([{ persona_id: 1, name: "John Smith", kind: "individual", chats: 1 }, { persona_id: null, name: null, kind: null, chats: 1 }]);
  session.isStreaming = true;
  rerender(page());
  session.isStreaming = false;
  rerender(page());
  await waitFor(() => expect(chip()).toBeNull());

  // a new chat with persona 2 brings it back to the menu, but the list stays on everything
  serve();
  session.isStreaming = true;
  rerender(page());
  session.isStreaming = false;
  rerender(page());
  await waitFor(() => expect(recents()).toHaveLength(3));
  expect(chip()).toBeNull();
});

// SidebarChatList on its own: the list Recents shows under a filter
const listProps = { projects: [], revision: null, busy: false, onOpen: vi.fn(), onMove: vi.fn(), onNewProject: vi.fn(), onDelete: vi.fn() };

it("keeps the filter when loading more chats", async () => {
  const user = userEvent.setup();
  list.mockResolvedValueOnce({ items: [chats[1]], next_cursor: "cursor-1" })
    .mockResolvedValueOnce({ items: [{ ...chats[1], id: "c9", title: "Older pursuit" }], next_cursor: null });
  render(<SidebarChatList {...listProps} streaming={false} persona={2} />);
  await user.click(await screen.findByRole("button", { name: "Load more chats" }));
  expect(await screen.findByRole("button", { name: "Older pursuit" })).toBeInTheDocument();
  expect(list).toHaveBeenLastCalledWith("token", "cursor-1", 30, undefined, undefined, 2);
});

it("reloads for a new filter even while a reply is streaming", async () => {
  serve();
  const { rerender } = render(<SidebarChatList {...listProps} streaming={false} />);
  await screen.findByRole("button", { name: "Del Norte fill" });
  rerender(<SidebarChatList {...listProps} streaming persona={2} />);
  await waitFor(() => expect(recents().map(b => b.getAttribute("aria-label"))).toEqual(["Go/no-go gates"]));
  expect(list).toHaveBeenLastCalledWith("token", null, 30, undefined, undefined, 2);
});

it("leaves a finished reply out of a filter it doesn't match", async () => {
  serve();
  const { rerender } = render(<SidebarChatList {...listProps} streaming={false} persona={2} />);
  await waitFor(() => expect(recents()).toHaveLength(1));
  // a reply just finished in John's chat (persona 1): it doesn't belong under persona 2
  rerender(<SidebarChatList {...listProps} streaming={false} persona={2} revision={{ ...chats[0], updated_at: "2026-11-29T00:00:00Z" } as never} />);
  expect(recents().map(b => b.getAttribute("aria-label"))).toEqual(["Go/no-go gates"]);
});

it("gives each list its own label ids, since a filed chat is listed twice", async () => {
  serve();
  const john = new Map([[1, { name: "John Smith", kind: "individual" as const }]]);
  render(<>
    <SidebarChatList {...listProps} streaming={false} />
    <SidebarChatList {...listProps} streaming={false} labels={john} />
    <SidebarChatList {...listProps} streaming={false} labels={john} />
  </>);
  await waitFor(() => expect(document.querySelectorAll(".recent-chat__persona [id]")).toHaveLength(2));
  const ids = [...document.querySelectorAll(".recent-chat__persona [id]")].map(e => e.id);
  expect(new Set(ids).size).toBe(2);
});
