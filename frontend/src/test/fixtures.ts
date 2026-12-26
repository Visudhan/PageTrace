import type {
  DocumentRecord,
  SearchResponse,
  UploadDocumentResponse,
} from "@/types/api";

export const documentA: DocumentRecord = {
  document_id: "doc-a",
  filename: "database-notes.pdf",
  size_bytes: 24_576,
  page_count: 4,
  empty_pages: [],
  chunk_count: 9,
  status: "ready",
  created_at: "2026-12-24T10:00:00+00:00",
};

export const documentB: DocumentRecord = {
  document_id: "doc-b",
  filename: "systems-spec.pdf",
  size_bytes: 18_432,
  page_count: 3,
  empty_pages: [2],
  chunk_count: 6,
  status: "ready",
  created_at: "2026-12-24T10:01:00+00:00",
};

export const uploadSuccess: UploadDocumentResponse = {
  ...documentA,
  duplicate: false,
  indexed: true,
};

export const uploadDuplicate: UploadDocumentResponse = {
  ...documentA,
  duplicate: true,
  indexed: true,
};

export const baselineResponse: SearchResponse = {
  results: [
    {
      chunk_id: "doc-a:0",
      document_id: "doc-a",
      filename: "database-notes.pdf",
      page: 2,
      position: 0,
      text: "Atomicity means all operations of a transaction complete or none take effect.",
      distance: 0.3184,
      original_rank: 1,
      rank: 1,
      rerank_score: null,
    },
    {
      chunk_id: "doc-b:1",
      document_id: "doc-b",
      filename: "systems-spec.pdf",
      page: 1,
      position: 1,
      text: "Quorum commits require agreement from a majority of replicas.",
      distance: 0.4127,
      original_rank: 2,
      rank: 2,
      rerank_score: null,
    },
  ],
};

export const rerankedResponse: SearchResponse = {
  results: [
    {
      ...baselineResponse.results[1],
      original_rank: 2,
      rank: 1,
      rerank_score: 6.2143,
    },
    {
      ...baselineResponse.results[0],
      original_rank: 1,
      rank: 2,
      rerank_score: 4.1021,
    },
  ],
  reranked: true,
  candidate_count: 10,
  rerank_warning: null,
};

export const rerankFallbackResponse: SearchResponse = {
  ...baselineResponse,
  reranked: false,
  candidate_count: 10,
  rerank_warning: "Re-ranking unavailable: model weights not cached",
};
