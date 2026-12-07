vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "me", role: "user" } }) }));
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { User } from "../api/auth";
import { AccountMenu } from "../components/layout/AccountMenu";

const api = vi.hoisted(() => vi.fn());
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api }));
vi.mock("../theme/ThemeProvider", () => ({ ThemeSelect: () => null }));

const jane: User = { user_id: "me", email: "jane@example.com", name: "Jane", role: "user", date_created: "2026-11-01T00:00:00Z" };

beforeEach(() => { api.mockReset(); });

async function openLeave() {
  await userEvent.click(screen.getByRole("button", { name: "Account menu" }));
  await userEvent.click(screen.getByRole("button", { name: "Leave the company" }));
  return screen.getByRole("dialog", { name: "Leave the company?" });
}

it("closes your account and signs you out", async () => {
  api.mockResolvedValue(undefined);
  const logout = vi.fn();
  render(<AccountMenu user={jane} onLogout={logout} />);
  await openLeave();
  expect(screen.getByText(/stay under your name/)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Close my account" }));
  expect(api).toHaveBeenCalledWith("/api/users/me/leave", { method: "POST" });
  expect(logout).toHaveBeenCalled();
});

it("cancelling changes nothing", async () => {
  const logout = vi.fn();
  render(<AccountMenu user={jane} onLogout={logout} />);
  await openLeave();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(api).not.toHaveBeenCalled();
  expect(logout).not.toHaveBeenCalled();
});

it("says why when it can't close the account", async () => {
  api.mockRejectedValue(new ApiError("This is the only admin, make someone else an admin first", 409));
  const logout = vi.fn();
  render(<AccountMenu user={jane} onLogout={logout} />);
  await openLeave();
  await userEvent.click(screen.getByRole("button", { name: "Close my account" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("This is the only admin, make someone else an admin first");
  expect(logout).not.toHaveBeenCalled();
});
