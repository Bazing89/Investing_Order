import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { ImportPersonasDialog } from "../components/personas/ImportPersonasDialog";
import { PersonaDetailsDialog } from "../components/personas/PersonaDetailsDialog";
import type { DocumentRecord } from "../types";

const api = vi.hoisted(() => vi.fn());

vi.mock("../auth/useAuthenticatedApi", () => ({
  useAuthenticatedOperation: () => <T,>(operation: (token: string) => Promise<T>) => operation("admin-token"),
  useAuthenticatedApi: () => api,
}));
vi.mock("../api/documents", () => ({ uploadDocuments: vi.fn() }));
import { uploadDocuments } from "../api/documents";

beforeEach(() => { vi.mocked(uploadDocuments).mockReset(); api.mockReset(); });

const document: DocumentRecord = {
  id: 1, filename: "Bob_Persona_Profile.md", title: "Bob profile", project_no: null,
  confidentiality: "private", status: "uploaded", uploaded_at: "2026-11-30T12:00:00Z",
  indexed_at: null, uploaded_by: "admin", error: null, doc_type: null, doc_date: null,
  employee: { id: 7, full_name: "Robert Charles Reynolds", discipline: "business development", title: null },
};

it("imports portfolios and explains automatic publishing and document indexing", async () => {
  vi.mocked(uploadDocuments).mockResolvedValue([document, { ...document, id: 2, filename: "email.md" }]);
  const imported = vi.fn();
  render(<ImportPersonasDialog onClose={vi.fn()} onImported={imported} />);
  const button = screen.getByRole("button", { name: "Import personas" });
  expect(button).toBeDisabled();
  const file = new File(["portfolio"], "Bob_Reynolds.zip", { type: "application/zip" });
  await userEvent.upload(screen.getByLabelText("Portfolio ZIPs"), file);
  await userEvent.click(button);
  expect(uploadDocuments).toHaveBeenCalledWith("admin-token", [file], undefined, true);
  expect(await screen.findByRole("status")).toHaveTextContent("2 new documents imported");
  expect(screen.getByRole("status")).toHaveTextContent("Documents are linked automatically");
  expect(screen.getByRole("status")).toHaveTextContent("New personas are published automatically and ready to open in chat");
  expect(screen.getByRole("status")).toHaveTextContent("Access stays private");
  expect(screen.getByText("Robert Charles Reynolds")).toBeVisible();
  expect(screen.getByText("2 documents linked")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Remove Bob_Reynolds.zip" })).not.toBeInTheDocument();
  expect(imported).toHaveBeenCalledOnce();
});

it("keeps the import open when a portfolio is rejected", async () => {
  vi.mocked(uploadDocuments).mockRejectedValue(new Error("Each imported portfolio needs a persona profile with a labelled name"));
  const imported = vi.fn();
  render(<ImportPersonasDialog onClose={vi.fn()} onImported={imported} />);
  await userEvent.upload(screen.getByLabelText("Portfolio ZIPs"), new File(["notes"], "notes.zip", { type: "application/zip" }));
  await userEvent.click(screen.getByRole("button", { name: "Import personas" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("needs a persona profile");
  expect(screen.getByRole("button", { name: "Import personas" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Remove notes.zip" })).toBeEnabled();
  expect(imported).not.toHaveBeenCalled();
});

it("supports adding, removing and clearing ZIPs in the shared upload queue", async () => {
  render(<ImportPersonasDialog onClose={vi.fn()} onImported={vi.fn()} />);
  const input = screen.getByLabelText("Portfolio ZIPs");
  await userEvent.upload(input, new File(["bob"], "Bob.zip", { type: "application/zip" }));
  await userEvent.upload(input, new File(["jane"], "Jane.zip", { type: "application/zip" }));
  expect(screen.getByRole("heading", { name: "Ready to import (2)" })).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Remove Bob.zip" }));
  expect(screen.getByRole("heading", { name: "Ready to import (1)" })).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Clear selection" }));
  expect(screen.getByRole("button", { name: "Import personas" })).toBeDisabled();
  expect(uploadDocuments).not.toHaveBeenCalled();
});

it("accepts dropped ZIPs and blocks unsupported files before sending", async () => {
  render(<ImportPersonasDialog onClose={vi.fn()} onImported={vi.fn()} />);
  fireEvent.drop(screen.getByText("Drag and drop files here."), {
    dataTransfer: { files: [new File(["pdf"], "report.pdf", { type: "application/pdf" })] },
  });
  expect(screen.getByRole("alert")).toHaveTextContent("Choose nonempty ZIP files");
  expect(screen.getByRole("button", { name: "Import personas" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Remove report.pdf" }));
  fireEvent.drop(screen.getByText("Drag and drop files here."), {
    dataTransfer: { files: [new File(["zip"], "Bob.zip", { type: "application/zip" })] },
  });
  expect(screen.getByRole("button", { name: "Import personas" })).toBeEnabled();
  expect(uploadDocuments).not.toHaveBeenCalled();
});

it("handles repeat imports without claiming that new documents were created", async () => {
  vi.mocked(uploadDocuments).mockResolvedValue([]);
  render(<ImportPersonasDialog onClose={vi.fn()} onImported={vi.fn()} />);
  await userEvent.upload(screen.getByLabelText("Portfolio ZIPs"), new File(["bob"], "Bob.zip", { type: "application/zip" }));
  await userEvent.click(screen.getByRole("button", { name: "Import personas" }));
  expect(await screen.findByRole("status")).toHaveTextContent("No new documents were needed");
  expect(screen.getByRole("button", { name: "Done" })).toBeEnabled();
});

it("lets an admin read a published import and open it in chat", async () => {
  api.mockResolvedValue({ profile: "Bob knows airport capture strategy." });
  const choose = vi.fn();
  render(<PersonaDetailsDialog persona={{
    id: 7, name: "Bob Reynolds", kind: "individual", description: null, visibility: "private",
    published: true, ready: true, source_count: 34, indexed_count: 34, contributors: [],
    can_manage: true, can_review: true, can_share: true,
  }} onClose={vi.fn()} onChoose={choose} />);
  await userEvent.click(await screen.findByText("Published profile"));
  expect(screen.getByText("Bob knows airport capture strategy.")).toBeVisible();
  expect(api).toHaveBeenCalledWith("/api/personas/7");
  expect(screen.getByRole("button", { name: "Manage sharing" })).toBeEnabled();
  await userEvent.click(screen.getByRole("button", { name: "Open in Chat" }));
  expect(choose).toHaveBeenCalledWith(expect.objectContaining({ id: 7, published: true }));
});
