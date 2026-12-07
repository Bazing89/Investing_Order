import { MyKnowledgePage } from "./MyKnowledgePage";
// Preserve the original URL without mounting the legacy live document library.
export function DocumentsPage() { return <MyKnowledgePage step="documents" legacyDocuments />; }
