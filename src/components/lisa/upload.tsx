import * as DocumentPicker from "expo-document-picker";
import { File, Paths } from "expo-file-system";
import { Button } from "@/components/investing/ui";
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
  return (
    <Button
      secondary
      disabled={disabled}
      onPress={() => {
        void (async () => {
          try {
            const result = await DocumentPicker.getDocumentAsync({
              type: "application/pdf",
              copyToCacheDirectory: true,
              multiple: false,
            });
            if (result.canceled) return;
            const asset = result.assets[0],
              file = new File(asset.uri);
            onPick({
              name: asset.name,
              size: asset.size ?? file.size,
              blob: file,
              release: () => {
                if (file.uri.startsWith(Paths.cache.uri) && file.exists)
                  file.delete();
              },
            });
          } catch {
            onError("Could not open the file picker. Please try again.");
          }
        })();
      }}
    >
      Choose PDF illustration
    </Button>
  );
}
