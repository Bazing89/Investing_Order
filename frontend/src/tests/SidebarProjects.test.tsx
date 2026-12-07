import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { SidebarProjects } from "../components/layout/SidebarProjects";
import { SidebarChatList, chatDragType } from "../components/layout/SidebarChatList";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

const api = vi.hoisted(() => vi.fn());
const list = vi.hoisted(() => vi.fn());
vi.mock("../api/chats", () => ({ listChats: list }));
vi.mock("../auth/useAuthenticatedApi", () => {
  const run = (fn: (token: string) => unknown) => fn("token");
  return { useAuthenticatedApi: () => api, useAuthenticatedOperation: () => run };
});
vi.mock("../workspace/ChatSession", () => ({
  useChatSession: () => ({ isStreaming: false, forgetProject: vi.fn(), clearIfDeleted: () => false }),
}));

it("files a dropped chat, keeps it in Recents, and preserves it on project deletion", async () => {
  const user = userEvent.setup();
  const newChat = vi.fn();
  const project = { id: "p1", name: "Handover" };
  let membership: string | null = null;
  api.mockImplementation(async (path, options) => {
    if (!options) return [];
    if (options.method === "POST") return project;
    if (path === "/api/chats/c1/project") { membership = options.body.project_id; return { id: "c1", title: "Field notes", project_id: membership, updated_at: "2026-01-01" }; }
    if (options.method === "DELETE") membership = null;
  });
  list.mockImplementation(async (_token, _before, _limit, folder) => ({
    items: !folder || folder === membership ? [{ id: "c1", title: "Field notes", project_id: membership }] : [],
    next_cursor: null,
  }));
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={newChat} /></WorkspaceStateProvider>);
  await screen.findByText("No projects yet.");
  await user.click(screen.getByRole("button", { name: "Create project" }));
  const dialog = within(screen.getByRole("dialog", { name: "New project" }));
  expect(dialog.getByLabelText("Project name")).toHaveFocus();
  await user.type(dialog.getByLabelText("Project name"), project.name);
  await user.click(dialog.getByRole("button", { name: "Create project" }));
  const folder = await screen.findByRole("button", { name: project.name });
  const store = new Map<string, string>();
  const dataTransfer = {
    types: [chatDragType], setData: (type: string, value: string) => store.set(type, value),
    getData: (type: string) => store.get(type),
  };
  fireEvent.dragStart(screen.getByRole("button", { name: "Field notes" }), { dataTransfer });
  fireEvent.dragOver(folder, { dataTransfer });
  fireEvent.drop(folder, { dataTransfer });
  await waitFor(() => expect(screen.getAllByRole("button", { name: "Field notes" })).toHaveLength(2));
  const actions = screen.getByLabelText("Actions for Handover");
  await user.click(actions);
  await user.click(screen.getByRole("menuitem", { name: "New chat in project" }));
  expect(newChat).toHaveBeenCalledWith(project.id);
  await user.click(actions);
  await user.click(screen.getByRole("menuitem", { name: "Delete project" }));
  await user.click(screen.getByRole("button", { name: "Delete project" }));
  await screen.findByText("No projects yet.");
  expect(screen.getAllByRole("button", { name: "Field notes" })).toHaveLength(1);
});

it("offers project destinations and confirms deletion of a conversation", async () => {
  const user = userEvent.setup();
  const item = { id: "c2", title: "Design notes", project_id: null };
  let deleted = false;
  api.mockImplementation(async (path, options) => {
    if (!options) return [{ id: "p1", name: "Design" }];
    if (path === "/api/chats/c2" && options.method === "DELETE") deleted = true;
  });
  list.mockImplementation(async () => ({ items: deleted ? [] : [item], next_cursor: null }));
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  const actions = await screen.findByRole("button", { name: "Actions for Design notes" });
  await user.click(actions);
  await user.click(screen.getByRole("menuitem", { name: "Move to project" }));
  expect(screen.getByRole("menuitem", { name: "Design" })).toBeEnabled();
  await user.keyboard("{Escape}");
  await user.click(screen.getByRole("menuitem", { name: "Delete" }));
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(deleted).toBe(false);
  await user.click(actions);
  await user.click(screen.getByRole("menuitem", { name: "Delete" }));
  await user.click(screen.getByRole("button", { name: "Delete chat" }));
  await waitFor(() => expect(screen.queryByRole("button", { name: "Design notes" })).toBeNull());
});

it("retries assignment without creating a second project", async () => {
  const user = userEvent.setup();
  const project = { id: "retry-project", name: "Recovery" };
  let attempts = 0;
  api.mockClear();
  api.mockImplementation(async (_path, options) => {
    if (!options) return [];
    if (options.method === "POST") return project;
    if (options.method === "PUT") {
      if (++attempts === 1) throw new Error("Move failed");
      return { id: "retry-chat", title: "Recovery chat", project_id: project.id, updated_at: "2026-01-01" };
    }
  });
  list.mockImplementation(async () => ({ items: [{ id: "retry-chat", title: "Recovery chat", project_id: null }], next_cursor: null }));
  render(<WorkspaceStateProvider><SidebarProjects onNewChat={vi.fn()} /></WorkspaceStateProvider>);
  await user.click(await screen.findByRole("button", { name: "Actions for Recovery chat" }));
  await user.click(screen.getByRole("menuitem", { name: "Move to project" }));
  await user.click(screen.getByRole("menuitem", { name: "New project" }));
  await user.type(screen.getByLabelText("Project name"), "Recovery");
  await user.click(screen.getByRole("button", { name: "Create and move chat" }));
  await user.click(await screen.findByRole("button", { name: "Retry move" }));
  await waitFor(() => expect(screen.queryByRole("button", { name: "Retry move" })).toBeNull());
  expect(api.mock.calls.filter(([, options]) => options?.method === "POST")).toHaveLength(1);
  expect(attempts).toBe(2);
});

it("ignores a delayed folder response after a move", async () => {
  let resolve!: (page: unknown) => void;
  list.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  const item = { id: "race", title: "Moved chat", project_id: "old", updated_at: "2026-01-01", created_at: "", model: null, persona_id: null, usage_ms: 0, message_count: 2 };
  const props = { projects: [], projectId: "old", streaming: false, busy: false, onOpen: vi.fn(), onMove: vi.fn(), onNewProject: vi.fn(), onDelete: vi.fn() };
  const view = render(<SidebarChatList {...props} revision={null} />);
  view.rerender(<SidebarChatList {...props} revision={{ ...item, project_id: "new" }} />);
  await act(async () => resolve({ items: [item], next_cursor: null }));
  expect(screen.queryByRole("button", { name: "Moved chat" })).toBeNull();
});
