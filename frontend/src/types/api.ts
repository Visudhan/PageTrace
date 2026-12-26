/** Exact contracts of the local FastAPI backend (no invented fields). */

export interface HealthResponse {
  status: string;
}

export interface DocumentRecord {
  document_id: string;
  filename: string;
  size_bytes: number;
  page_count: number;
  empty_pages: number[];
  chunk_count: number;
  status: string;
  created_at: string;
}

export interface DocumentListResponse {
  documents: DocumentRecord[];
}

/** POST /documents returns metadata plus a `chunks` array that the UI discards. */
export interface UploadDocumentResponse extends DocumentRecord {
  duplicate: boolean;
  indexed: boolean;
  index_error?: string;
}

export interface SearchRequest {
  question: string;
  k: number;
  document_ids: string[] | null;
  rerank: boolean;
}

export interface SearchResult {
  chunk_id: string;
  document_id: string;
  filename: string;
  page: number;
  position: number;
  text: string;
  distance: number;
  original_rank: number;
  rank: number;
  rerank_score: number | null;
}

export interface SearchResponse {
  results: SearchResult[];
  reranked?: boolean;
  candidate_count?: number;
  rerank_warning?: string | null;
}
