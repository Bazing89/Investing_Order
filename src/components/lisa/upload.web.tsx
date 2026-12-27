import { useRef, useState } from "react";
import { Button, C, Txt } from "@/components/investing/ui";
import type { UploadSource } from "@/lib/lisa/api";
export function PdfUpload({
  onPick,
  onError,
  disabled,
}: {
  onPick: (file: UploadSource) => void;
  onError: (error: string) => void;
  disabled: boolean;
}) {
  const input = useRef<HTMLInputElement>(null),
    [drag, setDrag] = useState(false);
  function choose(files: FileList | null) {
    if (disabled) return;
    if (!files || files.length !== 1) {
      onError("Choose one PDF illustration at a time.");
      return;
    }
    const file = files[0];
    onPick({ name: file.name, size: file.size, blob: file });
  }
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        choose(e.dataTransfer.files);
      }}
      style={{
        padding: 24,
        border: `1px dashed ${drag ? C.green : C.line}`,
        borderRadius: 12,
        background: drag ? "#EBFCEB" : "#F7F8FA",
        display: "grid",
        gap: 12,
      }}
    >
      <Txt weight="600">Drop your illustration here</Txt>
      <Txt size={12} color={C.muted}>
        One PDF · up to 25 MB · 120 pages
      </Txt>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        aria-label="Upload PDF illustration"
        disabled={disabled}
        style={{ display: "none" }}
        onChange={(e) => {
          choose(e.currentTarget.files);
          e.currentTarget.value = "";
        }}
      />
      <Button
        secondary
        disabled={disabled}
        onPress={() => input.current?.click()}
      >
        Choose PDF illustration
      </Button>
    </div>
  );
}
