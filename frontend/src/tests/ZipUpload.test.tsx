const auth = vi.hoisted(() => ({ user: { user_id: "owner", role: "user" } }));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => auth }));
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ContributionDocumentsProvider } from "../workspace/ContributionDocuments";
import { SupportingDocuments } from "../components/knowledge/SupportingDocuments";
import { listDocuments } from "../api/documents";
import { buildZipTree, groupByZip, readZipEntries, type ZipFolderNode, type ZipNode } from "../lib/zipListing";
import type { DocumentRecord } from "../types";
vi.mock("../api/documents", () => ({ listDocuments: vi.fn(async () => []), uploadDocuments: vi.fn(), deleteDocument: vi.fn() }));
const { run } = vi.hoisted(() => ({ run: <T,>(fn: (token: string) => Promise<T>) => fn("token") }));
const api = vi.hoisted(() => vi.fn((path: string) => path.startsWith("/api/knowledge-assessments/")
  ? Promise.resolve({ state: "not_checked", eligible: 0, pending: 0, analyzed: 0, failed: 0, unavailable: 0, result: null, message: null })
  : Promise.resolve({ items: [] })));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedOperation: () => run, useAuthenticatedApi: () => api }));
beforeEach(() => { vi.clearAllMocks(); auth.user = { user_id: "owner", role: "user" }; });

/** A real (stored, uncompressed) zip, built byte by byte. */
function makeZip(members: Record<string, string>): Uint8Array {
  const encoder = new TextEncoder();
  const local: Uint8Array[] = [], central: Uint8Array[] = [];
  let offset = 0;
  for (const [name, content] of Object.entries(members)) {
    const nameBytes = encoder.encode(name), data = encoder.encode(content);
    const head = new DataView(new ArrayBuffer(30));
    head.setUint32(0, 0x04034b50, true); head.setUint16(4, 20, true); head.setUint16(6, 0x800, true);
    head.setUint32(18, data.length, true); head.setUint32(22, data.length, true); head.setUint16(26, nameBytes.length, true);
    local.push(new Uint8Array(head.buffer), nameBytes, data);
    const entry = new DataView(new ArrayBuffer(46));
    entry.setUint32(0, 0x02014b50, true); entry.setUint16(4, 20, true); entry.setUint16(6, 20, true); entry.setUint16(8, 0x800, true);
    entry.setUint32(20, data.length, true); entry.setUint32(24, data.length, true); entry.setUint16(28, nameBytes.length, true);
    entry.setUint32(42, offset, true);
    central.push(new Uint8Array(entry.buffer), nameBytes);
    offset += 30 + nameBytes.length + data.length;
  }
  const cdSize = central.reduce((sum, part) => sum + part.length, 0);
  const end = new DataView(new ArrayBuffer(22));
  const count = Object.keys(members).length;
  end.setUint32(0, 0x06054b50, true); end.setUint16(8, count, true); end.setUint16(10, count, true);
  end.setUint32(12, cdSize, true); end.setUint32(16, offset, true);
  const parts = [...local, ...central, new Uint8Array(end.buffer)];
  const out = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let at = 0;
  for (const part of parts) { out.set(part, at); at += part.length; }
  return out;
}

// The same portfolio as PORTFOLIO in backend/tests/test_documents.py, whose upload keeps
// exactly persona_profile_jane_doe.md, email_01.md and review.pdf (plus site.jpg, since images
// are supported; budget.xlsx is not).
const PORTFOLIO = {
  "Jane_Doe/": "",
  "Jane_Doe/01_Persona_Profile/persona_profile_jane_doe.md": "# Jane",
  "Jane_Doe/02_Emails/email_01.md": "# Email",
  "Jane_Doe/05_Knowledge_Documents/review.pdf": "%PDF-1.4 review",
  "Jane_Doe/06_Evaluation/Ground_Truth_Evaluation_Guide.md": "# answers",
  "Jane_Doe/07_Metadata/Corpus_Metadata_Catalogue.md": "# catalogue",
  "Jane_Doe/site.jpg": "jpg",
  "Jane_Doe/budget.xlsx": "unsupported spreadsheet",
  "__MACOSX/Jane_Doe/._email_01.md": "junk",
  "Jane_Doe/.DS_Store": "junk",
};
const zipFile = (name = "jane.zip") => new File([makeZip(PORTFOLIO) as BlobPart], name, { type: "application/zip" });

const files = (nodes: ZipNode[]): { path: string; status: string }[] => nodes.flatMap(node =>
  node.kind === "folder" ? files(node.children) : [{ path: node.path, status: node.status }]);

const doc = (id: number, filename: string, source_path: string | null, status: DocumentRecord["status"] = "ready"): DocumentRecord => ({
  id, filename, title: filename, status, source_path, uploaded_by: "owner", uploaded_at: "2026-11-01", indexed_at: null,
  confidentiality: "private", error: null, doc_date: null, project_no: null, doc_type: null,
  employee: { id: 1, full_name: "Jane", discipline: null, title: null },
});

describe("zip listing", () => {
  it("predicts the same files the backend keeps, and hides junk", async () => {
    const listing = buildZipTree(await readZipEntries(zipFile()));
    expect(listing.uploadCount).toBe(4);
    expect(listing.skippedCount).toBe(3);
    expect(listing.tree.map(node => node.name)).toEqual(["Jane_Doe"]);
    expect((listing.tree[0] as ZipFolderNode).uploadCount).toBe(4);
    expect(files(listing.tree).filter(f => f.status === "upload").map(f => f.path.split("/").pop())).toEqual([
      "persona_profile_jane_doe.md", "email_01.md", "review.pdf", "site.jpg",
    ]);
    expect(files(listing.tree).filter(f => f.status !== "upload")).toEqual([
      { path: "Jane_Doe/06_Evaluation/Ground_Truth_Evaluation_Guide.md", status: "excluded" },
      { path: "Jane_Doe/07_Metadata/Corpus_Metadata_Catalogue.md", status: "excluded" },
      { path: "Jane_Doe/budget.xlsx", status: "unsupported" },
    ]);
    expect(files(listing.tree).some(f => f.path.includes("__MACOSX") || f.path.includes(".DS_Store"))).toBe(false);
  });

  it("rejects a file that isn't a zip", async () => {
    await expect(readZipEntries(new File(["not a zip"], "fake.zip"))).rejects.toThrow();
  });

  it("groups a zip's documents in place of its first file", () => {
    const items = groupByZip([
      doc(1, "notes.txt", null),
      doc(2, "a.md", "jane.zip/Jane_Doe/a.md"),
      doc(3, "plan.pdf", null),
      doc(4, "b.pdf", "jane.zip/Jane_Doe/b.pdf"),
      doc(5, "c.md", "bob.zip/c.md"),
    ]);
    expect(items.map(item => [item.zip, item.docs.map(d => d.id)])).toEqual([
      [null, [1]], ["jane.zip", [2, 4]], [null, [3]], ["bob.zip", [5]],
    ]);
  });
});

describe("zip uploads on the documents step", () => {
  it("shows a picked zip's folder tree before uploading", async () => {
    const user = userEvent.setup();
    render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    await user.upload(screen.getByLabelText("Upload documents"), zipFile());
    const tree = await screen.findByLabelText("Contents of jane.zip");
    expect(tree).toHaveTextContent("4 files will be uploaded · 3 left out");
    expect(within(tree).getByText("Jane_Doe")).toBeInTheDocument();
    expect(within(tree).getByText("budget.xlsx").closest(".zip-tree-file")).toHaveTextContent("Not supported");
    expect(within(tree).getByText("site.jpg").closest(".zip-tree-file")).not.toHaveTextContent("Not supported");
    expect(within(tree).queryByText("._email_01.md")).not.toBeInTheDocument();
  });

  it("lists a zip's ingested files as one block, each still deletable", async () => {
    vi.mocked(listDocuments).mockResolvedValueOnce([
      doc(1, "a.md", "jane.zip/Jane_Doe/a.md"),
      doc(2, "b.pdf", "jane.zip/Jane_Doe/b.pdf", "processing"),
      doc(3, "notes.txt", null),
    ]);
    render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    const block = (await screen.findByText("jane.zip")).closest("li")!;
    const header = block.querySelector<HTMLElement>(".document-zip-header")!;
    expect(header).toHaveTextContent("1 of 2 files ingested");
    expect(within(header).getByText("processing")).toBeInTheDocument();
    expect(within(block).getByText("a.md")).toBeInTheDocument();
    expect(within(block).getByText("a.md").closest(".document-zip-folder")).toHaveTextContent("Jane_Doe");
    expect(within(block).getByRole("button", { name: "Delete b.pdf", hidden: true })).toBeInTheDocument();
    // a plain upload keeps its own row
    expect(screen.getByText("notes.txt").closest("li")).not.toBe(block);
    await waitFor(() => expect(listDocuments).toHaveBeenCalled());
  });

  it("sets the privacy of a whole zip or one folder in it, one request per document that changes", async () => {
    auth.user = { user_id: "owner", role: "admin" };
    const user = userEvent.setup();
    const publicDoc = { ...doc(3, "c.md", "jane.zip/Jane_Doe/Emails/c.md"), confidentiality: "public" };
    vi.mocked(listDocuments).mockResolvedValue([
      doc(1, "a.md", "jane.zip/Jane_Doe/a.md"),
      doc(2, "b.md", "jane.zip/Jane_Doe/Emails/b.md"),
      publicDoc,
      doc(4, "notes.txt", null),
    ]);
    render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    const zipPrivacy = await screen.findByRole("combobox", { name: "Privacy of jane.zip" });
    expect(zipPrivacy).toHaveValue("mixed");
    // a plain upload keeps main's own per-document control
    expect(screen.getByRole("combobox", { name: "Privacy of notes.txt" })).toHaveValue("private");

    await user.selectOptions(zipPrivacy, "public");
    type Call = [string, { method?: string; body?: unknown } | undefined];
    const patched = () => (api.mock.calls as unknown as Call[]).filter(([, init]) => init?.method === "PATCH");
    await waitFor(() => expect(patched()).toHaveLength(2));
    expect(patched().map(([path, init]) => [path, init?.body]).sort()).toEqual([
      ["/api/documents/1", { confidentiality: "public" }],
      ["/api/documents/2", { confidentiality: "public" }],
    ]);

    api.mockClear();
    await user.click(screen.getByRole("button", { name: "Expand jane.zip" }));
    await user.click(screen.getByRole("button", { name: "Expand Jane_Doe" }));
    const emails = screen.getByRole("combobox", { name: "Privacy of Jane_Doe/Emails" });
    expect(emails).toHaveValue("mixed");
    await user.selectOptions(emails, "private");
    await waitFor(() => expect(patched()).toEqual([["/api/documents/3", { method: "PATCH", body: { confidentiality: "private" } }]]));
    // each file still has its own control
    expect(screen.getByRole("combobox", { name: "Privacy of a.md" })).toBeInTheDocument();
    vi.mocked(listDocuments).mockResolvedValue([]);
  });

  it("selects 100 eligible standalone uploads and retries only the failed file", async () => {
    auth.user = { user_id: "owner", role: "executive" };
    const docs = Array.from({ length: 100 }, (_, i) => doc(i + 1, `file-${i + 1}.md`, null));
    vi.mocked(listDocuments).mockResolvedValue([
      ...docs, { ...doc(101, "other.md", null), uploaded_by: "other" }, doc(102, "nested.md", "archive.zip/nested.md"),
    ]);
    const user = userEvent.setup();
    render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    await user.click(await screen.findByRole("button", { name: "Select files" }));
    await user.click(screen.getByLabelText("Select file-1.md"));
    expect(screen.getByLabelText("Select all")).toBePartiallyChecked();
    await user.click(screen.getByLabelText("Select all"));
    expect(screen.getByText("100 selected")).toBeInTheDocument();
    api.mockClear();
    api.mockRejectedValueOnce(new Error("temporary failure"));
    await user.click(screen.getByRole("button", { name: "Make public" }));
    await screen.findByText("1 selected");
    const patches = () => api.mock.calls.map(([path]) => path).filter(path => path.startsWith("/api/documents/"));
    expect(patches()).toEqual(docs.map(item => `/api/documents/${item.id}`));
    await user.click(screen.getByRole("button", { name: "Make public" }));
    await screen.findByRole("button", { name: "Select files" });
    expect(patches().slice(100)).toEqual(["/api/documents/1"]);
    vi.mocked(listDocuments).mockResolvedValue([]);
  });

  it("offers no privacy controls to someone who can't change them", async () => {
    vi.mocked(listDocuments).mockResolvedValueOnce([doc(1, "a.md", "jane.zip/Jane_Doe/a.md")]);
    render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    await screen.findByText("jane.zip");
    expect(screen.queryByRole("combobox", { hidden: true })).not.toBeInTheDocument();
  });

  it("resizes both columns from either grip and remembers the height", async () => {
    localStorage.removeItem("documentColumnsHeight");
    const user = userEvent.setup();
    const { container, unmount } = render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    const grips = screen.getAllByRole("separator", { name: "Resize document columns" });
    expect(grips).toHaveLength(2);
    const columns = container.querySelector<HTMLElement>(".document-columns")!;
    grips[1].focus();
    await user.keyboard("{ArrowDown}");
    // jsdom has no layout, so the starting height is the minimum
    expect(columns.style.getPropertyValue("--document-columns-height")).toBe("360px");
    expect(grips[0]).toHaveAttribute("aria-valuenow", "360");
    unmount();
    render(<ContributionDocumentsProvider><SupportingDocuments /></ContributionDocumentsProvider>);
    expect(screen.getAllByRole("separator")[0]).toHaveAttribute("aria-valuenow", "360");
    await waitFor(() => expect(listDocuments).toHaveBeenCalled());
  });
});
