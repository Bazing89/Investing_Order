import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { CaptureReport } from "../components/knowledge/CaptureReport";

const api = vi.hoisted(() => vi.fn());
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedApi: () => api }));
const capture = {
  kind: "interview", id: "one", title: "Lessons", user: "Admin uploader",
  employee: "Knowledge subject", status: "completed", confirmed_at: "2026-11-24T12:00:00Z",
  turns: 4, created_at: "2026-11-24T10:00:00Z",
};
beforeEach(() => api.mockReset());

it("shows contributor separately from subject and pages bounded results", async () => {
  api.mockResolvedValueOnce({ items: [capture], next_cursor: "page2", scope: "all" });
  api.mockResolvedValueOnce({ items: [], next_cursor: null, scope: "own" });
  render(<CaptureReport range={{ days: 30 }} />);
  expect(await screen.findByText("Lessons")).toBeInTheDocument();
  expect(screen.getByText("Admin uploader")).toBeInTheDocument();
  expect(screen.getByText("Knowledge subject", { selector: "td" })).toBeInTheDocument();
  expect(screen.getByText("Transcript Confirmed")).toBeInTheDocument();
  await userEvent.setup().click(screen.getByRole("button", { name: "Next Captures" }));
  await waitFor(() => expect(api).toHaveBeenLastCalledWith("/api/analytics/captures?days=30&limit=25&cursor=page2"));
  expect(await screen.findByText("No knowledge captured in this period.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Next Captures" })).toBeDisabled();
});

it("hides the account column for own scope and discards stale range responses", async () => {
  let resolve!: (value: unknown) => void;
  api.mockReturnValueOnce(new Promise(r => { resolve = r; }));
  api.mockResolvedValueOnce({ items: [], next_cursor: null, scope: "own" });
  const { rerender } = render(<CaptureReport key={30} range={{ days: 30 }} />);
  rerender(<CaptureReport key={7} range={{ days: 7 }} />);
  await screen.findByText("No knowledge captured in this period.");
  await act(async () => resolve({ items: [capture], next_cursor: null, scope: "own" }));
  expect(screen.queryByText("Lessons")).not.toBeInTheDocument();
  expect(within(screen.getByRole("table")).queryByRole("columnheader", { name: "Contributing Account" })).not.toBeInTheDocument();
});

it("reports errors and retries the same page", async () => {
  api.mockRejectedValueOnce(new Error("Offline"));
  api.mockResolvedValueOnce({ items: [], next_cursor: null, scope: "own" });
  render(<CaptureReport range={{ days: 7 }} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Offline");
  await userEvent.setup().click(screen.getByRole("button", { name: "Retry Captures" }));
  await screen.findByText("No knowledge captured in this period.");
  expect(api).toHaveBeenLastCalledWith("/api/analytics/captures?days=7&limit=25");
});

it("asks for picked dates", async () => {
  api.mockResolvedValueOnce({ items: [], next_cursor: null, scope: "own" });
  render(<CaptureReport range={{ start: "2026-10-01", end: "2026-10-31" }} />);
  await screen.findByText("No knowledge captured in this period.");
  expect(api).toHaveBeenLastCalledWith("/api/analytics/captures?start=2026-10-01&end=2026-10-31&limit=25");
});
