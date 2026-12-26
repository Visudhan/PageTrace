import { MAX_UPLOAD_BYTES, TIMEOUTS } from "@/lib/constants";
import type {
  DocumentListResponse,
  HealthResponse,
  SearchRequest,
  SearchResponse,
  UploadDocumentResponse,
} from "@/types/api";

import { requestJson } from "./client";
import { ApiError } from "./errors";

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health", {
    timeoutMs: TIMEOUTS.health,
    signal,
  });
}

export function listDocuments(signal?: AbortSignal): Promise<DocumentListResponse> {
  return requestJson<DocumentListResponse>("/api/documents", {
    timeoutMs: TIMEOUTS.documents,
    signal,
  });
}

export function uploadDocument(
  file: File,
  signal?: AbortSignal
): Promise<UploadDocumentResponse> {
  const isPdf =
    file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
  if (!isPdf) {
    return Promise.reject(
      new ApiError("validation", "Only PDF files can be uploaded.")
    );
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return Promise.reject(
      new ApiError("validation", "File exceeds the 10 MB limit. Choose a smaller PDF.")
    );
  }
  if (file.size === 0) {
    return Promise.reject(new ApiError("validation", "The selected file is empty."));
  }

  const body = new FormData();
  body.append("file", file);

  // The backend includes all chunks in its upload response; keep only metadata.
  return requestJson<Record<string, unknown>>("/api/documents", {
    method: "POST",
    body,
    timeoutMs: TIMEOUTS.upload,
    signal,
  }).then((raw): UploadDocumentResponse => ({
    document_id: String(raw.document_id ?? ""),
    filename: String(raw.filename ?? file.name),
    size_bytes: Number(raw.size_bytes ?? file.size),
    page_count: Number(raw.page_count ?? 0),
    empty_pages: Array.isArray(raw.empty_pages) ? (raw.empty_pages as number[]) : [],
    chunk_count: Number(raw.chunk_count ?? 0),
    status: String(raw.status ?? "ready"),
    created_at: String(raw.created_at ?? ""),
    duplicate: Boolean(raw.duplicate),
    indexed: Boolean(raw.indexed),
    ...(typeof raw.index_error === "string" ? { index_error: raw.index_error } : {}),
  }));
}

export function searchDocuments(
  payload: SearchRequest,
  signal?: AbortSignal
): Promise<SearchResponse> {
  return requestJson<SearchResponse>("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    timeoutMs: TIMEOUTS.search,
    signal,
  });
}
