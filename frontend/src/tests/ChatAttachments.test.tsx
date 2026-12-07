import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { ChatPage } from "../pages/ChatPage";
import { ChatSessionProvider } from "../workspace/ChatSession";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

const api = vi.hoisted(() => ({ getDocument: vi.fn(), uploadDocuments: vi.fn(), streamChat: vi.fn(async () => {}) }));
vi.mock("../api/documents", () => ({ ...api }));
vi.mock("../api/client", async original => ({ ...await original<typeof import("../api/client")>(), streamChat: api.streamChat }));
vi.mock("../components/personas/PersonaPicker", () => ({ PersonaPicker: () => null }));
vi.mock("../auth/useAuthenticatedApi", () => {
  const run = (operation: (token: string) => Promise<unknown>) => operation("token");
  return { useAuthenticatedOperation: () => run };
});
afterEach(() => { vi.resetAllMocks(); vi.restoreAllMocks(); });
const ready = { id: 42, filename: "Site report.pdf", status: "ready" };
const file = () => new File(["site details"], "Site report.pdf", { type: "application/pdf" });
const mount = () => render(<WorkspaceStateProvider><ChatSessionProvider><ChatPage /></ChatSessionProvider></WorkspaceStateProvider>);

it("opens the native file picker directly without a document dialog", async () => {
  const user = userEvent.setup();
  mount();
  const input = screen.getByLabelText("Attach files");
  const click = vi.spyOn(input, "click");
  await user.click(screen.getByRole("button", { name: "Attach" }));
  expect(click).toHaveBeenCalledOnce();
  expect(input).toHaveAttribute("type", "file");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("automatically uploads files, shows chips inside the composer and sends their document IDs", async () => {
  api.uploadDocuments.mockResolvedValue([ready]);
  const user = userEvent.setup();
  mount();
  const selected = file();
  await user.upload(screen.getByLabelText("Attach files"), selected);
  const list = await screen.findByRole("list", { name: "Attached documents" });
  expect(list.closest(".composer")).not.toBeNull();
  expect(list).toHaveTextContent("Site report.pdf");
  await waitFor(() => expect(list).toHaveTextContent("Ready"));
  expect(api.uploadDocuments).toHaveBeenCalledWith("token", [selected]);
  await user.type(screen.getByRole("textbox", { name: "Message" }), "Summarize this report");
  await user.click(screen.getByRole("button", { name: /Send/ }));
  await waitFor(() => expect(api.streamChat).toHaveBeenCalledOnce());
  expect((api.streamChat.mock.calls[0] as unknown[])[4]).toEqual([42]);
  await user.click(screen.getByRole("button", { name: "Remove Site report.pdf" }));
  expect(screen.queryByRole("list", { name: "Attached documents" })).not.toBeInTheDocument();
});

it("keeps typed text and blocks sending until processing finishes", async () => {
  api.uploadDocuments.mockResolvedValue([{ ...ready, status: "processing" }]);
  api.getDocument.mockResolvedValue(ready);
  const user = userEvent.setup();
  mount();
  await user.type(screen.getByRole("textbox", { name: "Message" }), "Summarize");
  await user.upload(screen.getByLabelText("Attach files"), file());
  expect(await screen.findByText("Processing…")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Send/ })).toBeDisabled();
  await user.type(screen.getByRole("textbox", { name: "Message" }), "{Enter}");
  expect(api.streamChat).not.toHaveBeenCalled();
  expect(screen.getByRole("textbox", { name: "Message" })).toHaveValue("Summarize");
  await waitFor(() => expect(screen.getByRole("button", { name: /Send/ })).toBeEnabled(), { timeout: 3500 });
  expect(api.getDocument).toHaveBeenCalledWith("token", 42);
});

it("does not restore an attachment removed while its upload was pending", async () => {
  let finish!: (value: unknown[]) => void;
  api.uploadDocuments.mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const user = userEvent.setup();
  mount();
  await user.upload(screen.getByLabelText("Attach files"), file());
  expect(screen.getByText("Uploading…")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Remove Site report.pdf" }));
  await act(async () => { finish([ready]); });
  expect(screen.queryByRole("list", { name: "Attached documents" })).not.toBeInTheDocument();
  expect(api.getDocument).not.toHaveBeenCalled();
});

it("shows upload failures on the chip and lets the user remove the failed file", async () => {
  api.uploadDocuments.mockRejectedValue(new Error("Upload failed"));
  const user = userEvent.setup();
  mount();
  await user.type(screen.getByRole("textbox", { name: "Message" }), "Question");
  await user.upload(screen.getByLabelText("Attach files"), file());
  expect(await screen.findByText("Upload failed")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Send/ })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Remove Site report.pdf" }));
  expect(screen.getByRole("button", { name: /Send/ })).toBeEnabled();
});


it("accepts PNG screenshots and sends the extracted document with the question", async () => {
  api.uploadDocuments.mockResolvedValue([{ id: 70, filename: "Screenshot.png", status: "ready" }]);
  const user = userEvent.setup();
  mount();
  const image = new File(["png fixture"], "Screenshot.png", { type: "image/png" });
  await user.upload(screen.getByLabelText("Attach files"), image);
  await screen.findByText("PNG · Ready");
  expect(api.uploadDocuments).toHaveBeenCalledWith("token", [image]);
  await user.type(screen.getByRole("textbox", { name: "Message" }), "Read the text in this screenshot");
  await user.click(screen.getByRole("button", { name: /Send/ }));
  await waitFor(() => expect(api.streamChat).toHaveBeenCalledOnce());
  expect((api.streamChat.mock.calls[0] as unknown[])[4]).toEqual([70]);
});
