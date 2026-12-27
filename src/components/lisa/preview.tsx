import { Txt, C } from "@/components/investing/ui";
import type { UploadSource } from "@/lib/lisa/api";
export function PdfPreview({
  file,
  page,
}: {
  file: UploadSource | null;
  page: number;
}) {
  return (
    <Txt size={11} color={C.muted}>
      {file
        ? `Compare page ${page} with the original illustration in your PDF viewer.`
        : "Source pages below belong to the synthetic sample."}
    </Txt>
  );
}
