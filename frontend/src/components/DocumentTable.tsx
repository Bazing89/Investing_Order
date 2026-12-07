import { useState } from "react";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";
import type { DocumentRecord } from "../types";
import { downloadDocument } from "../api/documents";


interface Props {
  documents: DocumentRecord[];
  onDelete: (id: number) => void;
}

export function DocumentTable({ documents, onDelete }: Props) {
  const run = useAuthenticatedOperation();
  const [downloadError, setDownloadError] = useState("");
  async function download(doc: DocumentRecord) {
    setDownloadError("");
    try { await run(token => downloadDocument(token, doc.id, doc.filename)); }
    catch (error) { setDownloadError(error instanceof Error ? error.message : "Download failed."); }
  }
  return (
    <div className="doc-table-wrap">{downloadError && <p role="alert">{downloadError}</p>}<table className="doc-table">
      <thead>
        <tr>
          <th>Filename</th>
          <th>Employee</th>
          <th>Discipline</th>
          <th>Type</th>
          <th>Project</th>
          <th>Status</th>
          <th>Uploaded</th>
          <th aria-label="Actions" />
        </tr>
      </thead>
      <tbody>
        {documents.map((doc) => (
          <tr key={doc.id}>
            <td><button type="button" className="link-button" onClick={() => { void download(doc); }} title={"Download " + doc.filename}>{doc.filename}</button></td>
            <td>{doc.employee.full_name}{doc.employee.title && <small className="employee-title">{doc.employee.title}</small>}</td>
            <td>{doc.employee.discipline || "—"}</td>
            <td>{doc.doc_type?.replaceAll("_", " ") || "—"}</td>
            <td>{doc.project_no || "—"}</td>
            <td>
              <span className={`status status--${doc.status}`} title={doc.error ?? undefined}>
                {doc.status}
              </span>
            </td>
            <td>{new Date(doc.uploaded_at).toLocaleString()}</td>
            <td>
              <button type="button" className="link-button" onClick={() => onDelete(doc.id)}>
                Delete
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table></div>
  );
}
