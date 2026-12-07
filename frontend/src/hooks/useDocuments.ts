import { useCallback, useEffect, useRef, useState } from "react";
import { deleteDocument, listDocuments, uploadDocuments } from "../api/documents";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";
import type { DocumentRecord } from "../types";

const message = (error: unknown) => error instanceof Error ? error.message : String(error);

export function useDocuments(ownUploads = false, loadOnMount = true, collection?: string) {
  const run = useAuthenticatedOperation();
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadSummary, setUploadSummary] = useState<string | null>(null);
  const refreshGeneration = useRef(0);

  const refresh = useCallback(async (quiet = false) => {
    const generation = ++refreshGeneration.current;
    if (!quiet) setIsLoading(true);
    try {
      const records = await run(token => collection
        ? listDocuments(token, ownUploads, collection) : listDocuments(token, ownUploads));
      if (generation !== refreshGeneration.current) return;
      setDocuments(records);
      setError(null);
    } catch (error) {
      if (generation === refreshGeneration.current) setError(message(error));
    } finally {
      if (generation === refreshGeneration.current) setIsLoading(false);
    }
  }, [run, ownUploads, collection]);

  useEffect(() => {
    if (loadOnMount) void refresh();
    return () => { refreshGeneration.current++; };
  }, [refresh, loadOnMount]);

  const upload = useCallback(async (files: File[], employeeId?: number) => {
    setIsUploading(true);
    setError(null);
    setUploadSummary(null);
    try {
      const uploaded = await run(token => uploadDocuments(token, files, employeeId, false, collection));
      const uploadedIds = new Set(uploaded.map(document => document.id));
      setDocuments(previous => [...uploaded, ...previous.filter(document => !uploadedIds.has(document.id))]);
      setUploadSummary("Upload complete. Processing starts automatically.");
      // A new generation invalidates lists fetched before this mutation committed.
      // Keep the successful local update even if reconciliation fails.
      await refresh();
      return true;
    } catch (error) {
      setError(message(error));
      return false;
    } finally {
      setIsUploading(false);
    }
  }, [run, refresh, collection]);

  const remove = useCallback(async (id: number) => {
    try {
      await run(token => deleteDocument(token, id));
      setDocuments(previous => previous.filter(doc => doc.id !== id));
      await refresh();
    } catch (error) {
      setError(message(error));
    }
  }, [run, refresh]);

  return { documents, isLoading, isUploading, error, uploadSummary, refresh, upload, remove };
}
