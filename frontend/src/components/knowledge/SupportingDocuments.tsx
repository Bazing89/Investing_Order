import { Dialog } from "../ui/Dialog";
import { Icon } from "../ui/Icon";
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { DocumentDrop, SelectedDocuments } from "../DocumentUpload";
import { useContributionDocuments } from "../../workspace/ContributionDocuments";
import { ColumnResizer, useColumnHeight } from "./ColumnResizer";
import { docFolders, fileNameInZip, groupByZip, type DocFolder } from "../../lib/zipListing";
import { useAuth } from "../../auth/AuthContext";
import { canSetPrivacy } from "../../auth/roles";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import type { DocumentRecord } from "../../types";

// The backend changes privacy one document at a time. Setting a whole zip or folder sends
// those requests a few at a time, so a large zip doesn't flood it.
const PRIVACY_CONCURRENCY = 6;

const privacyOf = (doc: DocumentRecord) => doc.confidentiality === "public" ? "public" : "private";

function ZipGroupStatus({ docs }: { docs: DocumentRecord[] }) {
  const ready = docs.filter(doc => doc.status === "ready").length;
  const failed = docs.filter(doc => doc.status === "failed").length;
  const total = docs.length;
  const files = total === 1 ? "file" : "files";
  return <>
    <span className="document-row-meta">{ready === total ? `${total} ${files} ingested` : `${ready} of ${total} ${files} ingested`}</span>
    <span className="type-tag">{failed ? `${failed} failed` : ready === total ? "ready" : "processing"}</span>
  </>;
}

/** One Private/Public choice for a set of documents: a zip, a folder in it, or one file.
 *  Shows "Mixed" when they differ; only the documents the user may change count. */
function PrivacySelect({ docs, label, disabled, onChange }: {
  docs: DocumentRecord[]; label: string; disabled?: boolean; onChange: (docs: DocumentRecord[], value: string) => void;
}) {
  const values = new Set(docs.map(privacyOf));
  const value = values.size === 1 ? [...values][0] : "mixed";
  return <select className="document-privacy" aria-label={label} value={value} disabled={disabled}
    onChange={event => onChange(docs, event.target.value)}>
    {value === "mixed" && <option value="mixed" disabled>Mixed</option>}
    <option value="private">Private</option><option value="public">Public</option>
  </select>;
}

/** An expandable row (a zip or a folder in it); the body stays in the page while collapsed. */
function Expandable({ className, label, header, meta, privacy, children, defaultOpen = false }: {
  className: string; label: string; header: ReactNode; meta: ReactNode; privacy: ReactNode; children: ReactNode; defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return <div className={className + (open ? " is-open" : "")}>
    <div className="document-zip-header">
      <button type="button" className="document-zip-toggle" aria-expanded={open} aria-label={(open ? "Collapse " : "Expand ") + label}
        onClick={() => setOpen(!open)}>
        {header}<Icon name="chevron" />
      </button>
      <div className="document-entry-details">{meta}{privacy}</div>
    </div>
    <div className="document-zip-body" hidden={!open}>{children}</div>
  </div>;
}

export function SupportingDocuments() {
  const { files, setFiles, documents, isLoading, isUploading, error, uploadSummary, upload, refresh, remove } = useContributionDocuments();
  const { user } = useAuth();
  const api = useAuthenticatedApi();
  const [privacyError, setPrivacyError] = useState("");
  const groups = groupByZip(documents);
  const eligible = groups.filter(item => item.zip === null && canSetPrivacy(user, item.docs[0])).map(item => item.docs[0]);
  const [selection, setSelection] = useState<Set<number> | null>(null);
  const chosen = eligible.filter(doc => selection?.has(doc.id));
  const [savingPrivacy, setSavingPrivacy] = useState(false);
  async function setPrivacyOf(docs: DocumentRecord[], confidentiality: string) {
    const changing = docs.filter(doc => privacyOf(doc) !== confidentiality);
    setPrivacyError("");
    const failedIds = new Set<number>();
    if (!changing.length) return failedIds;
    setSavingPrivacy(true);
    const failures: string[] = [];
    const queue = [...changing];
    const worker = async () => {
      for (let doc = queue.shift(); doc; doc = queue.shift()) {
        try { await api(`/api/documents/${doc.id}`, { method: "PATCH", body: { confidentiality } }); }
        catch (err) {
          failedIds.add(doc.id);
          failures.push(`${doc.filename}: ${String(err)}`);
        }
      }
    };
    try {
      await Promise.all(Array.from({ length: Math.min(PRIVACY_CONCURRENCY, changing.length) }, worker));
      if (failures.length) setPrivacyError(`Couldn't change the privacy of ${failures.length} of ${changing.length} documents. ${failures[0]}`);
      await refresh(true);
      return failedIds;
    } finally { setSavingPrivacy(false); }
  }
  async function applySelection(confidentiality: string) {
    const failed = await setPrivacyOf(chosen, confidentiality);
    setSelection(failed.size ? failed : null);
  }
  const [deleting, setDeleting] = useState<number | null>(null);
  // both columns share one height, which either grip changes
  const [columnHeight, resizeColumns] = useColumnHeight();
  const resizer = <ColumnResizer height={columnHeight} onResize={resizeColumns} />;
  const [selected, setSelected] = useState<{ id: number; filename: string } | null>(null);
  // Documents already listed when an upload starts; anything new afterwards gets a landing animation.
  const [baseline, setBaseline] = useState<Set<number> | null>(null);
  const [wasUploading, setWasUploading] = useState(isUploading);
  if (isUploading !== wasUploading) {
    setWasUploading(isUploading);
    if (isUploading) setBaseline(new Set(documents.map(doc => doc.id)));
  }
  useEffect(() => {
    if (!baseline || isUploading) return;
    const timer = setTimeout(() => setBaseline(null), 5000);
    return () => clearTimeout(timer);
  }, [baseline, isUploading]);
  async function confirmDelete(id: number) {
    setSelected(null);
    setDeleting(id);
    try {
      await remove(id);
    } finally {
      setDeleting(null);
    }
  }
  useEffect(() => {
    // An abandoned mount (including StrictMode replay) should not start a request.
    let active = true;
    queueMicrotask(() => { if (active) void refresh(); });
    return () => { active = false; };
  }, [refresh]);
  const pending = documents.some(doc => doc.status === "uploaded" || doc.status === "processing");
  useEffect(() => {
    if (!pending || isLoading || isUploading) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      if (document.visibilityState === "visible") await refresh(true);
      if (active) timer = setTimeout(poll, 3000);
    };
    timer = setTimeout(poll, 3000);
    return () => { active = false; clearTimeout(timer); };
  }, [pending, isLoading, isUploading, refresh]);
  const landed = (docs: DocumentRecord[]) => !!baseline && docs.some(doc => !baseline.has(doc.id));
  const deleteButton = (doc: DocumentRecord) => <button className="document-delete" title={"Delete " + doc.filename} type="button" aria-label={"Delete " + doc.filename}
    disabled={deleting !== null} onClick={() => setSelected(doc)}>
    <Icon name={deleting === doc.id ? "refresh" : "trash"} />
  </button>;
  const filePrivacy = (doc: DocumentRecord) => canSetPrivacy(user, doc) &&
    <PrivacySelect docs={[doc]} label={"Privacy of " + doc.filename} disabled={savingPrivacy}
      onChange={(docs, value) => void setPrivacyOf(docs, value)} />;
  const uploadedDate = (doc: DocumentRecord) => <time className="document-row-meta" dateTime={doc.uploaded_at}>
    {new Date(doc.uploaded_at).toLocaleDateString()}
  </time>;
  const fileRow = (doc: DocumentRecord, nested = false) => <div className="document-entry">
    <div className="document-entry-title">
      {selection && !nested && canSetPrivacy(user, doc) && <input className="document-select-check" type="checkbox" aria-label={"Select " + doc.filename}
        checked={selection.has(doc.id)} disabled={savingPrivacy} onChange={event => {
          const next = new Set(selection);
          if (event.target.checked) next.add(doc.id);
          else next.delete(doc.id);
          setSelection(next);
        }} />}
      <Icon name="knowledge" />
      <span className="document-row-name" title={doc.source_path ?? doc.filename}>{nested ? fileNameInZip(doc) : doc.filename}</span>
    </div>
    <div className="document-entry-details">
      <span className="type-tag" title={doc.error ?? undefined}>{doc.status}</span>
      {!nested && uploadedDate(doc)}
      {filePrivacy(doc)}{deleteButton(doc)}
    </div>
  </div>;
  // the privacy choice for a zip or folder, over the documents in it this user may change
  const groupPrivacy = (docs: DocumentRecord[], label: string) => {
    const allowed = docs.filter(doc => canSetPrivacy(user, doc));
    return allowed.length > 0 && <PrivacySelect docs={allowed} label={"Privacy of " + label} disabled={savingPrivacy}
      onChange={(changing, value) => void setPrivacyOf(changing, value)} />;
  };
  const folderContents = (folder: DocFolder<DocumentRecord>): ReactNode => <>
    {folder.folders.map(child => <Expandable key={child.path} className="document-zip-folder" label={child.path}
      header={<><Icon name="folder" /><span className="document-row-name" title={child.path}>{child.name}</span></>}
      meta={<span className="document-row-meta">{child.all.length} {child.all.length === 1 ? "file" : "files"}</span>}
      privacy={groupPrivacy(child.all, child.path)}>
      {folderContents(child)}
    </Expandable>)}
    {folder.docs.map(doc => <div key={doc.id}>{fileRow(doc, true)}</div>)}
  </>;
  return <section className="document-preview">
    <DocumentDrop setFiles={setFiles} isUploading={isUploading} />
    <div className="document-columns" style={columnHeight ? { "--document-columns-height": columnHeight + "px" } as CSSProperties : undefined}>
    <SelectedDocuments files={files} setFiles={setFiles} isUploading={isUploading} onUpload={upload} resizer={resizer} />
    <div className="document-panel document-library">
    <div className="section-heading document-list-heading"><h3>Your uploaded documents</h3>
      <div className="document-selection-actions">
        {eligible.length > 0 && <button className="document-bulk-button" type="button" disabled={savingPrivacy}
          onClick={() => setSelection(selection ? null : new Set())}>
          <Icon name={selection ? "close" : "check"} />{selection ? "Cancel selection" : "Select files"}
        </button>}
        <button className="document-text-action" type="button" disabled={isLoading || isUploading} onClick={() => { void refresh(); }}>Refresh</button>
      </div>
    </div>
    {selection && eligible.length > 0 && <div className="document-bulk-toolbar" role="group" aria-label="Bulk file visibility">
      <div className="document-selection-actions">
      <label><input className="document-select-check" type="checkbox" checked={chosen.length === eligible.length} disabled={savingPrivacy}
        ref={node => { if (node) node.indeterminate = chosen.length > 0 && chosen.length < eligible.length; }}
        onChange={event => setSelection(new Set(event.target.checked ? eligible.map(doc => doc.id) : []))} /> Select all</label>
      <span className="document-selection-count" aria-live="polite">{chosen.length} selected</span>
      </div>
      <div className="document-selection-actions">
        {(["private", "public"] as const).map(value => <button key={value} type="button" className="document-bulk-button"
          disabled={!chosen.length || savingPrivacy} onClick={() => void applySelection(value)}>
          <Icon name={value === "private" ? "shield" : "people"} />Make {value}
        </button>)}
      </div>
    </div>}
    {error && <p className="document-error" role="alert">{error}</p>}
    {privacyError && <p className="document-error" role="alert">{privacyError}</p>}
    {uploadSummary && <p role="status">{uploadSummary}</p>}
    {isLoading && <p role="status">Loading documents...</p>}
    {!isLoading && !error && !documents.length && <p className="small-note">No documents uploaded yet.</p>}
    <ul className="document-rows">{groups.map(item => item.zip === null
      ? <li key={item.docs[0].id} className={landed(item.docs) ? "document-row--landed" : undefined}>
        {fileRow(item.docs[0])}
      </li>
      : <li key={"zip:" + item.zip} className={"document-zip-group" + (landed(item.docs) ? " document-row--landed" : "")}>
        <Expandable className="document-zip" label={item.zip}
          header={<><Icon name="folder" /><span className="document-row-name" title={item.zip}>{item.zip}</span></>}
          meta={<><ZipGroupStatus docs={item.docs} />{uploadedDate(item.docs[0])}</>}
          privacy={groupPrivacy(item.docs, item.zip)}>
          {folderContents(docFolders(item.docs))}
        </Expandable>
      </li>)}</ul>
    {selected && <Dialog centered label="Delete document?" closeLabel="Close confirmation" onClose={() => setSelected(null)}>
      <h2>Delete document?</h2>
      <p><strong>{selected.filename}</strong> will be permanently deleted.</p>
      <div className="confirmation-actions">
        <button type="button" onClick={() => setSelected(null)}>Cancel</button>
        <button type="button" className="confirm-delete" onClick={() => confirmDelete(selected.id)}>Delete document</button>
      </div>
    </Dialog>}
    {resizer}
    </div>
    </div>
  </section>;
}
