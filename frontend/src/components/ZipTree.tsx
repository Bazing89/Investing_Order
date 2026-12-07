import { useEffect, useState } from "react";
import { Icon } from "./ui/Icon";
import { buildZipTree, readZipEntries, type ZipFolderNode, type ZipListing, type ZipNode } from "../lib/zipListing";

// The folders and files inside a zip picked for upload, before it's sent. Files the backend
// will skip stay visible but muted, with the reason, so nothing disappears unexplained.

const SKIP_LABEL = { unsupported: "Not supported", excluded: "Left out" } as const;
const SKIP_REASON = {
  unsupported: "This file type can't be read, so it won't be uploaded.",
  excluded: "Evaluation and metadata files are never indexed.",
} as const;

const plural = (n: number, word: string) => `${n.toLocaleString()} ${word}${n === 1 ? "" : "s"}`;

function Nodes({ nodes, depth }: { nodes: ZipNode[]; depth: number }) {
  return <>{nodes.map(node => node.kind === "folder"
    ? <Folder key={node.path} folder={node} depth={depth} />
    : <div key={node.path} className={"zip-tree-file" + (node.status === "upload" ? "" : " zip-tree-file--skipped")}
      title={node.status === "upload" ? undefined : SKIP_REASON[node.status]}>
      <Icon name="knowledge" /><span className="zip-tree-name" title={node.path}>{node.name}</span>
      {node.status !== "upload" && <span className="zip-tree-skip">{SKIP_LABEL[node.status]}</span>}
    </div>)}</>;
}

function Folder({ folder, depth }: { folder: ZipFolderNode; depth: number }) {
  // The top level starts open so the structure is visible at a glance; deeper folders on demand.
  return <details className="zip-tree-folder" open={depth === 0}>
    <summary>
      <Icon name="chevron" /><Icon name="folder" /><span className="zip-tree-name" title={folder.path}>{folder.name}</span>
      <span className="zip-tree-count">{folder.uploadCount ? plural(folder.uploadCount, "file") : "Nothing to upload"}</span>
    </summary>
    <div className="zip-tree-children"><Nodes nodes={folder.children} depth={depth + 1} /></div>
  </details>;
}

type State = { file: File; listing: ZipListing } | { file: File; failed: true } | null;

export function ZipTree({ file }: { file: File }) {
  const [state, setState] = useState<State>(null);
  useEffect(() => {
    let active = true;
    readZipEntries(file)
      .then(entries => { if (active) setState({ file, listing: buildZipTree(entries) }); })
      .catch(() => { if (active) setState({ file, failed: true }); });
    return () => { active = false; };
  }, [file]);
  // A result for an earlier file is ignored rather than cleared, so nothing flashes.
  const current = state?.file === file ? state : null;
  if (!current) return <p className="zip-tree-note" role="status">Reading zip…</p>;
  if ("failed" in current) return <p className="zip-tree-note">The contents of this zip can't be previewed.</p>;
  const { tree, uploadCount, skippedCount } = current.listing;
  return <div className="zip-tree" aria-label={"Contents of " + file.name}>
    <p className="zip-tree-note">
      {uploadCount ? `${plural(uploadCount, "file")} will be uploaded` : "No supported files inside"}
      {skippedCount > 0 && ` · ${skippedCount.toLocaleString()} left out`}
    </p>
    <Nodes nodes={tree} depth={0} />
  </div>;
}
