const auth = vi.hoisted(() => ({
  user: { user_id: "me", role: "admin", name: "Eve", employee_id: 4 as number | null },
}));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => auth }));
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { PersonaDirectoryPage } from "../pages/PersonaDirectoryPage";
import { NewPersonaDialog } from "../components/personas/NewPersonaDialog";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

const reload = vi.hoisted(() => vi.fn());
vi.mock("../hooks/usePersonas", () => ({ usePersonas: () => ({ personas: [], loading: false, error: null, reload }) }));
const api = vi.hoisted(() => vi.fn());
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api }));

const strategy = {
  id: 1, filename: "strategy.pdf", title: "Strategy 2027", project_no: null, confidentiality: "private", status: "ready",
  uploaded_at: "2026-11-02T00:00:00Z", indexed_at: null, uploaded_by: "me", error: null, doc_type: null, doc_date: null,
  employee: { id: 4, full_name: "Eve", discipline: null, title: null },
};
const persona = (canReview: boolean) => ({
  id: 9, name: "Strategy Guide", kind: "individual", description: null, visibility: "private", published: false,
  ready: false, source_count: 1, indexed_count: 0, contributors: [], can_manage: true, can_review: canReview, can_share: true, profile: null,
});

beforeEach(() => {
  auth.user.role = "admin";
  auth.user.employee_id = 4;
  reload.mockReset();
  api.mockReset();
  api.mockImplementation(async (path: string) => {
    if (path === "/api/documents") return [strategy, { ...strategy, id: 2, filename: "memo.pdf", title: "Old memo", confidentiality: "public" }];
    if (path === "/api/personas") return persona(true);
    if (path === "/api/personas/9/sharing") return { availability: "private", published: false, users: [] };
    if (path === "/api/personas/9/make-available") return { ...persona(true), published: true };
    throw new Error("Unexpected request " + path);
  });
});

const dialog = () => render(<NewPersonaDialog onClose={vi.fn()} onCreated={reload} />);

it.each(["user", "executive", "admin"])("keeps persona creation and imports out of the library for %s accounts", role => {
  auth.user.role = role;
  render(<WorkspaceStateProvider><PersonaDirectoryPage /></WorkspaceStateProvider>);
  expect(screen.queryByRole("button", { name: "New persona" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Import personas" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Import persona" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Create persona" })).not.toBeInTheDocument();
});

it("creates a persona of your own knowledge and makes it available", async () => {
  dialog();
  const create = screen.getByRole("button", { name: "Create persona" });
  expect(create).toBeDisabled();
  await userEvent.type(screen.getByRole("textbox", { name: "Name" }), "Strategy Guide");
  await userEvent.type(screen.getByRole("textbox", { name: /Profile/ }), "## Who this is");
  await userEvent.type(screen.getByRole("searchbox", { name: "Search documents" }), "strategy");
  expect(screen.queryByText("Old memo")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("checkbox", { name: /Strategy 2027/ }));
  await userEvent.click(create);

  expect(api).toHaveBeenCalledWith("/api/personas", { method: "POST", body: {
    name: "Strategy Guide", kind: "individual", description: null, contributor_ids: [4], source_ids: [1], profile: "## Who this is",
  } });
  expect(await screen.findByText(/Saved as a private draft/)).toBeVisible();
  expect(reload).toHaveBeenCalled();
  // nothing is preselected the first time it's made available
  await userEvent.click(await screen.findByRole("radio", { name: /Everyone in this application/ }));
  await userEvent.click(screen.getByRole("button", { name: "Make available" }));
  expect(await screen.findByText("Now available to everyone in this application.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/personas/9/make-available", { method: "POST", body: { availability: "everyone" } });
});

it("leaves a persona of nobody for an admin to sign off", async () => {
  auth.user.employee_id = null;
  const fallback = api.getMockImplementation()!;
  api.mockImplementation(async (path: string, options?: unknown) => path === "/api/personas" ? persona(false) : fallback(path, options));
  dialog();
  // no employee profile yet, so there's nothing of their own to build it from
  expect(screen.queryByRole("checkbox", { name: /Built from my own knowledge/ })).not.toBeInTheDocument();
  await userEvent.type(screen.getByRole("textbox", { name: "Name" }), "Sector Guide");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "Type" }), "team");
  await userEvent.type(screen.getByRole("textbox", { name: /Profile/ }), "Sector notes");
  await userEvent.click(screen.getByRole("button", { name: "Create persona" }));

  expect(await screen.findByText(/an admin signs it off before it can go live/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Make available" })).not.toBeInTheDocument();
  await waitFor(() => expect(api).toHaveBeenCalledWith("/api/personas", expect.objectContaining({
    body: expect.objectContaining({ kind: "team", contributor_ids: [] }),
  })));
});
