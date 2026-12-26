# PageTrace — Semantic PDF Search with Cross-Encoder Re-ranking

Local-first PDF retrieval that finds relevant passages with semantic embeddings, optionally re-ranks them with a cross-encoder, and shows the exact document and page behind every result.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168.4-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19.3.1-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9.3-3178C6?logo=typescript&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.9.1%2Bcpu-EE4C2C?logo=pytorch&logoColor=white)
![Sentence Transformers](https://img.shields.io/badge/Sentence--Transformers-6.3.0-5B8DEF)
![ChromaDB](https://img.shields.io/badge/ChromaDB-1.5.9-FF6F61)
![Vite](https://img.shields.io/badge/Vite-8.4.6-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-4.3.5-06B6D4?logo=tailwindcss&logoColor=white)

## Project overview

PageTrace runs text extraction, chunking, embedding, vector storage, semantic search, and cross-encoder re-ranking on a local CPU. A user uploads a text-based English PDF, asks a question in their own words, and inspects ranked excerpts with filename, physical page number, original text, cosine distance, rank movement, and cross-encoder score.

The application is designed around verifiable retrieval rather than generated prose:

- **Implemented and tested:** PDF upload and validation, token-aware page chunking, 384-dimensional L2-normalized MiniLM embeddings, persistent ChromaDB vector storage, cosine retrieval, optional CPU cross-encoder re-ranking, document filtering, source inspection, Compare Retrieval Mode, and dark/light themes.
- **Offline-tested only:** an optional `/ask` endpoint with a deterministic extractive mock provider on the frozen development split. This is a pipeline test, not evidence of live LLM answer quality.
- **Opt-in and unverified in this portfolio build:** cloud generation via Gemini (`LLM_ENABLED=0` by default). Live generation tests are gated and were skipped; no live provider was called.
- **Not supported:** scanned/image-only PDFs without OCR, encrypted PDFs, and general document OCR.

System behavior is described in detail in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Design trade-offs are in [`docs/ENGINEERING_DECISIONS.md`](docs/ENGINEERING_DECISIONS.md).

## Problem statement

Keyword search fails when a question uses different wording than a PDF. Dense vector retrieval improves topical matching, but a single similarity score over an entire passage can still rank a related passage above the one that answers a precise condition. PageTrace addresses this with a two-stage local retrieval pipeline: fast cosine search over a small candidate pool, followed by a cross-encoder that reads each question–passage pair together.

Both rankings are preserved so the improvement, or lack of improvement, is inspectable rather than hidden behind a single final list.

## Key features

- Local document processing: PDFs up to 10 MB, SHA-256 deduplication, duplicate detection, and rejection of invalid/encrypted/scanned files.
- Token-aware chunking: 200 content tokens per chunk with 30-token overlap, never crossing a physical page boundary; uses MiniLM's standalone tokenizer with padding/truncation disabled.
- 384-dimensional normalized embeddings from `sentence-transformers/all-MiniLM-L6-v2`.
- Persistent vector storage in ChromaDB with explicit cosine configuration, versioned collection metadata, and atomic index-state switching.
- Semantic search with document filters, a 256-token question limit, and no silent question truncation.
- Cross-encoder re-ranking with `cross-encoder/ms-marco-MiniLM-L6-v2`, pinned snapshot revision, RAM preflight, batch inference, and explicit fallback on model unavailability.
- Source page references with original extracted text, copy, expansion, safe query highlighting, and display-only PDF formatting cleanup that never alters stored text.
- Compare Retrieval Mode: side-by-side original and final rankings from the same one-request candidate pool, linked passage highlighting, movement counts, and measured request latency.
- Reproducible synthetic evaluation with a frozen manifest, isolated runtime directories, Hit@1, Hit@3, Candidate Hit@10, MRR@3, rank-change counts, and performance measurements.
- CPU-only execution; cloud credentials are not required for retrieval.

## Application screenshots

Screenshot files are intentionally not bundled in this repository. A capture checklist and naming convention for portfolio images are maintained in [`docs/screenshots/README.md`](docs/screenshots/README.md). No broken image links or fabricated UI captures are included.

## System architecture

```mermaid
flowchart LR
    subgraph Browser["React + TypeScript UI"]
        UI["Workspace: upload, filters,<br/>search, Compare Mode"]
    end
    subgraph API["FastAPI backend"]
        Routes["/health, /documents, /search, /ask"]
        Services["ingest, chunking, embeddings,<br/>retrieval, search_service, reranker"]
    end
    subgraph Local["Local storage"]
        Files["data/uploads, data/chunks,<br/>documents.json, index_state.json"]
        Chroma[("ChromaDB PersistentClient")]
    end
    subgraph Models["Local CPU models"]
        MiniLM["all-MiniLM-L6-v2<br/>384-d embeddings"]
        CrossEnc["ms-marco-MiniLM-L6-v2<br/>cross-encoder"]
    end

    UI -->|"HTTP /api/*"| Routes
    Routes --> Services
    Services --> Files
    Services --> Chroma
    Services --> MiniLM
    Services --> CrossEnc
```

The frontend calls only `/health`, `/documents`, and `/search`. `/ask` exists in the backend for opt-in generation experiments and is not used by the current UI. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for component responsibilities, state transitions, and data contracts.

## Document ingestion pipeline

```mermaid
flowchart TD
    A["PDF upload (10 MB max)"] --> B["Validate %PDF- header,<br/>readability, encryption"]
    B --> C["pypdf page-by-page text extraction"]
    C --> D["SHA-256 bytes -> document_id"]
    D --> E{"Already stored?"}
    E -->|"Yes"| F["Return duplicate record"]
    E -->|"No"| G["Tokenize each page;<br/>200-token windows, 30-token overlap"]
    G --> H["Deterministic chunk_id = SHA-256(<br/>document_id, page, position, text)"]
    H --> I["Persist original PDF, chunks,<br/>and document metadata"]
    I --> J["Batch-encode chunks with MiniLM<br/>(L2-normalized 384-d vectors)"]
    J --> K["Upsert into Chroma with citation metadata"]
    K --> L["Verify all chunk IDs, then mark<br/>document complete in index_state.json"]
```

Empty pages are logged and skipped; a PDF with no extractable text returns HTTP 422 with an OCR requirement. A failed or interrupted indexing attempt never marks the document `complete`, so `/search` cannot expose partial results.

## Retrieval pipeline

```mermaid
flowchart TD
    Q["Question (<= 256 MiniLM tokens)"] --> VE["Validate question length"]
    VE --> QE["Embed query with MiniLM"]
    QE --> F["Filter to completed,<br/>fully present documents"]
    F --> S["Chroma cosine query<br/>k = 3 normally, 10 for re-ranking"]
    S --> R["Sort by ascending cosine distance<br/>assign original_rank"]
    R --> B["Baseline: top k by original_rank"]
    B --> OUT["Results with filename, page,<br/>text, distance, original_rank, rank"]
```

For re-ranked requests, `search_service.search()` performs **one** candidate retrieval and passes that exact list to the cross-encoder. When re-ranking is disabled, the response shape remains unchanged.

## Cross-encoder re-ranking

```mermaid
flowchart TD
    C["Same 10 retrieved candidates"] --> P["Encode [CLS] question [SEP] passage [SEP]<br/>512-token pair budget"]
    P --> T["Question never truncated;<br/>passage truncated if needed"]
    T --> M["CrossEncoder CPU inference<br/>batch size 2, up to 4 threads"]
    M --> D["Sort by descending raw rerank_score"]
    D --> K["Return top k with original distance,<br/>original_rank, rank, rerank_score"]
    M -.->|"Model unavailable or memory error"| FB["Explicit reranked=false warning;<br/>return cosine baseline"]
```

The cross-encoder compares each question–passage pair jointly instead of comparing two independent vectors. `rerank_score` is a raw relative score, not a calibrated probability or confidence percentage. If free RAM is below `RERANK_MIN_FREE_RAM_MB` (default 512 MiB), the snapshot cannot load, or inference fails under memory pressure, the API returns baseline results with `reranked: false` and an explicit `rerank_warning`.

## Compare Retrieval Mode

Compare Mode requests `10–20` candidates with `rerank: true` from the existing `/search` endpoint. Because the backend retrieves `max(10, k)` candidates once when re-ranking, the returned pool contains both orderings from a single retrieval call.

- The semantic column sorts by `original_rank`; the re-ranked column sorts by `rank`.
- Integrity checks reject incomplete rank sequences, duplicate chunk IDs, missing scores, warnings, or `reranked !== true`.
- Hover, keyboard focus, or selection highlights corresponding passages across both columns by `chunk_id`.
- The summary reports candidates evaluated, promoted/demoted/unchanged counts, and measured request latency.
- Below 1024px, accessible tabs replace side-by-side columns. Source inspection uses a dialog to preserve column width.
- Failed re-ranking is shown as an explicit unavailable state with the semantic list only; no success summary or final ranks are claimed.

See [`frontend/COMPARE_RETRIEVAL.md`](frontend/COMPARE_RETRIEVAL.md) for validation rules and browser checks.

## Evaluation methodology

The frozen synthetic dataset (`phase4-eval-v1`) contains:

- **4 self-written PDFs**, 9 pages each, 34,614 bytes total, regenerated deterministically with fixed metadata date.
- **36 chunks**, one 200-token chunk per non-empty page.
- **25 questions**: 20 answerable (15 held-out) and 5 unanswerable (3 held-out). Paraphrase groups never cross splits.
- `evaluation/manifest.json` records PDF SHA-256 document IDs, chunk counts, question SHA-256, and model revisions. `python -m evaluation.generate_pdfs --check` verifies the frozen files and evidence mappings without rewriting them.

Held-out execution uses an explicit opt-in flag, `python -m evaluation.run --split heldout --allow-heldout`. For each of the 15 answerable questions, the runner retrieves **10 candidates once**, then evaluates:

- **A — baseline:** first three of the cosine-ranked candidates.
- **B — re-ranked:** first three of the cross-encoder ordering of the same candidates.

Relevance requires the expected document ID, physical page, and exact evidence substring. Unanswerable questions are excluded from quality metrics. Model warm-up runs outside timing; data, Chroma storage, and index state are isolated under `evaluation/.runtime/<split>`. Full methodology, pre-execution checks, and raw evidence are in [`evaluation/FINAL_EVALUATION.md`](evaluation/FINAL_EVALUATION.md).

## Benchmark results

Final held-out retrieval benchmark — **15 answerable questions, 4 synthetic PDFs, 36 chunks, identical 10-candidate pools**:

| Metric | Baseline | Re-ranked | Difference |
|---|---:|---:|---:|
| Hit@1 | 12/15 — 80.00% | 15/15 — 100.00% | +3 questions; +20.00 pp |
| Hit@3 | 15/15 — 100.00% | 15/15 — 100.00% | 0 |
| Candidate Hit@10 | 15/15 — 100.00% | 15/15 — 100.00% | 0 |
| MRR@3 | 0.8778 | 1.0000 | +0.1222 |
| Labeled evidence absent from top 10 | 0/15 | 0/15 | 0 |

**Improved: 3 (20%). Unchanged: 12 (80%). Regressed: 0 (0%).**

The 20-percentage-point Hit@1 gain means the cross-encoder moved three already-retrieved correct passages from rank 2 or 3 into rank 1: Q014 (3→1), Q019 (3→1), and Q022 (2→1). Baseline Hit@3 was already 100%, so re-ranking could not improve top-three recall on this set. Raw rankings, distances, scores, and timings are preserved in [`evaluation/heldout_results.json`](evaluation/heldout_results.json); measured examples are in [`evaluation/failure_analysis.md`](evaluation/failure_analysis.md).

**Limitation:** this is a small, self-written synthetic benchmark with short English pages and one labeled evidence passage per answerable question. These are retrieval results on that corpus, **not general accuracy** and not a measure of generative answer quality.

## Performance analysis

Measured on the **development** split only: Intel i5-11400H (6 cores / 12 logical processors), 8 GiB installed RAM, Windows 11, Python 3.11.9, CPU-only inference with 4 PyTorch threads.

**Warm benchmark:** five excluded warm-ups, then 50 searches (10 rounds × 5 answerable development questions) over the four-PDF / 36-chunk corpus:

| Warm operation | Median | P95 |
|---|---:|---:|
| Baseline candidate retrieval (includes query embedding) | 26.12 ms | 28.19 ms |
| Cross-encoder scoring/reordering of 10 candidates | 222.50 ms | 237.95 ms |
| Total re-ranked search | 249.32 ms | 266.15 ms |

P95 uses nearest rank `ceil(0.95 × N)`.

**Process-cold preparation** (one fresh process using cached model files; not reboot-cold or disk-cache-cold):

| Operation | Measured time |
|---|---:|
| Embedding model load, including first framework imports | 5,384.39 ms |
| Cross-encoder load, framework already imported | 223.10 ms |
| PDF processing, all four PDFs | 122.37 ms |
| Document embedding generation, 36 chunks | 790.00 ms |
| Index creation including embeddings | 1,882.38 ms |
| Index creation excluding measured embedding calls | 1,092.38 ms |
| First search after indexing: baseline / re-ranking / total | 31.40 / 231.95 / 263.36 ms |

**Resource consumption:** development peak working set **716.3 MiB**, peak private memory **1,478.4 MiB**; held-out peak working set **719.0 MiB**, peak private memory **1,537.1 MiB**; development vector database **872,612 bytes**. Windows memory readings use process high-water counters. Raw samples are in [`evaluation/performance_results.json`](evaluation/performance_results.json).

**Quality–latency trade-off:** re-ranking delivered a 20-percentage-point Hit@1 gain on the held-out synthetic set at roughly **222.5 ms median** additional scoring time on this CPU. Whether that trade-off is worthwhile depends on whether first-result precision matters more than interactive latency for a given corpus. Warm and process-cold figures are kept separate; component medians do not necessarily sum to the median total.

## Technology stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.11.9, FastAPI, Pydantic, Uvicorn, pypdf, tokenizers |
| Retrieval | sentence-transformers, PyTorch CPU, ChromaDB, NumPy |
| Frontend | React 19, TypeScript 5.9, Vite 8, Tailwind CSS 4, Radix UI primitives |
| Testing | pytest, Vitest, Testing Library, jsdom |
| Evaluation | deterministic self-written PDFs via fpdf2, JSONL questions, SHA-256 manifest |

All Python and npm dependencies are pinned. No new dependency was added in Phases 6.1–7.5.

## Project directory structure

```text
rag-assistant/
├── backend/
│   ├── main.py                 FastAPI routes and request/response models
│   ├── config.py               Central settings and environment variables
│   ├── ingest.py               PDF validation and page extraction
│   ├── chunking.py             Token-aware page chunking, deterministic chunk IDs
│   ├── embeddings.py           Lazy CPU MiniLM loader and normalized encoding
│   ├── storage.py              JSON document/chunk persistence
│   ├── retrieval.py            Chroma index, visibility checks, cosine search
│   ├── reranker.py             Pinned CPU cross-encoder, RAM preflight, pair encoding
│   ├── search_service.py       Single-pool retrieval + optional re-ranking
│   ├── rebuild_index.py        Blue-green vector index rebuild CLI
│   ├── answers.py, citations.py, prompts.py, llm_provider.py
│   │                           Optional grounded-answer pipeline (off by default)
│   └── memory.py, token_limits.py
├── frontend/
│   ├── src/api/                Typed HTTP client and endpoint wrappers
│   ├── src/components/         Layout, search, results, source, comparison UI
│   ├── src/hooks/              Documents, search, history, settings, theme state
│   ├── src/lib/                Comparison validation and display-only passage cleanup
│   ├── src/test/               Vitest + Testing Library suites
│   └── UI_REFINEMENT.md, COMPARE_RETRIEVAL.md
├── evaluation/
│   ├── generate_pdfs.py        Deterministic corpus and manifest builder/checker
│   ├── corpus_content.py, pdfs/, questions.jsonl, manifest.json
│   ├── metrics.py, run.py      Pure metrics and isolated held-out/dev runner
│   ├── final_evaluation.py     Pre-execution verification and performance benchmark
│   ├── FINAL_EVALUATION.md, failure_analysis.md, heldout_results.json,
│   │   performance_results.json, pre_evaluation_verification.json
│   └── results/                Original timestamped local run artifacts (ignored)
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ENGINEERING_DECISIONS.md
│   └── screenshots/README.md  Capture checklist; no fabricated images
├── tests/                      Offline backend and evaluation regression suites
├── requirements.txt            Pinned Python dependencies (CPU PyTorch wheel)
├── .env.example                Optional cloud provider template
├── README.md, PROGRESS.md, RAG_PLAN_V2.md
└── frontend/package.json, frontend/package-lock.json
```

Local runtime folders (`data/`, `.venv/`, `evaluation/.runtime/`, `evaluation/results/`, `.env`, and `*.pdf`) are ignored by `.gitignore`.

## Installation and setup

Verified on **Windows 11 with Python 3.11.9** and **Node 22.21.0 / npm 10.9.4**.

```powershell
# From the repository root
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

`requirements.txt` starts with `--extra-index-url https://download.pytorch.org/whl/cpu` and pins `torch==2.9.1+cpu`, so CPU-only PyTorch is installed from the official CPU wheel index without CUDA.

```powershell
Set-Location frontend
npm ci
```

**Model downloads on a fresh machine:** `sentence-transformers/all-MiniLM-L6-v2` (~87 MB) is downloaded automatically into the Hugging Face cache on first use. Its standalone `tokenizer.json` (~0.45 MB) may be downloaded earlier during chunking if no cache copy exists. The pinned cross-encoder `cross-encoder/ms-marco-MiniLM-L6-v2` revision `233902d25c440f23af6f7d6e94d2946bac0bee0a` (six required files, ~87.6 MiB) is downloaded on first re-ranking. An internet connection is needed once for these public model files or for a pre-populated Hugging Face cache; afterward retrieval works offline. No cloud API key is needed.

## Configuration

Backend settings are read from environment variables or an optional root `.env`:

| Variable | Default | Purpose |
|---|---|---|
| `LLM_ENABLED` | `0` | Cloud generation; must remain `0` for local-only retrieval |
| `RERANK_ENABLED` | `0` | Default re-ranking behavior when `rerank` is omitted |
| `RERANK_BATCH_SIZE` | `2` | Cross-encoder mini-batch size |
| `RERANK_MIN_FREE_RAM_MB` | `512` | Refuse cross-encoder load below this available RAM |
| `EMBEDDING_BATCH_SIZE` | `2` | Chunk embedding batch size |
| `OMP_NUM_THREADS` | `4` | PyTorch CPU threads, capped at 4 |
| `RAG_DATA_DIR` | `data/` | Root for uploads, chunks, manifest, and state |
| `RAG_CHROMA_DIR` | `<RAG_DATA_DIR>/chroma` | ChromaDB persistent directory |
| `RAG_INDEX_STATE_PATH` | `<RAG_DATA_DIR>/index_state.json` | Atomic active-collection pointer |
| `MINILM_TOKENIZER_PATH` | auto | Optional explicit `tokenizer.json` override |

Only copy `.env.example` to `.env` if you explicitly opt into generation. Do not commit `.env` or place credentials in frontend files.

## Running the application

Start the backend from the repository root:

```powershell
$env:LLM_ENABLED = '0'
$env:TOKENIZERS_PARALLELISM = 'false'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Start the frontend in a second terminal:

```powershell
Set-Location frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Vite binds to `127.0.0.1` and proxies `/api` to `http://127.0.0.1:8000`, stripping the prefix. Interactive API documentation is at `http://127.0.0.1:8000/docs`.

Upload a text-based PDF, select results or document filters, and toggle re-ranking or Compare Retrieval Mode. For hosted deployment, serve `frontend/dist` with a same-origin `/api` reverse proxy to FastAPI; the dev proxy is not embedded in production builds.

**Troubleshooting:**

- `422` on upload with "scanned image PDF": the PDF has no extractable text; OCR is required first.
- Re-ranking warning: check the Hugging Face cache/network for the pinned cross-encoder files and confirm at least 512 MiB available RAM. Results fall back to cosine search with an explicit warning.
- `422` on search: the question is empty or exceeds the 256-token MiniLM limit; shorten it rather than relying on truncation.
- Empty results: confirm upload returned `indexed: true` and that document filters include the document.
- Port conflict: ensure ports 8000 and 5173 are free before starting both servers.
- Model import errors after reinstall: confirm `.\.venv\Scripts\python.exe -m pip check` reports no broken requirements.

## API documentation

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Returns `{"status":"ok"}` without loading models |
| `POST` | `/documents` | Multipart `file` upload; returns document metadata, `duplicate`, `indexed`, optional `index_error`, and `chunks` |
| `GET` | `/documents` | Lists documents; `?include_chunks=true` adds chunk arrays |
| `POST` | `/search` | Local semantic search with optional cross-encoder re-ranking |
| `POST` | `/ask` | Optional grounded-answer pipeline; disabled by default (`LLM_ENABLED=0`) and unused by the UI |

`POST /search` body:

```json
{"question": "What prevents a minority partition from committing writes?", "k": 3, "rerank": true}
```

- `question`: required, non-empty, at most 256 MiniLM tokens including special tokens.
- `k`: 1–20, default 3.
- `document_ids`: optional ID allowlist; `[]` returns `{"results": []}`.
- `rerank`: optional boolean; `false` by default (matching `RERANK_ENABLED=0`).

Each result includes `chunk_id`, `document_id`, `filename`, `page`, `position`, `text`, cosine `distance`, `original_rank`, `rank`, and `rerank_score` (`null` when unavailable). With `rerank: true`, the response also includes `reranked`, `candidate_count`, and `rerank_warning`. Re-ranking retrieves up to `max(10, k)` candidates once and reorders them by descending raw `rerank_score`. On expected model failure it returns baseline results with `reranked: false` and a warning.

`POST /ask` accepts `question`, `document_ids`, `rerank` (default `true`), and `context_passages` (1–5, default 3). When `LLM_ENABLED=0`, it returns retrieved passages with `provider_unavailable`; no encrypted connection or external call is made. Generation is not verified in this project's held-out evaluation.

## Running tests

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

From `frontend/`:

```powershell
npm test -- --run
npm run typecheck
npm run build
```

Verified offline totals: **61 backend tests passed, 2 live tests skipped**; **63 frontend tests passed**; **124 passing tests total**. TypeScript check, production build, and `pip check` passed. Build gzip sizes: **170.51 kB main JS**, **0.95 kB lazy inspection JS**, **8.76 kB CSS**. Default tests use isolated temporary storage and injected mock providers; they make no network calls and never touch private PDFs. Run pytest without xdist because model loading is cached once per process.

## Reproducing evaluation

```powershell
# Verify frozen corpus, PDF hashes, evidence mappings and metadata
.\.venv\Scripts\python.exe -m evaluation.generate_pdfs --check

# Pre-execution verification record (writes evaluation/pre_evaluation_verification.json)
$env:LLM_ENABLED = '0'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -m evaluation.final_evaluation preflight

# Development-only performance benchmark (writes evaluation/performance_results.json)
.\.venv\Scripts\python.exe -m evaluation.final_evaluation benchmark

# Final held-out retrieval evaluation — explicit opt-in; produces one timestamped artifact
.\.venv\Scripts\python.exe -m evaluation.run --split heldout --allow-heldout
```

The preflight and benchmark scripts refuse to overwrite existing `evaluation/pre_evaluation_verification.json` or `evaluation/performance_results.json`; move those files aside before regenerating them. The held-out runner writes a new timestamped file in `evaluation/results/`, and the original output is preserved byte-for-byte as [`evaluation/heldout_results.json`](evaluation/heldout_results.json). Do not rerun or tune against held-out questions when evaluating a future system change; freeze a new independent test set instead. Detailed methodology and limits are in [`evaluation/FINAL_EVALUATION.md`](evaluation/FINAL_EVALUATION.md) and [`evaluation/failure_analysis.md`](evaluation/failure_analysis.md).

## Engineering decisions

Architecture and implementation trade-offs are documented in [`docs/ENGINEERING_DECISIONS.md`](docs/ENGINEERING_DECISIONS.md), covering model selection, chunk sizing, cosine distance, deterministic IDs, interrupted-index recovery, lazy CPU inference, and frozen-split leakage prevention. None of the fixed parameters are claimed to be experimentally optimized.

## Limitations

- Retrieval only on the current UI; cloud generation is off by default and live answer quality is unverified.
- Re-ranking cannot recover relevant evidence missing from its 10 candidates; no miss occurred in this particular held-out run.
- The frozen benchmark uses 4 synthetic PDFs, 36 short clean chunks, and 15 answerable held-out questions. It does not establish general accuracy.
- Scanned or image-only PDFs require external OCR; encrypted PDFs are rejected.
- CPU re-ranking adds roughly 222.5 ms median latency and material process memory usage.
- Questions longer than 256 MiniLM tokens return `422`; passages over the 512-token cross-encoder pair budget are truncated while questions are not.
- Cross-encoder scores are relative ordering signals, not calibrated confidence values.
- Headless Edge was used for UI checks at 375/768/1366/1920px; physical mobile devices, Safari, Firefox, and screen readers remain unverified.

## Future improvements

- Evaluate on a new, independently frozen corpus with realistic documents, OCR, tables, and multi-paragraph evidence.
- Benchmark larger collections, concurrent requests, and reboot-cold startup.
- Explore recall improvements for candidate generation using development data only.
- If generation is enabled later, run human-verified citation and abstention evaluation separately from retrieval metrics.

## Author

PageTrace was built as an AI Engineering portfolio project by the repository owner. For verification history, measured results, and phase-by-phase evidence, see [`PROGRESS.md`](PROGRESS.md).
