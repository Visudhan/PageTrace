# PageTrace architecture

This document describes the implemented local-first retrieval architecture. It covers four views: complete system, ingestion, retrieval and source inspection, and evaluation. Code references are relative to the repository root.

## 1. Complete system architecture

```mermaid
flowchart LR
    subgraph Browser["React 19 + TypeScript + Vite"]
        UI["Workspace UI<br/>upload, filters, search,<br/>Compare Mode, source view"]
    end
    subgraph API["FastAPI (backend/main.py)"]
        Routes["/health<br/>/documents<br/>/search<br/>/ask"]
        Orchestration["ingest, chunking, embeddings,<br/>retrieval, search_service, reranker"]
    end
    subgraph Local["Local persistent state (data/)"]
        JSON["documents.json<br/>index_state.json<br/>uploads/, chunks/"]
        Chroma[("ChromaDB PersistentClient<br/>cosine vector collection")]
    end
    subgraph CPU["Lazy local CPU models"]
        MiniLM["all-MiniLM-L6-v2<br/>384-d normalized embeddings"]
        Cross["ms-marco-MiniLM-L6-v2<br/>cross-encoder scores"]
    end

    UI -->|"HTTP /api/*"| Routes
    Routes --> Orchestration
    Orchestration --> JSON
    Orchestration --> Chroma
    Orchestration --> MiniLM
    Orchestration --> Cross
```

### Responsibilities

| Layer | Modules | Responsibility |
|---|---|---|
| UI | `frontend/src/components/`, `frontend/src/hooks/`, `frontend/src/api/` | Upload, document selection, search requests, Compare Mode validation, result/source rendering, local theme and session history |
| HTTP | `backend/main.py` | Request validation, status codes, dependency injection for tests |
| Ingestion | `backend/ingest.py`, `backend/chunking.py`, `backend/storage.py` | PDF checks, page extraction, token windows, deterministic IDs, JSON persistence |
| Embeddings | `backend/embeddings.py`, `backend/config.py` | Cached MiniLM snapshot resolution, disabled tokenizer padding/truncation, L2-normalized 384-d vectors |
| Index | `backend/retrieval.py`, `backend/rebuild_index.py` | Chroma explicit-embedding collection, version metadata, document visibility, blue-green rebuild |
| Ranking | `backend/search_service.py`, `backend/reranker.py`, `backend/memory.py` | Single-pool orchestration, pinned cross-encoder CPU inference, RAM preflight, explicit fallback |
| Optional answers | `backend/answers.py`, `backend/citations.py`, `backend/prompts.py`, `backend/llm_provider.py` | Opt-in grounded generation with backend-owned citations; unused by the current UI |

The frontend only calls `/health`, `/documents`, and `/search`. `/ask` is retained as an offline-tested backend capability behind `LLM_ENABLED=0`.

## 2. PDF ingestion, chunking, embedding, and storage

```mermaid
flowchart TD
    A["POST /documents<br/>PDF bytes, 10 MB max"] --> B["Validate %PDF- header,<br/>pypdf readability, encryption"]
    B --> C["Extract text per physical page"]
    C --> D["document_id = SHA-256(file bytes)"]
    D --> E{"Document already stored?"}
    E -->|"Yes"| F["Return duplicate=true<br/>with existing record"]
    E -->|"No"| G["Standalone MiniLM tokenizer<br/>200-token windows, 30-token overlap"]
    G --> H["chunk_id = SHA-256<br/>(document_id, page, position, text)"]
    H --> I["Save original PDF, chunks,<br/>and manifest record"]
    I --> J["Batch MiniLM encoding<br/>normalized 384-d vectors"]
    J --> K["Chroma upsert with chunk_id,<br/>document_id, filename, page, position"]
    K --> L["Verify all chunk IDs present"]
    L --> M["Set status=complete<br/>in index_state.json"]
```

### Key invariants

- Pages are chunked independently; excerpts never cross a page boundary.
- The standalone tokenizer has padding and truncation disabled so 200-token content windows are not silently reduced to 128 tokens.
- Chunk `text` is the exact original extracted substring mapped through tokenizer character offsets. Display cleanup in the frontend never writes back to stored chunks.
- `document_id` deduplicates identical byte content. `chunk_id` makes indexing idempotent across retries.
- A document is searchable only when all its chunk IDs are verified in the active Chroma collection and `index_state.json` records `status: "complete"`.
- Collection metadata includes schema version, model ID/revision, weights and tokenizer SHA-256, distance metric, dimension, and chunk settings. The collection name hashes this metadata so incompatible indexes cannot be mixed silently.

## 3. Query embedding, retrieval, re-ranking, and source inspection

```mermaid
flowchart TD
    Q["Question"] --> V{"256 MiniLM tokens max<br/>and non-empty?"}
    V -->|"No"| E422["HTTP 422; no truncation"]
    V -->|"Yes"| VE["Embed query (384-d normalized)"]
    VE --> F["Allow only completed documents<br/>plus optional document_ids filter"]
    F --> C["Chroma cosine query<br/>k=3 normally, max(10,k) for re-ranking"]
    C --> O["Sort ascending cosine distance<br/>assign original_rank"]
    O --> BR["Baseline top k"]
    O --> RR{"rerank enabled?"}
    RR -->|"No"| RESP["Return results with rank,<br/>original_rank, rerank_score=null"]
    RR -->|"Yes"| CE["Cross-encoder on same candidates<br/>512-token pair budget, passage-only truncation"]
    CE -->|"Success"| FS["Sort descending raw rerank_score<br/>return top k with provenance"]
    CE -->|"Model or memory failure"| WARN["Return baseline top k<br/>reranked=false + rerank_warning"]
    BR --> UI["Result cards: filename, page,<br/>distance, score, rank movement"]
    FS --> UI
    WARN --> UI
    UI --> SRC["Select result heading:<br/>source text first, retrieval details optional"]
```

### Compare Retrieval Mode

Compare Mode uses the same `/search` path with `rerank: true` and `k` between 10 and 20. Because `candidate_k = max(10, k)`, all retrieved candidates are returned. `frontend/src/lib/comparison.ts` reconstructs original order by `original_rank` and final order by `rank`, then checks candidate count, chunk-ID uniqueness, contiguous ranks 1..N, finite scores, `reranked === true`, and absence of warnings. `ComparisonWorkspace.tsx` links passages by `chunk_id` across columns or tabs. A failed or incomplete response never produces a success summary or final ranking claim.

### Source inspection

`ResultCard` is reused in normal and comparison views. It preserves query highlighting, display-only formatting cleanup, expansion, copying of the exact original extracted text, and selection state. Selecting a document heading opens `SourcePanel` on wide screens or a dialog on narrow screens and in Compare Mode; closing restores focus to the originating result. Retrieval metrics are collapsed by default inside source inspection.

## 4. Evaluation methodology

```mermaid
flowchart TD
    M["Frozen manifest + 4 synthetic PDFs<br/>+ 25 questions (dev / heldout)"] --> CHK["Verify hashes, IDs, evidence,<br/>split counts, model revisions"]
    CHK --> ISO["Isolated runtime:<br/>data, Chroma, index state"]
    ISO --> ING["Ingest only manifest PDFs<br/>36 chunks"]
    ING --> W["Warm up models outside timing"]
    W --> R["Retrieve 10 candidates once per question"]
    R --> A["Variant A: baseline<br/>top 3 by cosine distance"]
    R --> B["Variant B: re-ranked<br/>top 3 by cross-encoder score"]
    A --> MET["Hit@1, Hit@3, Candidate Hit@10,<br/>MRR@3, rank deltas, latency, memory"]
    B --> MET
    MET --> OUT["Original timestamped JSON<br/>plus preserved shareable artifacts"]
```

Quality metrics include only the 15 answerable held-out questions. The 3 unanswerable held-out questions are recorded separately without generation or abstention claims. Full run details are in `evaluation/FINAL_EVALUATION.md`, `evaluation/heldout_results.json`, `evaluation/performance_results.json`, and `evaluation/failure_analysis.md`.

## Local data layout

```text
data/
├── documents.json                # one metadata record per document_id
├── index_state.json              # atomic active collection pointer and completion status
├── chroma/                       # Chroma PersistentClient files
├── uploads/<document_id>.pdf     # original bytes
├── chunks/<document_id>.json     # exact extracted chunks
└── tokenizers/tokenizer.json     # fallback copy if no Hugging Face cache exists
```

`RAG_DATA_DIR`, `RAG_CHROMA_DIR`, and `RAG_INDEX_STATE_PATH` override these locations, which is how tests and evaluation isolate runtime state from user data.

## Failure and recovery behavior

- **Interrupted indexing:** deterministic chunk IDs allow upsert retry; incomplete documents remain invisible to `/search`.
- **Failed rebuild:** `backend/rebuild_index.py` builds a new collection and switches the atomic state pointer only after count verification; on failure the temporary collection is removed and the previous index stays active.
- **Cross-encoder unavailable:** RAM preflight or snapshot/inference failure returns baseline results with `reranked: false` and an explicit warning.
- **Compare Mode integrity failure:** incomplete or warned responses are shown as unavailable rather than a false comparison.
- **Backend offline:** frontend shows a dismissible connection error and does not fabricate results.
