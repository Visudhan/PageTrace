# Progress

## Current phase: Phases 7.4–7.5 complete — portfolio documentation

Plan followed: `RAG_PLAN_V2.md`; scoped to the user's Phase 7.1–7.5 instructions. Cloud generation remains disabled. No commit or push.

### Phase 7.4–7.5 documentation

- Rewrote `README.md` as the portfolio entry point with all 27 requested sections, accurate version badges (no CI/deploy/coverage/license/build badges), implemented vs offline-tested vs unverified scope, measured held-out and warm performance numbers, and a no-broken-image screenshots checklist.
- Added `docs/ARCHITECTURE.md` with four GitHub-compatible Mermaid diagrams (complete system, ingestion, query/re-rank/source inspection, evaluation) plus module responsibilities, local data layout and failure/recovery behavior.
- Added `docs/ENGINEERING_DECISIONS.md` covering all 12 requested decisions and honest trade-offs; no parameter is claimed to be experimentally optimized.
- Added `docs/screenshots/README.md` with an eight-view capture checklist; no fabricated or broken screenshot links.
- Verified all relative links across documentation, Mermaid block syntax, filenames/directory structure, documented commands against source files, benchmark figures against `evaluation/heldout_results.json` and `evaluation/performance_results.json`, and absence of personal Windows paths, private document references or secrets.
- No application code, retrieval algorithm, frozen dataset, evaluation results or cloud flag was changed; held-out evaluation was not rerun.

### Historical Phase 7.1–7.3 verification

Plan followed: `RAG_PLAN_V2.md`, scoped by the user's Phase 7.1–7.3 instructions to retrieval evaluation, performance benchmarking and failure analysis. Cloud generation remains disabled. No commit or push. Phase 7.4 has not started.

### Phase 7.1–7.3 verification and actual results

- Before held-out execution: frozen manifest rebuilt and matched; all PDF hashes/document IDs/evidence mappings, model revisions/hashes, split counts and disjoint paraphrase groups verified. Configuration recorded in `evaluation/pre_evaluation_verification.json`. Pre-execution regressions: 63 frontend and 56 backend passed, two live tests skipped.
- Added explicit `--allow-heldout` authorization to the existing evaluation runner and retained full candidate lists/scores. No dataset, chunking or ranking changes.
- Executed held-out retrieval **once**, using one ten-candidate retrieval per question for both variants. Fifteen answerable questions: baseline Hit@1 **12/15 (80%)**, re-ranked **15/15 (100%)**; both Hit@3 and Candidate Hit@10 **15/15 (100%)**. MRR@3 **0.877778 → 1.000000**.
- Relevant ranks improved for **3/15 (20%)**: Q014 3→1, Q019 3→1, Q022 2→1. **12/15 (80%) unchanged**, **0 regressions**, **0 labeled evidence mappings missing from top ten**.
- Three unanswerable questions are excluded from retrieval metrics. No answer-generation/abstention quality claim, live provider test or cloud call.
- Preserved original `evaluation/results/heldout_20261226T124037Z.json`; `evaluation/heldout_results.json` is byte-identical, SHA-256 `2fee4b10cfd34f0d0039dc8d172e497657c579e635bd31ffb43b423234c45f70`. Independently recomputed evidence ranks and verified identical candidate ID sets.
- Development performance only: 50 warm searches (ten rounds over five questions), after five excluded warmups. Median/P95: baseline **26.12/28.19 ms**, cross-encoder **222.50/237.95 ms**, total **249.32/266.15 ms**. P95 uses nearest rank.
- Fresh-process cached-weight loading: embedding/framework **5,384.39 ms**, cross-encoder **223.10 ms**. PDF processing **122.37 ms**, document embeddings **790.00 ms**, indexing inclusive/exclusive of embeddings **1,882.38/1,092.38 ms**. One cold-process observation; no reboot or disk-cache flush.
- Hardware confirmed: Intel i5-11400H, six cores/12 logical processors, 8 GiB installed RAM, Windows 11, Python 3.11.9, CPU-only/four threads.
- Development peak working set/private memory **716.3/1,478.4 MiB**; held-out peaks **719.0/1,537.1 MiB**. Development vector database **872,612 bytes**. Raw samples are in `evaluation/performance_results.json`.
- Reports: `evaluation/FINAL_EVALUATION.md` and `evaluation/failure_analysis.md`, including actual examples, scores, metric definitions, resource accounting and limitations.
- Final offline regression checks: **61 backend passed, 2 live skipped** (44.33s); **63 frontend passed** (12.88s), **124 passing tests total**. Five added tests cover held-out authorization, frozen-manifest enforcement, invalid splits, nearest-rank P95 and artifact overwrite prevention; they do not execute held-out queries.
- One frontend history test hit its 5-second timeout during concurrent backend/build checks; the entire unchanged frontend suite passed when rerun alone. No timeout relaxation or application change.
- TypeScript (via `tsc --noEmit` in build), production build and **pip check passed**. Build gzip: main JS 170.51 kB, lazy inspection JS 0.95 kB, CSS 8.76 kB.
- Final manifest remains identical. Shareable report scans found no credentials or personal absolute paths; candidate document IDs all belong to the synthetic manifest. Git's shareable file listing excludes private PDFs, `.env` and local databases.
- No held-out tuning or repeat run. No Phase 7.4 work. Findings demonstrate this small synthetic query-held-out benchmark, not general accuracy or live LLM quality.

### Historical Phase 6.2 verification

- Normal Search / Compare Retrieval mode selector, full-pool 10–20 candidate controls and one re-ranked `/search` request. Existing backend candidate-pool and ranking algorithms/contracts are unchanged.
- Original/final columns reconstructed from `original_rank` / `rank`; candidate-count, ID uniqueness, rank coverage and score validation prevent incomplete comparisons.
- Shared Phase 6.1 cards retain formatting, query highlights, expansion, copying and source access. Both ranks and readable raw metrics appear in comparison mode.
- Corresponding passages highlight on hover, keyboard focus and selection. Mobile/tablet use accessible ranking tabs; comparison source inspection uses a dialog to preserve column space.
- Summary includes evaluated candidates, promoted/demoted/unchanged counts and actual request latency. Re-ranking failure shows semantic fallback only, without final ranks or success counts.
- Mode switching cancels pending work and clears stale results. Normal settings are retained; history can distinguish/reopen comparisons.
- **63 frontend tests passed** (8 files, 11.27s), including 17 new comparison cases. **56 backend tests passed, 2 skipped** (61.96s), including four new single-retrieval/rank-preservation/fallback contract tests.
- **TypeScript and production build passed.** Gzip sizes: main JS **170.51 kB**, lazy inspection JS **0.95 kB**, CSS **8.75 kB**. No new dependencies.
- Headless Edge: **40 screenshots** at 375/768/1366/1920px, light/dark. Checked comparison layout, corresponding hover, keyboard tabs, source open/close/focus restoration, explicit fallback, empty state and normal-mode restoration. No root/workspace/dialog horizontal overflow; representative screenshots visually reviewed.
- Browser responses were synthetic fixtures; backend contract tests separately verify single retrieval against the existing orchestrator. Physical touch devices, Safari/Firefox and screen readers remain unverified.
- Full implementation/verification notes: `frontend/COMPARE_RETRIEVAL.md`. Stopped after Phase 6.2; no held-out evaluation.

### Historical Phase 6.1 verification

- Compact responsive search; centered welcome/upload area; suggested searches after upload.
- Result heading/page hierarchy, safe whole-term highlighting, Expand/Collapse, original-text copying, selected state and rank movement.
- Read-only PDF/chunk investigation identified OpenSymbol list artifacts U+F097, U+F0A1, U+F0F7 and U+F0E6. Display-only normalization maps these at line starts and conservatively joins prose wraps; original-text view/copy remains available.
- Source-first panel, collapsed Retrieval Details, readable metric labels, unavailable metrics hidden, no empty panel; source can be reopened from its result. Keyboard focus restoration added.
- Info/success banners expire after four seconds; errors/warnings retain manual dismissal. New searches clear stale banners.
- **46 frontend tests passed** (7 files, 14.39s). **TypeScript and production build passed**. **52 backend tests passed, 2 skipped** (39.37s).
- Build gzip sizes: main JS **168.44 kB**, lazy inspection JS **0.95 kB**, CSS **8.62 kB**.
- Installed headless Edge: **45 screenshots** across 375/768/1366/1920px, light/dark, empty/uploaded homepage, results, source, details and mobile/tablet navigation. No root/workspace/dialog horizontal overflow. Representative screenshots visually reviewed; keyboard Enter/Escape, Tab, focus restoration and Expand verified through browser input events.
- Browser fixtures used synthetic responses. Physical touch devices, Safari/Firefox, screen readers and OS file-picker dialogs remain unverified. Full details: `frontend/UI_REFINEMENT.md`.

### Historical Phase 6 verification

- React/TypeScript/Vite/Tailwind, shadcn primitives, Lucide icons and restrained Framer Motion transitions; exact-pinned dependencies and lockfile.
- Upload picker/drop zone, 10 MB validation, duplicate/indexing notices, multi-document filters, configurable k, re-ranking toggle/fallback, source inspection, raw ranking metrics, history, themes and responsive dialogs.
- Native Fetch API with typed contracts, cancellation, timeouts, human-readable errors, and Vite `/api` proxy. Only `/health`, `/documents`, and `/search` are used.
- Frontend: **37 passed across 6 test files**; production build includes TypeScript checking. Bundle: approximately **168.56 kB gzip main JS**, **0.93 kB lazy inspection JS**, **8.70 kB CSS**.
- Backend regression gate: **52 passed, 2 skipped in 72.60s**. Frozen fixture check: **36 chunks, 25 questions, 34614 PDF bytes**.
- Live HTTP smoke: Vite HTML and proxy health; initially empty library; synthetic PDF upload/indexing; duplicate; listing; filtered baseline search; real CPU re-ranking; empty selection. Used isolated `RAG_DATA_DIR` under the approved temporary directory, with `LLM_ENABLED=0`; both smoke servers were stopped afterward.
- Playwright deferred by user. jsdom tests cover mobile navigation/source dialogs, not actual CSS layout. Manual browser visual review at desktop/mobile widths remains pending.
- History is session-only by default; optional persistence contains questions and filter metadata only.
- Phase 7 and held-out evaluation have not started.

### Historical Phase 4 record

### Earlier phase summary

- **Phase 1 (COMPLETE):** Python 3.11.9 `.venv`, FastAPI `GET /health` → `{"status":"ok"}`, `tests/test_health.py`, pinned `requirements.txt`, clean-environment verification, `.gitignore`, `README.md`.
- **Phase 2 (COMPLETE):** `POST /documents`, `GET /documents`, `pypdf` page-by-page extraction, standalone tokenizer 200/30 chunking, deterministic SHA-256 chunk IDs, JSON persistence under ignored `data/`, synthetic PDF fixtures, 12 tests passing with zero warnings, clean-env reproducibility.
- **Phase 3 (COMPLETE):** Lazy CPU `sentence-transformers/all-MiniLM-L6-v2` embeddings (revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, cached ~87.3 MB), explicit cosine Chroma `PersistentClient`, atomic `data/index_state.json`, blue-green `python -m backend.rebuild_index`, `POST /search`, 20 tests passing in 26.52s (`52.59s` clean venv), zero warnings, live single-worker Uvicorn check; documented measured example `DBMS_PAGES` page 2 distance `0.646388` and 15-chunk paraphrased rankings.
- **Deprecation fix before Phase 2:** Installed `httpx2==2.18.2` and removed `httpx`/`httpcore`/`certifi`; `starlette.testclient` prefers `httpx2`, removing `StarletteDeprecationWarning`.

### Phase 4 dependency gate and model download

- Preflight: `git status --short` showed only untracked files, `py -3.11 --version` → `Python 3.11.9`, existing `pytest -q` → `20 passed in 25.14s`, `pip check` → `No broken requirements found.`, dependency dry-run → `planned installs: 0`, `changed: []`. RAM 7.74 GB total / 1.35 GB free; disk C: 94.32 GB free.
- Downloaded only 6 required files at pinned revision `233902d25c440f23af6f7d6e94d2946bac0bee0a` using `allow_patterns`: **91.82 MB (87.56 MiB)** in **10.48s**; `model.safetensors` 90,870,598 bytes, SHA-256 `821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae`; `tokenizer.json` SHA-256 `d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66`. Snapshot: `<HF_HOME>/hub/models--cross-encoder--ms-marco-MiniLM-L6-v2/snapshots/233902d25c440f23af6f7d6e94d2946bac0bee0a`. Disk C: free 94.23 GB after download.
- Real inference smoke **before API integration**: `CrossEncoder(..., device="cpu", local_files_only=True)`, `BertTokenizer` `model_max_length=512`, `max_position_embeddings=512`, backend truncation/padding `None`, `torch.get_num_threads() == 4`, `cuda False`; real scores `[-2.372144, -11.27707]`. Memory: baseline `sys_avail=1494.4 MB, ws=24.1 MB, private=7.8 MB` → after imports `1072.3/388.1/553.0` → after MiniLM `980.5/500.5/695.5` → after cross-encoder `865.1/603.8/799.3` (peak private `877.6 MB`) → after inference `853.6/609.5/800.0`.

### Files created or changed in Phase 4

- `backend/config.py` — added pinned `RERANK_MODEL_ID`, `RERANK_MODEL_REVISION`, `RERANK_FILES`, `RERANK_MAX_LENGTH=512`, `RERANK_SPECIAL_TOKENS=3`, `RERANK_MIN_PASSAGE_TOKENS=32`, `RERANK_BATCH_SIZE` (env, default 2), `RERANK_ENABLED` (env, default `False`), `RERANK_MIN_FREE_RAM_MB` (env, default 512), `RERANK_CANDIDATE_COUNT=10`, dev/heldout split names.
- `backend/token_limits.py` — shared `QuestionTooLongError`.
- `backend/memory.py` — `available_ram_mb()` and `process_memory()` returning `MemorySnapshot` with working set, private memory, and their OS peaks.
- `backend/reranker.py` — lazy single cached cross-encoder (`lru_cache(maxsize=1)`), pinned snapshot resolution with cache-first `allow_patterns`, RAM preflight, `model.eval()` + `torch.inference_mode()`, explicit `[CLS] q [SEP] p [SEP]` token IDs, passage-only truncation, batch-2 scoring with batch-1 retry only on memory errors, `ModelUnavailableError` for expected model failures, `memory_snapshots()`, and `model_metadata()`.
- `backend/embeddings.py` — added `validate_question_length()` enforcing MiniLM's 256-token limit (including special tokens) with no silent truncation; `embed_query()` calls it.
- `backend/search_service.py` — wraps untouched `backend/retrieval.py::search()`: retrieves top 10 once, optional re-ranking by descending raw cross-encoder score, preserves original cosine `distance` and `original_rank`, sets `rank`/`rerank_score`, explicit `rerank_warning` on `ModelUnavailableError` fallback, and keeps the exact Phase 3 `{"results": []}` / `{"results": ...}` shape when re-ranking is not requested (a regression caught by the existing 20 tests).
- `backend/main.py` — added `SearchRequest.rerank` and wired `POST /search` to `search_service.search`, mapping `QuestionTooLongError` to `422`.
- `evaluation/corpus_content.py`, `generate_pdfs.py`, `questions.jsonl`, `manifest.json` — frozen self-written 4-PDF corpus (9 pages/doc, fixed creation date `2024-01-01` for stable SHA-256 document IDs), 36 distinct chunks, 25 questions with exact evidence verified on extracted pages and indexed chunks.
- `evaluation/metrics.py`, `run.py` — pure Hit@1/3/10, MRR@3, latency and rank-delta calculations; isolated `evaluation/.runtime/dev` runner, warm-up excluded, identical 10 candidates for A vs B, strict failure/incomplete detection on cross-encoder failure, heldout split locked.
- `tests/test_reranker.py` (7 tests), `tests/test_evaluation.py` (4 tests) — Phase 4 coverage.
- Updated `README.md`, `PROGRESS.md`, `.gitignore` (`evaluation/.runtime/`, `evaluation/results/`).

### Frozen evaluation dataset

- 4 deterministic PDFs, 34,614 bytes total: `transactions.pdf`, `storage_indexes.pdf`, `distributed_systems.pdf` (similar, confusable concepts) and `distractors.pdf` (9 unrelated topics). Each of the 36 pages fits one 200-token chunk → **36 distinct chunks** (≥30 required), verified by `evaluation/manifest.json` (`--check` confirmed identical SHA-256 bytes on regeneration).
- 25 questions: **20 answerable** (phrased differently from the PDFs, exact evidence sentence verified against extracted page and indexed chunk), **5 unanswerable**. Frozen split: **dev 5A + 2U (`Q001`–`Q007`)**, **heldout 15A + 3U (`Q008`–`Q025`)** locked until Phase 7. Paraphrase groups never cross splits (`Q001`/`Q002` in dev; `Q012`/`Q013` in heldout); no paraphrase leakage. Runtime is isolated from user `data/`.

### Phase 4 test results

```text
.\.venv\Scripts\python.exe -m pytest -q
...............................                                          [100%]
31 passed in 24.70s
```

Zero errors, zero warnings: 20 existing regressions + 11 new Phase 4 tests:

1. `test_cross_encoder_loads_once_on_cpu_with_memory_safeguards` — RAM preflight threshold refusal, single cached instance, CPU-only, ≤4 threads, `model.model.training is False`, before/after memory snapshots and peaks, pinned revision and weight hash.
2. `test_memory_pressure_retries_batch_one_without_masking_programming_errors` — batch 2 → batch 1 retry on memory error, `ModelUnavailableError` when batch 1 also fails, `KeyError` (programming error) propagates unchanged.
3. `test_real_reranking_score_ordering_and_original_rank_preservation` — descending raw scores, exact cosine `distance` and `original_rank` preserved, baseline Phase 3 response shape unchanged.
4. `test_long_question_boundaries_for_both_tokenizers` — 256-token `MINILM_MAX_SEQ_LENGTH` boundary with special tokens, 477-content-token cross-encoder boundary (512 minus 3 special minus 32 passage), `QuestionTooLongError` on overflow.
5. `test_passage_only_truncation_preserves_question_within_512_tokens` — explicit `[CLS] q [SEP] p [SEP]` IDs, full question kept verbatim at position 1, passage truncated to fill exactly 512 tokens, real scores on long passage.
6. `test_document_filtering_empty_database_fewer_than_ten_and_empty_selection` — empty DB, <10 chunks (3 candidates), document filter, explicit `document_ids: []`.
7. `test_model_unavailable_falls_back_with_warning_but_programming_errors_propagate` — `ModelUnavailableError` fallback returns identical baseline results with explicit warning, `ZeroDivisionError` propagates.
8. `test_frozen_dataset_isolation_and_split_counts` — frozen manifest match, 4 docs, 36 chunks, split counts, evidence verification, paraphrase group isolation, heldout run refused.
9. `test_metric_calculations_with_known_examples` — known ranks for Hit@1/3/10, MRR@3, median, aggregate latency and rank deltas.
10. `test_real_dev_comparison_uses_identical_candidates` — dev split uses identical candidate IDs for baseline and re-ranked top 3, isolated data dir, complete status, memory peaks recorded.
11. `test_evaluation_fallback_detection_never_counts_fallback_as_success` — injected cross-encoder unavailability yields `failed_incomplete`, `aggregates: null`, no question marked successful.

### Measured dev A/B comparison (final artifact: `evaluation/results/dev_20261224T124536Z.json`)

Both variants used the **same 10 candidates** retrieved once per question; warm-up calls excluded from timings.

| Answerable dev questions (5) | Hit@1 | Hit@3 | MRR@3 |
|---|---:|---:|---:|
| A — cosine baseline (top 3) | 0.40 | 0.80 | 0.60 |
| B — cross-encoder re-ranked (top 3 of same 10) | **1.00** | **1.00** | **1.00** |

Initial candidate **Hit@10 = 1.00** (5/5). Improved: `Q001`, `Q002`, `Q005`; unchanged: `Q003`, `Q004`; regressed: **none**; lost from top 3: **none**; `Q006` and `Q007` (unanswerable) had no evidence in the top 10.

Individual question ranks (1-based first relevant rank) and timings:

| ID | Candidate | Baseline | Re-ranked | Retrieval ms | Re-rank ms | Total ms |
|---|---:|---:|---:|---:|---:|---:|
| Q001 | 2 | 2 | 1 | 23.584 | 221.608 | 245.192 |
| Q002 | 2 | 2 | 1 | 23.515 | 209.459 | 232.974 |
| Q003 | 1 | 1 | 1 | 24.739 | 221.145 | 245.885 |
| Q004 | 1 | 1 | 1 | 23.484 | 216.408 | 239.892 |
| Q005 | 4 | — | 1 | 24.304 | 211.727 | 236.031 |
| Q006 (unanswerable) | — | — | — | 27.124 | 215.665 | 242.789 |
| Q007 (unanswerable) | — | — | — | 23.066 | 202.223 | 225.289 |

Final top 3 ranks with original rank, distance and raw cross-encoder score for the three improved questions:

- **Q001** (atomicity all-or-nothing): re-ranked #1 `transactions.pdf` p1 (`original_rank 2`, distance `0.637798`, score `0.178843`); baseline #1 was `transactions.pdf` p6 (WAL, `0.617104`), #3 `distributed_systems.pdf` p6 (`0.647785`).
- **Q002** (atomicity paraphrase): re-ranked #1 `transactions.pdf` p1 (`original_rank 2`, distance `0.391767`, score `7.586957`); baseline #1 was `transactions.pdf` p6 (`0.357182`).
- **Q005** (savepoint partial undo): re-ranked #1 `transactions.pdf` p8 (`original_rank 4`, distance `0.708021`, score `5.742122`); baseline top 3 were `transactions.pdf` p1 (`0.622215`), p6 (`0.659497`) and `distributed_systems.pdf` p6 (`0.682855`). Cross-encoder outscored p1 (`4.497262`) and lifted the correct savepoint page into first place while keeping the exact cosine distance and rank provenance.

Unchanged questions stayed at rank 1: `Q003` `storage_indexes.pdf` p1 (distance `0.570007`, score `6.163431`) and `Q004` `distributed_systems.pdf` p2 (distance `0.458523`, score `1.745181`).

**Latency (ms, warm-up excluded):** median retrieval `23.584`, median re-ranking `216.408`, median total `239.892`; mean retrieval `23.925`, mean re-ranking `216.069`, mean total `239.995`; p95 total `245.885`.

**Memory (Windows `GetProcessMemoryInfo`):** before model load `sys_avail=2114.7 MB, ws=98.5 MB, private=176.3 MB`; before cross-encoder `1606.8/602.4/805.5`; after cross-encoder `1503.0/708.5/912.1` (peak private `988.4 MB`); final `1500.3/711.7/937.2`, **peak working set `716.8 MB`, peak private `988.4 MB`**. An earlier dev run with a busier desktop recorded `795.5 MB` available RAM at peak, motivating the default `512 MB` preflight threshold. No applications or services were closed automatically.

### Failures, limitations, and regressions

- No regressions in the 20 existing Phase 1–3 tests; Phase 3 baseline behavior preserved when `rerank` is off.
- Re-ranking can only reorder the 10 retrieved candidates; if evidence is absent from those 10, it cannot recover it (`Hit@10` is the ceiling).
- CPU cross-encoder inference adds ~216 ms median per query and brings combined process peak private memory to ~988 MB. With other applications running, free RAM may drop near the 512 MB preflight threshold; when refused, `/search` falls back to cosine results with an explicit `rerank_warning` and evaluation is marked `failed_incomplete` rather than counted as a success.
- Questions longer than 256 MiniLM tokens or 477 cross-encoder content tokens are rejected with `422`; passages beyond the 512-token pair budget are truncated. Scanned/image-only PDFs still require OCR.
- Only the 7-question dev split was evaluated; the 18-question heldout split stays frozen until Phase 7.

### Clean-environment reproducibility

Created temporary `.venv-check-phase4` with `py -3.11`, installed `-r requirements.txt` (CPU PyTorch wheel resolved via the extra index), `pip check` → `No broken requirements found.`, `pytest -q` → **31 passed in 58.06s** with zero warnings, imports `torch 2.9.1+cpu / cuda False / 4 threads`, `sentence-transformers 6.3.0`, `transformers 5.27.1`, `chromadb 1.5.9`. Temporary check environment deleted afterward; dependency dry-run on `.venv` → `planned installs: 0`, `changed: []`.

### Notes

- `sentence-transformers==6.3.0` `CrossEncoder` exposes `max_length` (not `max_seq_length`) and no `smart_batching`; Phase 4 uses explicit token-ID batching through `CrossEncoder.model` under `torch.inference_mode()`.
- FPDF embeds a creation timestamp, so deterministic evaluation PDFs fix the creation date to `2024-01-01`; regeneration produces byte-identical SHA-256 document IDs.
- `evaluation/.runtime/` and `evaluation/results/` are ignored by `.gitignore`; evaluation PDFs are ignored by `*.pdf` and regenerated from `corpus_content.py`.
- No fabricated numbers: all results above are measured on this machine. No commit or push, as instructed.

## Phase 5: grounded answers, verifiable citations and hallucination checks

### Scope and decisions

- Official-docs comparison of Google Gemini, Groq and OpenRouter; chose **Google Gemini API with `gemini-3.5-flash-lite`** to match the user's Google AI Pro access ($0 free tier, native Pydantic structured outputs, low paid cost ≈$0.00093/answer). Groq and OpenRouter remain unimplemented future adapters; **no automatic cloud fallback**.
- Key placement: root `.env` (already ignored by `.gitignore`), backend-only `load_dotenv()` via existing `python-dotenv==1.2.4`, `.env.example` placeholders only, `LLM_ENABLED=0` default. No key was read, printed, logged or sent to any API.
- Cloud opt-in only; only the question and 1–5 selected excerpts (opaque `S1..Sk` IDs, no filenames/pages) are transmitted when enabled. Free-tier data-use and billed-project Interaction logging caveats documented in `README.md`.

### Dependency gate

- Added `google-genai==3.12.0` and 8 transitive pins (`google-auth==2.63.7`, `cffi==2.1.1`, `cryptography==51.0.1`, `distro==1.9.0`, `pyasn1==0.6.5`, `pyasn1-modules==0.4.2`, `pycparser==3.12`, `sniffio==1.3.1`); downgraded `tenacity==9.2.1` → `9.1.4` to satisfy `google-genai<9.2.0` and `chromadb>=8.2.3`. Total 121 exact pins.
- Dry-run reported exactly 10 changes (9 installs + 1 downgrade); install completed and `pip check` → `No broken requirements found.` No local generation model, no GPU/VRAM, lazy SDK import.

### Implementation

- `backend/config.py`: `load_dotenv(ROOT_DIR / ".env", override=False)`, `LLM_ENABLED`, `LLM_PROVIDER`, `GEMINI_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `DEFAULT_ANSWER_CONTEXT_PASSAGES=3`, `MAX_ANSWER_CONTEXT_PASSAGES=5`, `ANSWER_RERANK_DEFAULT=True`, `ANSWER_MAX_OUTPUT_TOKENS=600`, `ANSWER_CLAIM_SUPPORT_THRESHOLD=0.45`, `get_gemini_api_key()`.
- `backend/llm_provider.py`: `LLMProvider` protocol, `LLMResponse`, typed errors (`ConfigurationError`, `ProviderUnavailableError`, `ProviderTimeoutError`, `RateLimitError`, `InvalidModelResponseError`), `MockProvider`, lazy `GeminiProvider` using `client.interactions.create` with `store=False`, structured JSON `response_format`, `timeout`, `generation_config`, and code-only error mapping (401/403/429/5xx/timeout), `create_provider()`.
- `backend/prompts.py`: grounded system rules, randomized per-request evidence delimiters, opaque `S1..Sk` IDs, passage text stripped of delimiter forgeries, backend-owned source map.
- `backend/citations.py`: flat Pydantic `AnswerPayload`/`Claim` with `extra="forbid"`, strict JSON parsing, unknown-ID rejection, backend-only citation metadata, claim-level lexical overlap + numeric consistency guard (`claim_is_supported`), clear insufficient-evidence message.
- `backend/answers.py`, `backend/main.py`: `POST /ask` reuses `search_service.search` with `rerank=True` default, explicit status taxonomy (`answer`, `insufficient_evidence`, `invalid_citations`, `provider_unavailable`, `rate_limit_exceeded`, `invalid_model_response`), always returns `results` passages, usage/latency fields, injectable provider dependency; `POST /search` unchanged.
- `evaluation/answers.py`: dev-only grounded-answer evaluator (offline extractive mock by default, gated live Gemini opt-in).

### Verification

- `pytest -q`: **52 passed, 2 skipped, zero warnings** (31 Phase 1–4 regressions unchanged + 21 Phase 5 tests + 2 gated live tests skipped). Mocked coverage includes valid citations with rank provenance, fabricated `S99` rejection, unsupported claim rejection, forged page/filename rejection, malformed JSON, empty selection/DB, prompt-injection PDF, disabled/missing key, timeout/429/5xx/error mapping, retrieval fallback, and request validation.
- `python -m evaluation.answers --provider mock` on frozen dev split: `evaluation/results/answers_dev_offline_extractive_mock_20261224T133905Z.json` — answer correctness proxy `0.80`, citation correctness `0.80`, faithfulness `1.00`, unsupported claims `0`, correct abstentions `2/2`, unnecessary abstentions `0/5`, median generation `0.804 ms`, median end-to-end `238.288 ms`, p95 `250.360 ms`, peak working set `724.6 MB` / peak private `1533.5 MB`, tokens `0` (offline). This is a deterministic offline pipeline check, **not** a live LLM quality measurement.
- Frozen Phase 4 `python -m evaluation.generate_pdfs --check` unchanged (`36 chunks, 25 questions, 34614 PDF bytes`); heldout 18-question split still locked until Phase 7. `git check-ignore -v .env` confirms `.env` is ignored; `.env.example` contains placeholders only. No live Gemini API calls were made.
- Clean verification venv (`py -3.11` + `-r requirements.txt`): `pip check` → `No broken requirements found.`, `pytest -q` → **52 passed, 2 skipped in 56.48s** with zero warnings; temporary venv deleted afterward. Dry-run on `.venv` showed no planned installs.

### Limitations and next steps

- Real answer quality, live generation latency and token/cost numbers remain unmeasured until the user opts in with `LLM_ENABLED=1` (and optionally `RUN_LIVE_LLM_TESTS=1` / `RUN_LIVE_LLM_EVAL=1`). Answer correctness for live output requires manual rubric review.
- Lexical claim-support check is a conservative hallucination guard, not a semantic fact verifier; it can reject unusual but faithful paraphrases.
- Phase 6 (frontend) and Phase 7 (held-out evaluation) not started. No commit or push.
