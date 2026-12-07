// Reads a zip's file listing in the browser, without unpacking it, and predicts which of its
// files the backend will turn into documents. Only the end of the file (the "central
// directory") is read, so even a large zip lists instantly.
//
// The skip rules mirror backend/app/services/archive.py and storage.ALLOWED_SUFFIXES. Keep
// them in step: the backend is the one that decides, this only previews it.

export interface ZipEntry { path: string; size: number | null; isDir: boolean }

/** upload: becomes a document. unsupported: a type the backend can't read. excluded: an
 *  evaluation or metadata file a portfolio carries, which is never indexed. */
export type ZipFileStatus = "upload" | "unsupported" | "excluded";

export interface ZipFileNode { kind: "file"; name: string; path: string; size: number | null; status: ZipFileStatus }
export interface ZipFolderNode { kind: "folder"; name: string; path: string; children: ZipNode[]; uploadCount: number }
export type ZipNode = ZipFileNode | ZipFolderNode;

export interface ZipListing { tree: ZipNode[]; uploadCount: number; skippedCount: number }

const SUPPORTED_SUFFIXES = new Set([".pdf", ".docx", ".txt", ".md", ".html", ".htm", ".png", ".jpg", ".jpeg", ".webp"]);
const SKIPPED_FOLDERS = new Set(["evaluation", "metadata"]);
const SKIPPED_NAMES = /ground_truth|evaluation_guide|metadata_catalog/i;
// More than any zip the backend accepts (500 supported files), so a listing is never cut short
// for a zip that could actually be uploaded.
const MAX_ENTRIES = 5000;

const EOCD_SIG = 0x06054b50;
const ZIP64_LOCATOR_SIG = 0x07064b50;
const ZIP64_EOCD_SIG = 0x06064b50;
const CENTRAL_SIG = 0x02014b50;

export const isZip = (file: { name: string }) => file.name.toLowerCase().endsWith(".zip");

const partsOf = (path: string) => path.replace(/\\/g, "/").split("/").filter(Boolean);

/** macOS resource forks and hidden files: dropped silently by the backend, so not shown. */
export function isJunk(path: string) {
  const parts = partsOf(path);
  return !parts.length || parts.includes("__MACOSX") || parts.some(part => part.startsWith("."));
}

export function fileStatus(path: string): ZipFileStatus {
  const parts = partsOf(path);
  const name = parts[parts.length - 1] ?? "";
  // "06_Evaluation" → "evaluation"
  const folders = parts.slice(0, -1).map(part => part.toLowerCase().replace(/^[\d_]+/, ""));
  if (folders.some(folder => SKIPPED_FOLDERS.has(folder)) || SKIPPED_NAMES.test(name)) return "excluded";
  const dot = name.lastIndexOf(".");
  // zips inside zips are unsupported too
  return dot > 0 && SUPPORTED_SUFFIXES.has(name.slice(dot).toLowerCase()) ? "upload" : "unsupported";
}

async function bytes(blob: Blob): Promise<DataView> {
  const buffer = typeof blob.arrayBuffer === "function"
    ? await blob.arrayBuffer()
    : await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as ArrayBuffer);
      reader.onerror = () => reject(reader.error);
      reader.readAsArrayBuffer(blob);
    });
  return new DataView(buffer);
}

/** The entries of a zip, in the order it stores them. Throws if it isn't a readable zip. */
export async function readZipEntries(file: Blob): Promise<ZipEntry[]> {
  // The end record is 22 bytes plus a comment of up to 64 KiB, and a zip64 locator sits just before it.
  const tailStart = Math.max(0, file.size - (22 + 0xffff + 20));
  const tail = await bytes(file.slice(tailStart));
  let eocd = -1;
  for (let i = tail.byteLength - 22; i >= 0; i--) {
    if (tail.getUint32(i, true) === EOCD_SIG) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error("Not a zip file");
  let count = tail.getUint16(eocd + 10, true);
  let cdSize = tail.getUint32(eocd + 12, true);
  let cdOffset = tail.getUint32(eocd + 16, true);
  if (count === 0xffff || cdSize === 0xffffffff || cdOffset === 0xffffffff) {
    const locator = eocd - 20;
    if (locator < 0 || tail.getUint32(locator, true) !== ZIP64_LOCATOR_SIG) throw new Error("Not a zip file");
    const recordAt = Number(tail.getBigUint64(locator + 8, true));
    const record = await bytes(file.slice(recordAt, recordAt + 56));
    if (record.getUint32(0, true) !== ZIP64_EOCD_SIG) throw new Error("Not a zip file");
    count = Number(record.getBigUint64(32, true));
    cdSize = Number(record.getBigUint64(40, true));
    cdOffset = Number(record.getBigUint64(48, true));
  }
  if (cdOffset + cdSize > file.size) throw new Error("Not a zip file");
  const cd = await bytes(file.slice(cdOffset, cdOffset + cdSize));
  const utf8 = new TextDecoder("utf-8");
  const entries: ZipEntry[] = [];
  let at = 0;
  for (let i = 0; i < Math.min(count, MAX_ENTRIES) && at + 46 <= cd.byteLength; i++) {
    if (cd.getUint32(at, true) !== CENTRAL_SIG) throw new Error("Not a zip file");
    const size = cd.getUint32(at + 24, true);
    const nameLength = cd.getUint16(at + 28, true);
    const extraLength = cd.getUint16(at + 30, true);
    const commentLength = cd.getUint16(at + 32, true);
    const path = utf8.decode(new Uint8Array(cd.buffer, cd.byteOffset + at + 46, nameLength)).replace(/\\/g, "/");
    entries.push({ path, size: size === 0xffffffff ? null : size, isDir: path.endsWith("/") });
    at += 46 + nameLength + extraLength + commentLength;
  }
  return entries;
}

const byName = (a: ZipNode, b: ZipNode) =>
  a.kind !== b.kind ? (a.kind === "folder" ? -1 : 1) : a.name.localeCompare(b.name, undefined, { numeric: true });

/** Folders and files as a tree, junk left out, each folder counting the documents under it. */
export function buildZipTree(entries: ZipEntry[]): ZipListing {
  const root: ZipFolderNode = { kind: "folder", name: "", path: "", children: [], uploadCount: 0 };
  const folders = new Map<string, ZipFolderNode>([["", root]]);
  const folderFor = (parts: string[]): ZipFolderNode => {
    const path = parts.join("/");
    const known = folders.get(path);
    if (known) return known;
    const folder: ZipFolderNode = { kind: "folder", name: parts[parts.length - 1], path, children: [], uploadCount: 0 };
    folderFor(parts.slice(0, -1)).children.push(folder);
    folders.set(path, folder);
    return folder;
  };
  let uploadCount = 0, skippedCount = 0;
  for (const entry of entries) {
    if (isJunk(entry.path)) continue;
    const parts = partsOf(entry.path);
    if (entry.isDir) { folderFor(parts); continue; }
    const status = fileStatus(entry.path);
    if (status === "upload") uploadCount++; else skippedCount++;
    folderFor(parts.slice(0, -1)).children.push({ kind: "file", name: parts[parts.length - 1], path: parts.join("/"), size: entry.size, status });
  }
  // Count each folder's documents, sort it, and drop folders left empty (only junk inside).
  const settle = (folder: ZipFolderNode) => {
    folder.children = folder.children.filter(child => {
      if (child.kind === "file") return true;
      settle(child);
      return child.children.length > 0;
    });
    folder.children.sort(byName);
    folder.uploadCount = folder.children.reduce((sum, child) =>
      sum + (child.kind === "folder" ? child.uploadCount : child.status === "upload" ? 1 : 0), 0);
  };
  settle(root);
  return { tree: root.children, uploadCount, skippedCount };
}

/** The zip a stored document came out of ("jane.zip"), or null for a plain upload. */
export function zipNameOf(sourcePath: string | null | undefined) {
  if (!sourcePath) return null;
  const slash = sourcePath.indexOf("/");
  return slash > 0 ? sourcePath.slice(0, slash) : null;
}

/** Where a document sat inside its zip, without the zip's name. */
export function pathInZip(sourcePath: string) {
  return sourcePath.slice(sourcePath.indexOf("/") + 1);
}

/** A zip's uploaded documents arranged by the folders they sat in, so a whole folder can be
 *  acted on at once (its privacy, say). `all` is every document under the folder. */
export interface DocFolder<T> { name: string; path: string; folders: DocFolder<T>[]; docs: T[]; all: T[] }

export function docFolders<T extends { source_path?: string | null; filename: string }>(documents: T[]): DocFolder<T> {
  const root: DocFolder<T> = { name: "", path: "", folders: [], docs: [], all: [] };
  for (const doc of documents) {
    const parts = partsOf(pathInZip(doc.source_path ?? doc.filename));
    let folder = root;
    folder.all.push(doc);
    for (const name of parts.slice(0, -1)) {
      let next = folder.folders.find(child => child.name === name);
      if (!next) {
        next = { name, path: folder.path ? folder.path + "/" + name : name, folders: [], docs: [], all: [] };
        folder.folders.push(next);
      }
      folder = next;
      folder.all.push(doc);
    }
    folder.docs.push(doc);
  }
  const sort = (folder: DocFolder<T>) => {
    folder.folders.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    folder.folders.forEach(sort);
  };
  sort(root);
  return root;
}

/** The file's own name inside its zip, without the folders. */
export const fileNameInZip = (doc: { source_path?: string | null; filename: string }) =>
  partsOf(doc.source_path ?? doc.filename).pop() ?? doc.filename;

/** Documents that came out of one zip gathered into a single item named after the zip, in the
 *  place of its first file; every plain upload stays an item of its own. */
export function groupByZip<T extends { source_path?: string | null }>(documents: T[]) {
  const items: { zip: string | null; docs: T[] }[] = [];
  const zips = new Map<string, T[]>();
  for (const doc of documents) {
    const zip = zipNameOf(doc.source_path);
    if (zip === null) { items.push({ zip: null, docs: [doc] }); continue; }
    const docs = zips.get(zip);
    if (docs) { docs.push(doc); continue; }
    const group = [doc];
    zips.set(zip, group);
    items.push({ zip, docs: group });
  }
  return items;
}
