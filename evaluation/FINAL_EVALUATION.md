# Final retrieval evaluation — Phases 7.1–7.3

## Outcome

The single final held-out run on 2026-12-26 improved first-result accuracy from **80% to 100%** with cross-encoder re-ranking. All 15 answerable questions already had their labeled evidence in the baseline top three. Re-ranking moved three of those answers to first place; it did not recover evidence missing from the candidate pool, because no such misses occurred.

This is retrieval accuracy on a small, self-written synthetic dataset, **not proof of general answer quality**.

## Verification and reproducibility

Before execution, 63 frontend and 56 backend regression tests passed; two live tests were skipped. `pre_evaluation_verification.json` records the verified manifest, PDF hashes/document IDs, model/tokenizer/weight hashes, split counts and retrieval configuration. Rebuilding the manifest matched the frozen artifact, including all evidence mappings. Question IDs are unique and paraphrase groups do not cross splits.

- Frozen dataset: `phase4-eval-v1`, four synthetic PDFs, 36 chunks, 34,614 PDF bytes.
- Development: five answerable and two unanswerable questions.
- Held-out: **15 answerable and three unanswerable** questions.
- MiniLM embedding revision: `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
- Cross-encoder revision: `233902d25c440f23af6f7d6e94d2946bac0bee0a`.
- Chunking: 200 tokens with 30-token overlap; 384-dimensional normalized embeddings; cosine distance.
- Ten candidates retrieved **once per question**, then scored by the cross-encoder; top three used for reported quality metrics. Batch size two, four CPU threads, 512-token cross-encoder budget.
- Isolated data/index directories under `evaluation/.runtime/`; only manifest PDFs ingested. No user database or private PDF was used.
- Cloud generation disabled; model files loaded offline. No generated answers or provider tests were executed.

The explicit runner option is `python -m evaluation.run --split heldout --allow-heldout`. It was executed **once**. No questions, labels, chunking or ranking algorithms were changed, and no tuning or second held-out run followed these results.

`heldout_results.json` is a byte-for-byte copy of the original timestamped output, `results/heldout_20261226T124037Z.json`. It contains all candidate passages, distances, cross-encoder scores, rankings, timings and memory measurements. The timestamped original is retained locally. Reproducibility does not imply that floating-point scores or timings will be identical on other machines.

## Held-out retrieval quality

| Metric | Baseline | Re-ranked | Difference |
|---|---:|---:|---:|
| Hit@1 | 12/15 (80.00%) | 15/15 (100.00%) | +3 questions; +20.00 percentage points |
| Hit@3 | 15/15 (100.00%) | 15/15 (100.00%) | 0 |
| Candidate Hit@10 | 15/15 (100.00%) | 15/15 (100.00%), same pool | 0 |
| MRR@3 | 13.166667/15 = 0.877778 (87.78%) | 15/15 = 1.000000 (100.00%) | +0.122222; +12.22 percentage points |
| Labeled evidence absent from top 10 | 0/15 (0.00%) | 0/15 (0.00%) | 0 |

**Improved:** 3/15 (20%): Q014, Q019, Q022.  
**Unchanged:** 12/15 (80%).  
**Regressed:** 0/15 (0%).  
**Lost from top three:** 0/15 (0%).

Hit@1 asks “Was the correct evidence first?” Hit@3 asks “Was it anywhere in the first three?” MRR rewards earlier results: first earns 1, second 1/2, third 1/3, and absence earns 0. Its numerator is a **sum of reciprocal ranks**, not a question count. Baseline ranks were twelve firsts, one second and two thirds. Raw runner aggregates round ratios to four decimal places.

Relevance requires the expected document ID, page and exact evidence substring. Each answerable item has one labeled evidence mapping in this corpus. “Missing passages” therefore means missing labeled question-evidence mappings, not an exhaustive judgment of every possibly useful passage. Full-pool ranks and top-three comparison yield the same movement counts in this run.

### Unanswerable questions — excluded from quality metrics

Q023 asks for an unspecified two-phase-commit latency, Q024 for an unspecified B-tree page count, and Q025 combines coffee roast with quorum voting. They were retrieved for inspection but were **not** included in the 15-question denominator. Returning nearby passages is not an answerability decision. Abstention, factuality and actual LLM answer quality were not evaluated; mocked generation is not evidence for those claims.

## Performance — development questions only

Hardware verified through Windows: **Intel i5-11400H, 6 cores/12 logical processors, 8 GiB installed RAM**, Windows 11 Home Single Language 10.0.26300, **Python 3.11.9**, CPU-only inference with four PyTorch threads.

`performance_results.json` preserves all 50 warm measurements: ten rounds over five answerable development questions, after five excluded warmups. The same frozen synthetic document corpus is shared across splits, but performance queries use only development questions. These timings are not held-out quality results.

| Warm operation | Median | P95 |
|---|---:|---:|
| Baseline candidate retrieval, including query embedding | 26.12 ms | 28.19 ms |
| Cross-encoder scoring/reordering of ten candidates | 222.50 ms | 237.95 ms |
| Total re-ranked search | 249.32 ms | 266.15 ms |

P95 uses nearest rank, `ceil(0.95 × N)`, so it is the 48th ordered sample for N=50. Medians of components need not sum to the median total. Total includes measured retrieval and re-ranking orchestration, not HTTP/network/browser rendering.

### Fresh-process startup and corpus preparation

| Operation | Measured time |
|---|---:|
| Embedding model load, including first framework imports | 5,384.39 ms |
| Cross-encoder load, with framework already imported | 223.10 ms |
| Both model-loading stages | 5,607.49 ms |
| PDF extraction, chunking and persistence, all four PDFs | 122.37 ms |
| Document embedding generation, 36 chunks | 790.00 ms |
| Index creation including embeddings | 1,882.38 ms |
| Index creation excluding measured embedding calls | 1,092.38 ms |
| First search after indexing: baseline / re-ranking / total | 31.40 / 231.95 / 263.36 ms |

This is one fresh-process observation using already cached model files; it is **not** a reboot-cold or disk-cache-cold benchmark. PDF preparation was measured once. Embedding time is nested within inclusive indexing time: do not add both together. First-search measurements follow model loading and corpus indexing.

### Actual resource consumption

| Resource | Development benchmark | Held-out run |
|---|---:|---:|
| Peak process working set | 716.3 MiB | 719.0 MiB |
| Peak process private memory | 1,478.4 MiB | 1,537.1 MiB |
| Available system RAM at final sample | 1,401.6 MiB | 1,377.6 MiB |

Vector database storage after development indexing/benchmarking: **872,612 bytes (0.832 MiB)**. This excludes PDFs, model caches and other application data. Memory uses Windows process high-water counters; JSON names end in `_mb`, but the implementation divides bytes by 1024² (MiB). Working set measures resident RAM; private memory includes private committed memory and is not an additional amount to add to working set. Background applications and OS paging affect these readings.

Held-out timings are retained only as run observations: median retrieval 26.222 ms, re-ranking 219.661 ms and total 246.938 ms. The original runner's P95 uses its historical rounded-index convention; use the separate development benchmark's documented nearest-rank P95 for performance reporting.

## Strengths, limitations and future work

- Re-ranking correctly moved three harder paraphrases to first place without worsening any labeled evidence rank.
- Single-pool comparison prevents differences caused by separate retrieval calls.
- Local CPU operation is practical for this tiny corpus; re-ranking adds roughly 223 ms median scoring time.
- Fifteen answerable questions are too few to establish robust general accuracy: one question changes Hit@1 by 6.67 percentage points.
- Short synthetic English pages are easier than real scans, tables, long documents, ambiguous questions or noisy OCR. These are query-held-out results over a shared corpus, not unseen-document generalization.
- Re-ranking cannot recover evidence outside the original ten candidates. No observed miss here proves nothing about recall at larger scale.
- Fifty repeated queries measure a warm small-corpus workload, not concurrency, long-session memory growth or large-index performance.
- Raw cross-encoder scores are relative ranking signals, not calibrated probabilities.

Future work should use a **new, separately frozen dataset** for realistic documents, OCR/table coverage, larger corpus sizes and answerability testing; measure concurrent requests and cold boot behavior; and evaluate any prospective hybrid retrieval or candidate-count changes only on new development data before another independent test. None of these improvements was implemented against this held-out set.

See `failure_analysis.md` for measured examples. Final validation results are recorded in `../PROGRESS.md`. Work stops at Phase 7.3.
