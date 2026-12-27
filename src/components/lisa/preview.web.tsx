import { useEffect, useState } from "react";
import type { UploadSource } from "@/lib/lisa/api";
export function PdfPreview({
  file,
  page,
}: {
  file: UploadSource | null;
  page: number;
}) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    if (!file) return;
    const next = URL.createObjectURL(file.blob);
    void Promise.resolve().then(() => setUrl(next));
    return () => URL.revokeObjectURL(next);
  }, [file]);
  if (!file || !url) return null;
  return (
    <a
      href={`${url}#page=${page}`}
      target="_blank"
      rel="noreferrer"
      style={{
        color: "#008A04",
        fontFamily: "Inter_600SemiBold",
        fontSize: 13,
      }}
    >
      Open original PDF at page {page} ↗
    </a>
  );
}
