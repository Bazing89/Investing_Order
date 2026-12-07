import { useRef, useState } from "react";
import { useAuthenticatedOperation } from "../../auth/useAuthenticatedApi";
import { uploadDocuments } from "../../api/documents";
import type { DocumentRecord } from "../../types";
import { DocumentDrop, invalidUploadFiles, MAX_UPLOAD_FILES, SelectedDocuments } from "../DocumentUpload";
import { Dialog } from "../ui/Dialog";
import { Icon } from "../ui/Icon";
import "../../styles/persona-import.css";

export function ImportPersonasDialog({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const run = useAuthenticatedOperation();
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const uploading = useRef(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<DocumentRecord[] | null>(null);

  async function upload(selected: File[]): Promise<boolean> {
    if (uploading.current || !selected.length || selected.length > MAX_UPLOAD_FILES || invalidUploadFiles(selected, ".zip").length) return false;
    uploading.current = true;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      // Admin imports need no employee target or interview.
      const documents = await run(token => uploadDocuments(token, selected, undefined, true));
      setResult(documents);
      onImported();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      return false;
    } finally {
      uploading.current = false;
      setBusy(false);
    }
  }

  const people = new Map<number, { name: string; documents: number }>();
  for (const doc of result ?? []) {
    const person = people.get(doc.employee.id);
    people.set(doc.employee.id, { name: doc.employee.full_name, documents: (person?.documents ?? 0) + 1 });
  }

  return <Dialog wide label="Import personas" closeLabel="Close persona import" onClose={() => { if (!uploading.current) onClose(); }}>
    <div className="persona-import">
      <header className="persona-import-header">
        <span className="persona-import-kind"><Icon name="library" /> ADMIN · PERSONA IMPORT</span>
        <h2>Import sample personas</h2>
        <p>Add ZIP portfolios directly to the persona library. Their documents are linked automatically.</p>
      </header>
      <div className="persona-import-body document-preview">
        <DocumentDrop mode="personas" setFiles={setFiles} isUploading={busy} />
        <div className="document-columns persona-import-columns">
          <SelectedDocuments mode="personas" files={files} setFiles={setFiles} isUploading={busy} onUpload={upload} />
          <section className="document-panel persona-import-summary" aria-label="Import details">
            <div className="section-heading document-list-heading"><h3>{result !== null ? "Import complete" : "What happens next"}</h3><Icon name="library" /></div>
            {error && <p className="document-error" role="alert">{error}</p>}
            {result !== null ? <>
              <p role="status">{result.length ? `${result.length} new documents imported. Documents are linked automatically and are being indexed.` : "No new documents were needed. Existing files are skipped and your personas have been refreshed."} New personas are published automatically and ready to open in chat. Access stays private until you change sharing.</p>
              {people.size > 0 && <ul className="document-rows persona-import-results">{[...people].map(([id, person]) => <li key={id}>
                <span className="persona-tile"><Icon name="person" /></span>
                <span className="persona-import-person"><strong>{person.name}</strong><small>{person.documents} {person.documents === 1 ? "document" : "documents"} linked</small></span>
                <span className="type-tag">Sources linked</span>
              </li>)}</ul>}
              <p className="small-note">Close this window to find the personas in the library and select Open in Chat. You can manage sharing in their details.</p>
            </> : <>
              <p>Use a portfolio such as <strong>Bob_Reynolds.zip</strong>. Each person needs their own folder with a named persona profile.</p>
              <ol className="persona-import-steps">
                <li><strong>Preview the portfolio</strong><span>Expand the ZIP to check its folders and documents.</span></li>
                <li><strong>Publish the persona</strong><span>The imported profile is published automatically. Supporting documents are linked and indexed.</span></li>
                <li><strong>Open in chat</strong><span>Chat directly from the library. Access starts private; manage sharing in the persona’s details.</span></li>
              </ol>
              <p className="small-note">Evaluation and metadata files are left out. Reimporting adds new documents without replacing an existing profile. No interview is required.</p>
            </>}
          </section>
        </div>
      </div>
      <footer className="persona-import-footer">
        <p>Import portfolios in Admin. My Knowledge is for personal knowledge capture.</p>
        <button type="button" disabled={busy} onClick={onClose}>{result !== null ? "Done" : "Cancel"}</button>
      </footer>
    </div>
  </Dialog>;
}
