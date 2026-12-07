import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { AdminPage } from "../pages/AdminPage";

const api = vi.hoisted(() => vi.fn(async (path: string) => {
  if (path.startsWith("/api/admin/")) return { items: [], total: 0 };
  throw new Error("Unexpected request " + path);
}));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "admin", role: "admin" } }) }));
vi.mock("../auth/useAuthenticatedApi", () => ({
  useAuthenticatedApi: () => api,
  useAuthenticatedOperation: () => <T,>(operation: (token: string) => Promise<T>) => operation("admin-token"),
}));

it("uploads ZIPs from Admin and reloads the persona list using the real multipart import client", async () => {
  const fetch = vi.fn(async () => new Response(JSON.stringify([{
    id: 1, filename: "Bob_Persona_Profile.md", title: "Bob profile", status: "uploaded",
    employee: { id: 7, full_name: "Robert Charles Reynolds" },
  }]), { status: 201, headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", fetch);
  try {
    render(<AdminPage />);
    await userEvent.click(screen.getByRole("tab", { name: "Personas" }));
    await screen.findByText("No personas match.");
    expect(screen.queryByRole("button", { name: "Create persona" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Import persona" }));
    const dialog = within(screen.getByRole("dialog", { name: "Import personas" }));
    const file = new File(["portfolio"], "Bob_Reynolds.zip", { type: "application/zip" });
    await userEvent.upload(dialog.getByLabelText("Portfolio ZIPs"), file);
    await userEvent.click(dialog.getByRole("button", { name: "Import personas" }));
    expect(await dialog.findByText("Robert Charles Reynolds")).toBeVisible();
    expect(fetch).toHaveBeenCalledOnce();
    const [url, options] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/api\/documents$/);
    expect(options.method).toBe("POST");
    expect(options.headers).toEqual({ Authorization: "Bearer admin-token" });
    const body = options.body as FormData;
    expect(body.get("import_personas")).toBe("true");
    expect(body.has("employee_id")).toBe(false);
    expect((body.get("files") as File).name).toBe("Bob_Reynolds.zip");
    await waitFor(() => expect(api.mock.calls.filter(([path]) => path === "/api/admin/personas?limit=50&offset=0")).toHaveLength(2));
    await userEvent.click(dialog.getByRole("button", { name: "Done" }));
    expect(screen.queryByRole("dialog", { name: "Import personas" })).not.toBeInTheDocument();
    expect(window.location.hash).not.toContain("interview");
  } finally { vi.unstubAllGlobals(); }
});
