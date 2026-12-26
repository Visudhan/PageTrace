import { useCallback, useEffect, useState } from "react";

import { listDocuments, uploadDocument } from "@/api/endpoints";
import { isCancellationError } from "@/api/errors";
import type { DocumentRecord, UploadDocumentResponse } from "@/types/api";

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [indexIssues, setIndexIssues] = useState<Record<string, string>>({});

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try {
      const response = await listDocuments(signal);
      setDocuments(response.documents);
      setError(null);
    } catch (err) {
      if (isCancellationError(err)) return;
      setError(err instanceof Error ? err.message : "Could not load documents.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  const upload = useCallback(
    async (file: File): Promise<UploadDocumentResponse> => {
      setUploading(true);
      try {
        const result = await uploadDocument(file);
        setIndexIssues((current) => {
          const next = { ...current };
          if (result.index_error) next[result.document_id] = result.index_error;
          else delete next[result.document_id];
          return next;
        });
        await refresh();
        return result;
      } finally {
        setUploading(false);
      }
    },
    [refresh]
  );

  return { documents, loading, uploading, error, indexIssues, refresh, upload };
}
