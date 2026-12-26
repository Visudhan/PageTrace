# Engineering decisions

This document explains why the current PageTrace implementation uses specific models, parameters, and failure strategies. These are **design choices for a small CPU-only local system**, not experimentally optimized hyperparameters. No grid search or ablation was performed to tune these values.

## Why MiniLM (`all-MiniLM-L6-v2`)?

`sentence-transformers/all-MiniLM-L6-v2` produces 384-dimensional normalized embeddings with a compact model snapshot (~87 MB). That size keeps first-load time and RAM acceptable on an 8 GiB CPU-only Windows machine while providing useful semantic matching for short English passages. Its standalone tokenizer also supports exact token offsets, which lets chunking map token windows back to original character substrings.

Trade-off: a six-layer bi-encoder is less precise on fine-grained wording than larger or heavier models, and it is English-oriented. The cached snapshot revision used in evaluation is `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; the code records the actual resolved revision and file hashes rather than hardcoding a weights URL. On an empty cache, the model downloads once through `huggingface_hub`.

A tokenization pitfall drove an explicit guard: the cached `tokenizer.json` enables padding and truncation at 128 tokens. Both are disabled on the tokenizer used for chunking and embedding so 200-token chunks are not silently cut down.

## Why ChromaDB?

ChromaDB's `PersistentClient` provides local persistent vector storage, metadata filtering by `document_id`, and cosine HNSW indexing without running a separate database service. Explicit embeddings are supplied by our own MiniLM code and Chroma's built-in embedding function is disabled, preventing an unintended second model or ONNX download.

Trade-off: Chroma adds a Python dependency and SQLite/HNSW files on disk, but it keeps setup simple for a single-user desktop app. A versioned collection name derived from schema/model/chunking metadata prevents incompatible vectors from being queried together.

## Why cosine distance?

Embeddings are L2-normalized, so cosine distance equals `1 - cosine_similarity` and ranges from 0 (identical direction) to 2 (opposite direction). Direction-based similarity is appropriate for sentence-level semantic matching where vector magnitude carries little extra meaning, and smaller-is-closer is simple to inspect and explain.

Trade-off: cosine distance ignores magnitude, and raw distances are not calibrated probabilities or accuracy scores. They are comparable within the same model and index revision only.

## Why 200-token chunks and 30-token overlap?

The 200-token window keeps each passage small enough for precise citation while fitting comfortably inside MiniLM's 256-token maximum sequence length including special tokens. Chunks are created per physical page so every result can point to an exact page and original excerpt.

The 30-token overlap reduces the chance that a relevant sentence spanning a window boundary is split without context. Because `200 > 30`, sliding windows always advance. These values were chosen for token-budget safety and citation granularity, **not** tuned by held-out experiments.

Trade-off: more chunks and redundant text increase storage and re-ranking work slightly. Queries requiring evidence across several non-adjacent pages remain a limitation of single-passage retrieval.

## Why cross-encoder re-ranking?

A bi-encoder embeds question and passage separately, which is fast but can miss precise phrasing. A cross-encoder reads the question and passage together and outputs a relevance score for the pair. `cross-encoder/ms-marco-MiniLM-L6-v2` at pinned revision `233902d25c440f23af6f7d6e94d2946bac0bee0a` is small enough for CPU inference (~87.6 MiB of required files).

On the frozen 15-question held-out set, this changed Hit@1 from **80% to 100%** by moving three correct passages into first place, with no regressions. That is evidence for this specific synthetic benchmark only.

Trade-off: the measured median re-ranking stage adds **222.50 ms** over 10 candidates on the development CPU. Raw scores are relative ordering signals, not calibrated confidence. On expected model failure the system returns baseline results with an explicit `rerank_warning`.

## Why retrieve 10 candidates?

`RERANK_CANDIDATE_COUNT = 10` gives the cross-encoder a small, bounded set to rescore while keeping CPU latency predictable. When re-ranking is requested, the backend retrieves `max(10, k)` candidates **once** and passes that exact list to the cross-encoder; both Compare Mode rankings therefore come from the same candidate pool.

Compare Mode requests `k = 10–20` specifically because a normal top-3 response would discard most of the candidate pool and make the original ranking impossible to reconstruct. Pair budget is 512 tokens: the question is never silently truncated, while passages are truncated when necessary.

Trade-off: re-ranking cannot recover an evidence passage that cosine retrieval failed to include among the 10 candidates. In the final held-out run, Candidate Hit@10 was 100%, so this ceiling was not reached; it remains a real limitation on harder corpora.

## Why CPU-only inference?

PageTrace is intended to run locally without GPU hardware, cloud services, or API keys. Both models are loaded with `device="cpu"` and `torch.inference_mode()`; `torch.cuda.is_available()` is false on the target hardware. PyTorch is installed from the official CPU wheel index (`torch==2.9.1+cpu`).

Trade-off: cross-encoder latency is noticeably higher than GPU inference, and process memory peaks around 719 MiB working set / 1,537 MiB private memory in the held-out run on an 8 GiB machine. A RAM preflight (`RERANK_MIN_FREE_RAM_MB`, default 512) refuses to load the cross-encoder when memory is low instead of terminating the process.

## Why lazy model loading?

`/health`, document listing, and basic server startup do not import or load PyTorch models. `get_embedding_model()` and `get_cross_encoder()` load once per process on first use and are cached with `lru_cache`.

Trade-off: the first request that needs a model pays model-import and load latency (measured 5,384.39 ms for embedding framework/model load in one fresh process using cached files, plus 223.10 ms for cross-encoder load once frameworks were imported). This is preferable to slowing startup and consuming hundreds of megabytes for users who only inspect their library.

## Why deterministic chunk IDs?

`chunk_id` is SHA-256 over `document_id`, page, position, and exact excerpt text. `document_id` is SHA-256 over the uploaded PDF bytes.

This gives:

- Idempotent upserts when ingestion is retried after interruption.
- Stable citation identity across restarts.
- Duplicate upload detection without storing a second copy.
- Simple verification that every expected chunk is present in Chroma before marking a document complete.

Trade-off: changing chunking parameters or text changes the chunk IDs, so the vector collection metadata version changes and a rebuild is required.

## How interrupted indexing is recovered

1. Upload saves PDF bytes, chunks, and a `ready` document record.
2. `index_document()` upserts chunk batches with deterministic IDs and verifies all IDs exist in Chroma.
3. Only then does `index_state.json` record `status: "complete"` for that document.
4. `indexed_document_ids()` re-checks that all chunk IDs are present in the active collection before allowing a document into `/search` filters.

If the process crashes mid-upload or mid-index, retrying the upload or calling `python -m backend.rebuild_index` reuses the same IDs and completes the work. Partial documents never appear in search results. Blue-green rebuild builds a separate collection and switches the atomic pointer only after count verification; on failure the previous working index remains active.

## How the frozen evaluation prevents leakage

`evaluation/generate_pdfs.py` deterministically builds four self-written PDFs and `evaluation/manifest.json` from `evaluation/corpus_content.py` and `evaluation/questions.jsonl`. The manifest records PDF SHA-256 IDs, chunk counts, question SHA-256, evidence, and model revisions; `--check` verifies that files and mappings still match without rewriting them.

- **Dev split:** 5 answerable + 2 unanswerable questions for debugging and performance benchmarking.
- **Held-out split:** 15 answerable + 3 unanswerable questions, locked until Phase 7 and run once with explicit `--allow-heldout` authorization.
- Paraphrase groups never cross splits, preventing near-duplicate leakage between development and test questions.
- Evaluation sets `RAG_DATA_DIR`, `RAG_CHROMA_DIR`, and `RAG_INDEX_STATE_PATH` under `evaluation/.runtime/<split>` and ingests only manifest PDFs, never user data.
- The runner retrieves 10 candidates once per question and uses that identical list for baseline and re-ranked comparisons.

No questions, expected answers, evidence labels, chunking parameters, or ranking algorithms were modified after evaluation. No tuning was performed against held-out results. The original timestamped output is preserved and copied unchanged to `evaluation/heldout_results.json`.

## Honest scope of these choices

The system demonstrates a reproducible local retrieval workflow on a small synthetic corpus. Its parameters were selected for CPU practicality, token safety, and citation verifiability. They have **not** been shown to be optimal for real PDFs, large collections, non-English text, OCR noise, or production concurrency.
