import { useRef, useState, type DragEvent, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { Icon } from "./ui/Icon";
import { ZipTree } from "./ZipTree";
import { isZip } from "../lib/zipListing";
export const ACCEPTED_TYPES = ".pdf,.docx,.txt,.md,.html,.htm,.png,.jpg,.jpeg,.webp,.zip";
// the backend's max_upload_files; a zip counts as one file however much it holds
export const MAX_UPLOAD_FILES = 1000;
export function invalidUploadFiles(files: File[], acceptedTypes = ACCEPTED_TYPES) {
  return files.filter(file => !file.size || !acceptedTypes.split(",").includes("." + file.name.split(".").pop()?.toLowerCase()));
}
interface DropProps {
  setFiles: Dispatch<SetStateAction<File[]>>;
  isUploading: boolean;
  mode?: "documents" | "personas";
}
/** Full-width drop zone and file picker that adds files to the selection. */
export function DocumentDrop({ isUploading, setFiles, mode = "documents" }: DropProps) {
  const personas = mode === "personas";
  const inputRef = useRef<HTMLInputElement>(null);
  const dragDepth = useRef(0);
  const [isDragging, setIsDragging] = useState(false);
  const addFiles = (list: FileList | null) => {
    if (isUploading) return;
    const selected = Array.from(list ?? []);
    setFiles(current => [...current, ...selected]);
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    dragDepth.current = 0;
    setIsDragging(false);
    addFiles(event.dataTransfer.files);
  };
  return <div className="document-upload">
    <div className="section-heading">
      <h2>{personas ? "Portfolio ZIPs" : "Supporting documents"}</h2>
    </div>
    <input ref={inputRef} type="file" multiple hidden disabled={isUploading} accept={personas ? ".zip" : ACCEPTED_TYPES} aria-label={personas ? "Portfolio ZIPs" : "Upload documents"}
      onChange={event => { addFiles(event.target.files); event.target.value = ""; }} />
    <div className={"document-drop" + (isDragging && !isUploading ? " document-drop--dragging" : "")}
      onDragEnter={event => { event.preventDefault(); dragDepth.current++; setIsDragging(true); }}
      onDragOver={event => { event.preventDefault(); event.dataTransfer.dropEffect = isUploading ? "none" : "copy"; }}
      onDragLeave={() => { if (--dragDepth.current <= 0) { dragDepth.current = 0; setIsDragging(false); } }} onDrop={drop}>
      <Icon name={personas ? "folder" : "attach"} />
      <h3>{isDragging && !isUploading ? (personas ? "Drop persona ZIPs here." : "Drop documents here.") : (personas ? "Bring sample knowledge into the persona library." : "Bring the context behind your work.")}</h3>
      <span className="document-drop__hint">Drag and drop files here.</span>
      <button className="primary document-picker" type="button" disabled={isUploading} onClick={() => inputRef.current?.click()}>
        <Icon name="plus" /> {personas ? "Add persona ZIPs" : "Add documents"}
      </button>
      <span className="document-drop__formats">{personas ? "ZIP portfolios · Preview folders and files before importing · Duplicates are skipped" : `PNG, JPEG, WebP, PDF, DOCX, text, Markdown, HTML, or a ZIP of them · Up to ${MAX_UPLOAD_FILES.toLocaleString()} files · Duplicates are skipped`}</span>
    </div>
  </div>;
}
interface SelectionProps extends DropProps {
  files: File[];
  onUpload: (files: File[], employeeId?: number) => Promise<boolean>;
  /** a grip to resize the panel, drawn at its bottom edge */
  resizer?: ReactNode;
}
/** The files picked but not yet uploaded, with the upload action. */
export function SelectedDocuments({ isUploading, onUpload, files, setFiles, resizer, mode = "documents" }: SelectionProps) {
  const personas = mode === "personas";
  const invalid = invalidUploadFiles(files, personas ? ".zip" : ACCEPTED_TYPES);
  return <div className={"document-panel document-selection" + (isUploading ? " document-selection--sending" : "")}>
    <div className="section-heading document-list-heading"><h3>{personas ? "Ready to import" : "Ready to upload"} <span>({files.length})</span></h3>
      {files.length > 0 && <button className="document-text-action" type="button" disabled={isUploading} onClick={() => setFiles([])}>Clear selection</button>}</div>
    {!files.length && <p className="small-note document-panel-empty">{personas ? "No ZIPs selected yet. Add persona ZIPs above to preview them here." : "No files selected yet. Add documents above to queue them here."}</p>}
    {files.length > 0 && <ul className="document-rows">{files.map((file, index) => <li key={file.name + file.lastModified + index} className={isZip(file) ? "document-row--zip" : undefined}>
      <Icon name={isZip(file) ? "folder" : "knowledge"} /><span className="document-row-name" title={file.name}>{file.name}</span>
      <span className="document-row-meta">{file.size < 1048576 ? (file.size / 1024).toFixed(1) + " KB" : (file.size / 1048576).toFixed(1) + " MB"}</span>
      <button className="document-remove" type="button" disabled={isUploading} aria-label={"Remove " + file.name} onClick={() => setFiles(current => current.filter((_, position) => position !== index))}><Icon name="close" /></button>
      {isZip(file) && <ZipTree file={file} />}
    </li>)}</ul>}
    {invalid.length > 0 && <p className="document-error" role="alert">{personas ? "Choose nonempty ZIP files. Remove" : "Remove empty or unsupported files"}: {invalid.map(file => file.name).join(", ")}</p>}
    {files.length > MAX_UPLOAD_FILES && <p className="document-error" role="alert">Remove files until at most {MAX_UPLOAD_FILES.toLocaleString()} remain.</p>}
    {isUploading && <p className="small-note" role="status">{personas ? "Importing personas…" : "Uploading documents…"} Please keep this page open.</p>}
    {(personas || files.length > 0) && <div className="document-upload-footer"><p className="small-note">{personas ? "New personas start as private drafts." : "Selections stay available between steps. Upload before closing or reloading."}</p>
      <button className="primary" type="button" disabled={isUploading || !files.length || files.length > MAX_UPLOAD_FILES || invalid.length > 0} onClick={async () => { if (await onUpload(files)) setFiles([]); }}>
        {personas ? (isUploading ? "Importing…" : "Import personas") : (isUploading ? "Uploading…" : "Upload " + files.length + (files.length === 1 ? " file" : " files"))}<Icon name="arrow" /></button>
    </div>}
    {resizer}
  </div>;
}
