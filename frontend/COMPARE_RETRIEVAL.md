# Phase 6.2 — Compare Retrieval

## One request, one candidate pool

Compare mode submits one existing `/search` request with the question, document filters, `rerank: true`, and `k` between 10 and 20.

The current backend uses `candidate_k = max(RERANK_CANDIDATE_COUNT, k)` with `RERANK_CANDIDATE_COUNT = 10`, retrieves once, re-ranks those candidates, and returns at most `k`. Choosing `k >= 10` therefore returns the entire pool (or fewer when fewer documents/passages match). Normal Search retains its 1–20 result-count setting.

Sorting just the normal top-3 re-ranked response would lose semantic candidates. Compare mode instead requests the full pool and reconstructs:

- Original order: ascending `original_rank`.
- Final order: ascending `rank`.

Both views reuse the same result objects. The frontend does not retrieve again, recalculate scores, alter text for indexing or implement a second ranking algorithm.

### Integrity checks

`src/lib/comparison.ts` requires:

- `reranked === true`, no warning, and at least one result.
- `candidate_count` equal to the number of returned results.
- Unique chunk IDs.
- Complete original and final rank sequences from 1 through N.
- A finite cross-encoder score for every candidate.

Only a complete response produces final-column cards and promoted/demoted/unchanged counts. If backend candidate-pool behavior changes, the checks fail closed rather than silently presenting a truncated subset as a full comparison.

Fallback results appear only in the original column, with an explicit unavailable notice, no final-rank claim and no success summary. Empty results state that no re-ranking occurred. Request errors retain the existing dismissible error behavior.

## Interface and state

- Accessible native radio group selects Normal Search / Compare Retrieval.
- Shared Phase 6.1 result cards preserve query highlighting, display-only PDF cleanup, original copying, expansion and source inspection.
- Comparison adds both rank values, cosine distance and cross-encoder score; movement badges remain.
- Correspondence is keyed by `chunk_id`, not page number or filename. Hover/focus highlights both copies. Clicking a card or its controls retains its selection; the inspect heading opens the source.
- Desktop uses side-by-side columns. Below 1024px, semantic/re-ranked tabs support ArrowLeft/ArrowRight/Home/End and roving tab focus.
- Source inspection is a dialog in comparison mode so opening a source does not compress both columns. Closing restores focus.
- Summary counts apply to the whole candidate pool. “Request latency” is the existing `performance.now()` measurement around the actual request, not separate invented timings for each column.
- Mode switching aborts any in-flight request and clears stale results. Normal result count and re-ranking preference are retained separately.
- Comparison history stores optional `mode: "compare"` metadata with the existing question/filter fields. Old history entries reopen as normal searches. No passage text is persisted.

## Verification

| Check | Result |
|---|---|
| Frontend regressions and feature tests | 63 passed, 8 files |
| Backend regressions and contract tests | 56 passed, 2 gated live tests skipped |
| Total executed tests | 119 passed |
| TypeScript | Passed |
| Production build | Passed |

New frontend tests cover ordering identity, immutable reconstruction, promotion/demotion counts, small complete pools, missing/duplicate/incomplete rank data, missing scores, warnings, single filtered requests, 20-candidate requests, linked hover/focus/selection, mobile keyboard tabs, explicit fallback, empty results, mode cancellation and comparison history.

Four backend contract tests use injected synthetic candidates to confirm 10/20/fewer-candidate requests call retrieval once, preserve original ranks/distances and return the full re-ranked pool; model failure returns an explicit fallback. Production backend code is unchanged.

Gzipped build: **170.51 kB main JS**, **0.95 kB lazy inspection JS**, **8.75 kB CSS**.

## Browser review

Installed headless Edge, synthetic API responses, no new browser dependency:

- **375px and 768px:** light/dark comparison tabs, summary wrapping, source dialog, explicit fallback and empty state.
- **1366px and 1920px:** light/dark side-by-side columns, paired hover highlights, source dialog, fallback and empty state.
- **40 screenshots** captured; representative screenshots opened for visual inspection.
- No horizontal overflow in root, main workspace or dialogs.
- Checked one full-pool request per comparison, ArrowRight tab navigation, Enter/Escape source opening/closing, focus restoration and normal-setting restoration.

Local review artifacts (browser report JSON, 40 PNG screenshots, and the DevTools review script) were stored outside the repository in a temporary folder and are not committed.

These browser checks validate presentation and interaction with fixtures, not live model quality. Physical mobile touch/keyboards, Firefox/Safari and screen-reader output remain unverified.

Cloud generation stayed disabled. No held-out evaluation, Phase 7 work, commit or push was performed.
