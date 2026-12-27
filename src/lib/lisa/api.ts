import { fetch } from "expo/fetch";
const base = (
  process.env.EXPO_PUBLIC_LISA_API_URL || "https://raosrendezvous.com"
).replace(/\/$/, "");
export async function lisaRequest<T>(
  path: string,
  options: {
    method?: string;
    token?: string;
    body?: FormData | Record<string, unknown>;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const form = options.body instanceof FormData;
  const response = await fetch(`${base}/api/lisa/${path}`, {
    method: options.method ?? "POST",
    signal: options.signal,
    headers: {
      ...(options.token
        ? { Authorization: `Bearer ${options.token}` }
        : { "Content-Type": "application/json" }),
      ...(!form ? { "Content-Type": "application/json" } : {}),
    },
    body: options.body
      ? form
        ? (options.body as FormData)
        : JSON.stringify(options.body)
      : undefined,
  });
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      result.error || "LISA is unavailable. Please try again when connected.",
    );
  return result as T;
}
export interface UploadSource {
  name: string;
  size: number;
  blob: Blob;
  release?: () => void;
}
export function validateUpload(file: UploadSource) {
  if (
    !/\.pdf$/i.test(file.name) ||
    (file.blob.type && file.blob.type !== "application/pdf")
  )
    throw new Error(
      "Choose a PDF illustration. Other file types are not supported.",
    );
  if (file.size <= 0 || file.size > 25 * 1024 * 1024)
    throw new Error("Choose a nonempty PDF no larger than 25 MB.");
}
