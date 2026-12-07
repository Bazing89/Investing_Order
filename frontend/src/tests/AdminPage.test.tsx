const auth = vi.hoisted(() => ({
  user: { user_id: "me", role: "admin", name: "Ada Admin" } as { user_id: string; role: string; name: string },
  refreshUser: vi.fn(),
}));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => auth }));
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { AdminPage } from "../pages/AdminPage";

const api = vi.hoisted(() => vi.fn());
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api }));

const bob = { user_id: "bob", email: "bob@example.com", name: "Bob", role: "user", date_created: "2026-11-01T00:00:00Z", left_at: null as string | null };
const report = {
  id: 7, filename: "report.pdf", title: "Report", project_no: null, confidentiality: "private", status: "ready",
  uploaded_at: "2026-11-02T00:00:00Z", indexed_at: null, uploaded_by: "jane", error: null, doc_type: null, doc_date: null,
  employee: { id: 1, full_name: "Jane", discipline: null, title: null },
  uploader: { user_id: "jane", name: "Jane", email: "jane@example.com" }, grant_count: 0,
};

beforeEach(() => {
  auth.user.role = "admin";
  auth.refreshUser.mockReset();
  api.mockReset();
  api.mockImplementation(async (path: string, options?: { method?: string; body?: { role?: string; user_ids?: string[]; active?: boolean } }) => {
    if (path.startsWith("/api/admin/users?")) return { items: [bob], total: 1 };
    if (path === "/api/admin/users/bob/role") return { ...bob, role: options?.body?.role };
    if (path === "/api/admin/users/bob/account") return { ...bob, left_at: options?.body?.active ? null : "2026-11-29T12:00:00Z" };
    if (path.startsWith("/api/admin/documents?")) return { items: [report], total: 1 };
    if (path === "/api/admin/documents/7/access" && options?.method === "PUT")
      return { document_id: 7, confidentiality: "private", users: [{ ...bob, granted_at: "2026-11-03T00:00:00Z", granted_by: "Ada Admin" }] };
    if (path === "/api/admin/documents/7/access") return { document_id: 7, confidentiality: "private", users: [] };
    if (path === "/api/documents/7") return { ...report, confidentiality: "public" };
    if (path.startsWith("/api/users/search")) return [{ user_id: "bob", name: "Bob", email: "bob@example.com" }];
    if (path === "/api/admin/log") return { items: [
      { id: 2, created_at: "2026-11-03T10:00:00Z", actor: "System", action: "persona.paused", summary: "Paused Jane: some of the people who can see it can't open all of its sources", target_user_id: null, document_id: null, persona_id: 5, details: {} },
      { id: 1, created_at: "2026-11-03T09:00:00Z", actor: "Ada Admin", action: "role.changed", summary: "Changed Bob's role from user to executive", target_user_id: "bob", document_id: null, persona_id: null, details: {} },
    ], next_before: null };
    throw new Error("Unexpected request " + path);
  });
});

it("only opens for admins", () => {
  auth.user.role = "executive";
  render(<AdminPage />);
  expect(screen.getByRole("alert")).toHaveTextContent("Only admins can open this page.");
  expect(api).not.toHaveBeenCalled();
});

it("changes someone's role", async () => {
  render(<AdminPage />);
  const role = await screen.findByRole("combobox", { name: "Role for Bob" });
  await userEvent.selectOptions(role, "executive");
  expect(await screen.findByText("Bob is now an executive.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/admin/users/bob/role", { method: "PUT", body: { role: "executive" } });
  expect(role).toHaveValue("executive");
});

it("marks someone as having left and reopens their account", async () => {
  render(<AdminPage />);
  const row = (await screen.findByRole("rowheader", { name: "Bob" })).closest("tr")!;
  expect(within(row).getByText("Active")).toBeVisible();

  await userEvent.click(within(row).getByRole("button", { name: "Mark as left" }));
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancel" }));
  expect(api).not.toHaveBeenCalledWith("/api/admin/users/bob/account", expect.anything());
  await userEvent.click(within(row).getByRole("button", { name: "Mark as left" }));
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Mark as left" }));
  expect(await screen.findByText("Bob has left the company. Their documents and personas stay.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/admin/users/bob/account", { method: "PUT", body: { active: false } });
  expect(within(row).getByText(/^Left /)).toBeVisible();

  await userEvent.click(within(row).getByRole("button", { name: "Reopen account" }));
  expect(await screen.findByText("Bob can sign in again.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/admin/users/bob/account", { method: "PUT", body: { active: true } });
  expect(within(row).getByText("Active")).toBeVisible();
});

it("doesn't offer to mark yourself as left", async () => {
  const me = { ...bob, user_id: "me", name: "Ada Admin", email: "ada@example.com", role: "admin" };
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: unknown) => path.startsWith("/api/admin/users?") ? { items: [me], total: 1 } : fallback(path, options));
  render(<AdminPage />);
  const row = (await screen.findByRole("rowheader", { name: "Ada Admin" })).closest("tr")!;
  expect(within(row).queryByRole("button", { name: "Mark as left" })).not.toBeInTheDocument();
});

it("reloads who's signed in after stepping down as admin", async () => {
  const me = { ...bob, user_id: "me", name: "Ada Admin", email: "ada@example.com", role: "admin" };
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: { method?: string; body?: { role?: string } }) => {
    if (path.startsWith("/api/admin/users?")) return { items: [me], total: 1 };
    if (path === "/api/admin/users/me/role") return { ...me, role: options?.body?.role };
    return fallback(path, options);
  });
  vi.spyOn(window, "confirm").mockReturnValue(true);
  render(<AdminPage />);
  await userEvent.selectOptions(await screen.findByRole("combobox", { name: "Role for Ada Admin" }), "executive");
  await waitFor(() => expect(auth.refreshUser).toHaveBeenCalled());
  expect(api).toHaveBeenCalledWith("/api/admin/users/me/role", { method: "PUT", body: { role: "executive" } });
});

it("ignores a slow answer for an older search", async () => {
  let release: (page: unknown) => void = () => {};
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: unknown) => {
    if (path.endsWith("&q=a")) return new Promise(resolve => { release = resolve; });
    if (path.endsWith("&q=ab")) return { items: [bob], total: 1 };
    return fallback(path, options);
  });
  render(<AdminPage />);
  const search = screen.getByRole("searchbox", { name: "Search people by name or email" });
  await userEvent.type(search, "a");
  await waitFor(() => expect(api).toHaveBeenCalledWith(expect.stringMatching(/&q=a$/)));
  await userEvent.type(search, "b");
  expect(await screen.findByText("1 people")).toBeVisible();
  release({ items: [], total: 0 });
  await new Promise(resolve => setTimeout(resolve, 0));
  expect(screen.getByText("1 people")).toBeVisible();
  expect(screen.getByRole("combobox", { name: "Role for Bob" })).toBeVisible();
});

it("says when a grant is older than the admin page", async () => {
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: unknown) => {
    if (path === "/api/admin/users/bob/access") return { user: bob, personas: [], documents: [
      { id: 7, title: "Report", filename: "report.pdf", granted_at: null, granted_by: null },
    ] };
    return fallback(path, options);
  });
  render(<AdminPage />);
  await userEvent.click(await screen.findByRole("button", { name: "What's shared" }));
  expect(await screen.findByText("Given before the admin page")).toBeVisible();
});

it("makes a document public and gives someone access to it", async () => {
  render(<AdminPage />);
  await userEvent.click(screen.getByRole("tab", { name: "Documents" }));
  const privacy = await screen.findByRole("combobox", { name: "Privacy of Report" });
  await userEvent.selectOptions(privacy, "public");
  expect(await screen.findByText("Report is now public.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/documents/7", { method: "PATCH", body: { confidentiality: "public" } });

  await userEvent.click(screen.getByRole("button", { name: "Manage access" }));
  const panel = await screen.findByRole("region", { name: "Who can open Report" });
  await userEvent.type(within(panel).getByLabelText("Search colleagues"), "bo");
  await userEvent.click(await within(panel).findByRole("button", { name: /Bob/ }));
  await userEvent.click(within(panel).getByRole("button", { name: "Save access" }));
  expect(await within(panel).findByText("Saved.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/admin/documents/7/access", { method: "PUT", body: { user_ids: ["bob"] } });
  expect(screen.getByRole("row", { name: /Report/ })).toHaveTextContent("1 person");
});

it("grants a persona's audience the sources they can't open", async () => {
  const persona = { id: 5, name: "Jane", kind: "individual", published: true, paused: true, availability: "named", grant_count: 1,
    owner: { user_id: "jane", name: "Jane", email: "jane@example.com" }, contributors: ["Jane"] };
  let fixed = false;
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: { method?: string }) => {
    if (path.startsWith("/api/admin/personas?")) return { items: [{ ...persona, paused: !fixed }], total: 1 };
    if (path === "/api/admin/personas/5/grant-sources" && options?.method === "POST") { fixed = true; return {}; }
    if (path === "/api/admin/personas/5/blockers") return { persona_id: 5, revision: 1, everyone: false,
      documents: fixed ? [] : [{ id: 7, title: "Report", confidentiality: "private", missing: [{ user_id: "bob", name: "Bob", email: "bob@example.com" }] }] };
    if (path === "/api/personas/5/sharing") return { availability: "named", published: true, users: [{ user_id: "bob", name: "Bob", email: "bob@example.com" }] };
    return fallback(path, options);
  });
  render(<AdminPage />);
  await userEvent.click(screen.getByRole("tab", { name: "Personas" }));
  expect(await screen.findByRole("row", { name: /Jane/ })).toHaveTextContent("Paused");
  await userEvent.click(screen.getByRole("button", { name: "Manage" }));
  const missing = await screen.findByRole("region", { name: "Missing source access" });
  expect(await within(missing).findByText("Can't open it: Bob")).toBeVisible();
  await userEvent.click(within(missing).getByRole("button", { name: "Grant all" }));
  expect(await within(missing).findByText(/Everyone who can see it can open every source/)).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/admin/personas/5/grant-sources", { method: "POST" });
  expect(await screen.findByRole("row", { name: /Jane/ })).toHaveTextContent("Published");
});

it("grants what a refused sharing change needs and shares it in one go", async () => {
  const persona = { id: 5, name: "Jane", kind: "individual", published: true, paused: false, availability: "private", grant_count: 0,
    owner: { user_id: "jane", name: "Jane", email: "jane@example.com" }, contributors: ["Jane"] };
  const blockers = { persona_id: 5, revision: 1, everyone: false,
    documents: [{ id: 7, title: "Report", confidentiality: "private", missing: [{ user_id: "bob", name: "Bob", email: "bob@example.com" }] }] };
  let shared = false;
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: { method?: string }) => {
    if (path.startsWith("/api/admin/personas?")) return { items: [{ ...persona, availability: shared ? "named" : "private" }], total: 1 };
    if (path === "/api/admin/personas/5/blockers") return { ...blockers, documents: [] };
    if (path === "/api/personas/5/sharing" && options?.method === "PUT")
      throw new ApiError("The persona uses sources its new audience cannot open.", 409, { message: "The persona uses sources its new audience cannot open.", blockers });
    if (path === "/api/personas/5/sharing") return shared
      ? { availability: "named", published: true, users: [{ user_id: "bob", name: "Bob", email: "bob@example.com" }] }
      : { availability: "private", published: true, users: [] };
    if (path === "/api/admin/personas/5/grant-sources" && options?.method === "POST") { shared = true; return { ...blockers, documents: [] }; }
    return fallback(path, options);
  });
  render(<AdminPage />);
  await userEvent.click(screen.getByRole("tab", { name: "Personas" }));
  await userEvent.click(await screen.findByRole("button", { name: "Manage" }));
  await userEvent.click(await screen.findByRole("radio", { name: /Named colleagues/ }));
  await userEvent.type(screen.getByLabelText("Search colleagues"), "bo");
  await userEvent.click(await screen.findByRole("button", { name: /Bob/ }));
  await userEvent.click(screen.getByRole("button", { name: "Save sharing" }));

  const blocked = await screen.findByRole("region", { name: "Before it can be shared" });
  expect(within(blocked).getByText("Can't open it: Bob")).toBeVisible();
  await userEvent.click(within(blocked).getByRole("button", { name: "Grant these and share" }));

  expect(api).toHaveBeenCalledWith("/api/admin/personas/5/grant-sources", { method: "POST", body: { availability: "named", user_ids: ["bob"] } });
  await waitFor(() => expect(screen.queryByRole("region", { name: "Before it can be shared" })).toBeNull());
  expect(await screen.findByRole("row", { name: /Jane/ })).toHaveTextContent("Named colleagues");
});

it("shows the access log newest first", async () => {
  render(<AdminPage />);
  await userEvent.click(screen.getByRole("tab", { name: "Access log" }));
  const entries = await screen.findAllByRole("listitem");
  expect(entries.map(e => e.textContent)).toEqual([
    expect.stringContaining("Paused Jane"),
    expect.stringContaining("Changed Bob's role from user to executive"),
  ]);
});
