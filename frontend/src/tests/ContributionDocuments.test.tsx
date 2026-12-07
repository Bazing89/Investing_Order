vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "owner" } }) }));
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { ContributionDocumentsProvider } from "../workspace/ContributionDocuments";
import { SupportingDocuments } from "../components/knowledge/SupportingDocuments";
import { StrictMode } from "react";
import { MyKnowledgePage } from "../pages/MyKnowledgePage";
import { deleteDocument, listDocuments, uploadDocuments } from "../api/documents";
vi.mock("../api/documents", () => ({ listDocuments: vi.fn(async () => []), uploadDocuments: vi.fn(), deleteDocument: vi.fn() }));
const { run } = vi.hoisted(() => ({ run: <T,>(fn: (token: string) => Promise<T>) => fn("token") }));
const responses = vi.hoisted(() => vi.fn<(...args: unknown[]) => Promise<unknown>>(async () => ({ items: [] })));
const api = vi.hoisted(() => vi.fn((path: string, ...args: unknown[]) => path.startsWith("/api/knowledge-assessments/") ? Promise.resolve({ state: "queued", eligible: 1, pending: 0, analyzed: 0, failed: 0, unavailable: 0, result: null, message: null }) : path.startsWith("/api/interviews?") ? Promise.resolve({ items: [] }) : responses(path, ...args)));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedOperation: () => run, useAuthenticatedApi: () => api }));
beforeEach(() => { vi.clearAllMocks(); responses.mockReset(); responses.mockResolvedValue({ items: [] }); });
it("keeps pending files between steps, removes before upload, and retains failed uploads", async () => {
  const user = userEvent.setup();
  const view = render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
  await waitFor(() => expect(listDocuments).toHaveBeenCalledWith("token", true));
  await user.upload(screen.getByLabelText("Upload documents"), new File(["notes"], "notes.txt"));
  view.rerender(<ContributionDocumentsProvider><MyKnowledgePage step="review" /></ContributionDocumentsProvider>);
  expect(await screen.findByText("notes.txt")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Remove notes.txt" }));
  expect(screen.queryByText("notes.txt")).not.toBeInTheDocument();
  expect(uploadDocuments).not.toHaveBeenCalled();
  fireEvent.drop(screen.getByText("Bring the context behind your work.").parentElement!, { dataTransfer: { files: [new File(["drop"], "drop.txt")] } });
  vi.mocked(uploadDocuments).mockRejectedValueOnce(new Error("Upload failed"));
  await user.click(screen.getByRole("button", { name: "Upload 1 file" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Upload failed");
  expect(screen.getByText("drop.txt")).toBeInTheDocument();
  vi.mocked(uploadDocuments).mockResolvedValueOnce([]);
  await user.click(screen.getByRole("button", { name: "Upload 1 file" }));
  await waitFor(() => expect(screen.queryByText("drop.txt")).not.toBeInTheDocument());
});

it("loads history only when the document panel opens, including under StrictMode", async () => {
  const view = render(<StrictMode><ContributionDocumentsProvider>Chat</ContributionDocumentsProvider></StrictMode>);
  expect(listDocuments).not.toHaveBeenCalled();
  view.rerender(<StrictMode><ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider></StrictMode>);
  await screen.findByText("No documents uploaded yet.");
  expect(listDocuments).toHaveBeenCalledTimes(1);
  await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
  expect(listDocuments).toHaveBeenCalledTimes(2);
});

it("continues to interview after uploading and permits skipping unsubmitted files", async () => {
  window.location.hash = "#/interview?step=documents";
  render(<ContributionDocumentsProvider><MyKnowledgePage step="documents" /></ContributionDocumentsProvider>);
  const user = userEvent.setup();
  expect(await screen.findByText("Your document assessment is queued.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Continue to interview" })).toBeEnabled();
  await user.upload(screen.getByLabelText("Upload documents"), new File(["notes"], "notes.txt"));
  vi.mocked(uploadDocuments).mockRejectedValueOnce(new Error("Try again"));
  await user.click(screen.getByRole("button", { name: "Upload and continue" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Try again");
  expect(window.location.hash).toBe("#/interview?step=documents");
  await user.click(screen.getByRole("button", { name: "Continue without uploading" }));
  expect(window.location.hash).toBe("#/interview?step=interview");
  expect(uploadDocuments).toHaveBeenCalledTimes(1);
  window.location.hash = "#/interview?step=documents";
  vi.mocked(uploadDocuments).mockResolvedValueOnce([]);
  await user.click(screen.getByRole("button", { name: "Upload and continue" }));
  await waitFor(() => expect(screen.queryByText("notes.txt")).not.toBeInTheDocument());
  expect(window.location.hash).toBe("#/interview?step=interview");
  expect(screen.queryByText("notes.txt")).not.toBeInTheDocument();
});

it("deletes a listed upload only after confirmation", async () => {
  vi.mocked(listDocuments).mockResolvedValueOnce([{
    id: 7, filename: "report.pdf", title: "Report", status: "uploaded", uploaded_by: "user",
    uploaded_at: "2026-11-01", indexed_at: null, confidentiality: "private", error: null,
    doc_date: null, project_no: null, doc_type: null,
    employee: { id: 1, full_name: "Jane", discipline: null, title: null }
  }]);
  render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
  const button = await screen.findByRole("button", { name: "Delete report.pdf" });
  await userEvent.click(button);
  expect(screen.getByRole("dialog", { name: "Delete document?" })).toHaveTextContent("report.pdf");
  await userEvent.keyboard("{Escape}");
  expect(button).toHaveFocus();
  await userEvent.click(button);
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(deleteDocument).not.toHaveBeenCalled();
  await userEvent.click(button);
  await userEvent.click(screen.getByRole("button", { name: "Delete document" }));
  expect(deleteDocument).toHaveBeenCalledWith("token", 7);
  await waitFor(() => expect(screen.queryByText("report.pdf")).not.toBeInTheDocument());
});


it("discards local edits on leaving and confirms only the reviewed answers", async () => {
  const id = "saved-interview";
  const answer = "We checked the revision log before releasing the survey.";
  const detail = { items: [], user_id: "owner", interview_id: id, status: "completed", turns: [
    { id: 8, question: "Which decision mattered?", answer },
  ] };
  responses.mockResolvedValueOnce(detail);
  const review = <ContributionDocumentsProvider><MyKnowledgePage step="review" interviewId={id} /></ContributionDocumentsProvider>;
  const view = render(review);
  fireEvent.change(await screen.findByRole("textbox", { name: "Which decision mattered?" }), { target: { value: "Unsaved" } });
  view.rerender(<div />);
  responses.mockResolvedValueOnce(detail);
  view.rerender(review);
  const editor = await screen.findByRole("textbox", { name: "Which decision mattered?" });
  expect(editor).toHaveValue(answer);
  fireEvent.change(editor, { target: { value: "Corrected answer" } });
  responses.mockRejectedValueOnce(new Error("Connection interrupted"));
  await userEvent.click(screen.getByRole("button", { name: "Confirm transcript" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Connection interrupted");
  expect(editor).toHaveValue("Corrected answer");
  responses.mockResolvedValueOnce({ ...detail, document_id: 7, confirmed_at: "today" });
  await userEvent.click(screen.getByRole("button", { name: "Confirm transcript" }));
  expect(api).toHaveBeenCalledWith("/api/interviews/saved-interview/confirm", {
    method: "POST", body: { answers: [{ id: 8, answer: "Corrected answer" }] },
  });
  expect(window.location.hash).toBe("#/interview?step=processing&interview=saved-interview");
  responses.mockResolvedValueOnce({ items: [], status: "ready" });
  view.rerender(<ContributionDocumentsProvider><MyKnowledgePage step="processing" interviewId={id} /></ContributionDocumentsProvider>);
  expect(await screen.findByText("Transcript ready")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Continue to sharing" }));
  expect(window.location.hash).toBe("#/interview?step=sharing&interview=saved-interview");
});

it("keeps confirmed answers read-only and confirms cascading deletion", async () => {
  responses.mockImplementationOnce(async () => ({
    items: [], user_id: "owner", interview_id: "final", status: "completed", confirmed_at: "today", document_id: 7,
    turns: [{ id: 8, question: "Which decision mattered?", answer: "The field check." }],
  }));
  render(<ContributionDocumentsProvider><MyKnowledgePage step="review" interviewId="final" /></ContributionDocumentsProvider>);
  expect(await screen.findByRole("textbox", { name: "Which decision mattered?" })).toHaveAttribute("readonly");
  expect(screen.getByRole("heading", { name: "Document and interview assessment" })).toBeVisible();
  expect(screen.getByLabelText("Upload documents")).toBeEnabled();
  expect(screen.queryByRole("button", { name: "Confirm transcript" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Delete interview" }));
  const dialog = screen.getByRole("dialog", { name: "Delete interview?" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Delete interview" }));
  expect(api).toHaveBeenCalledWith("/api/interviews/final", { method: "DELETE" });
});

it("rebuilds a transcript that was deleted from documents", async () => {
  const detail = { items: [], user_id: "owner", interview_id: "gone", status: "completed", confirmed_at: "today", document_id: null,
    turns: [{ id: 8, question: "Which decision mattered?", answer: "The field check." }] };
  responses.mockResolvedValueOnce(detail)
    .mockResolvedValueOnce({ ...detail, document_id: 9 })
    .mockResolvedValueOnce({ items: [], status: "ready" });
  render(<ContributionDocumentsProvider><MyKnowledgePage step="processing" interviewId="gone" /></ContributionDocumentsProvider>);
  expect(await screen.findByText("The transcript document was removed.")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Rebuild transcript" }));
  expect(api).toHaveBeenCalledWith("/api/interviews/gone/confirm", {
    method: "POST", body: { answers: [{ id: 8, answer: "The field check." }] },
  });
  expect(await screen.findByText("Transcript ready")).toBeVisible();
  responses.mockImplementation(async () => ({ items: [] }));
});
