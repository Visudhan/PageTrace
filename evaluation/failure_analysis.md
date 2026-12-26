# Failure analysis — final held-out retrieval

## Observed failures and improvements

There were **three baseline first-place misses**, but no baseline top-three misses, no top-ten candidate misses and no re-ranking regressions. Re-ranking corrected all three first-place misses. This is a result on 15 answerable synthetic questions, not a guarantee.

| Question | Relevant source | Original → final rank | Relevant cosine distance | Relevant cross-encoder score |
|---|---|---:|---:|---:|
| Q014: Why can a partition without a majority accept no new writes? | distributed_systems.pdf p7 | 3 → 1 | 0.529623 | 3.600240 |
| Q019: What must reach durable storage before a modified buffer page is written out? | transactions.pdf p6 | 3 → 1 | 0.474749 | 5.355849 |
| Q022: How can a query be answered without visiting the underlying table? | storage_indexes.pdf p6 | 2 → 1 | 0.723666 | -1.047415 |

### Q014 — majority requirement

Expected evidence: “A minority partition cannot commit writes because it never gathers a majority vote.”

Vector search preferred distributed_systems.pdf p2 (distance 0.502314) over the labeled passage (0.529623). This is consistent with topical similarity favoring another distributed-systems passage without selecting the exact majority-write condition. The cross-encoder scored the labeled passage 3.600240 and the original first passage -4.812001, moving the evidence to first. Scores support the observed ordering; they do not reveal the model's internal reasoning.

### Q019 — log before dirty page

Expected evidence: “The log record for a modification must reach stable storage before its dirty page is flushed.”

Baseline first and second were storage_indexes.pdf p4 and p3 (distances 0.392974 and 0.435179), ahead of the write-ahead-log evidence in transactions.pdf p6. Re-ranking favored that exact ordering rule with score 5.355849; the former first result scored -1.518758. The baseline retrieved related storage material, but ranked the required evidence third.

### Q022 — covering index

Expected evidence: “A covering index holds every column a query needs, avoiding a visit to the base table.”

Baseline favored storage_indexes.pdf p9 (distance 0.688453) over the evidence on p6 (0.723666). Re-ranking scored p6 -1.047415 versus -5.912094 for p9 and placed the evidence first. A **negative score can still be the best match**; zero is not an established answerability threshold.

## No change

Q008–Q013, Q015–Q018 and Q020–Q021: **12/15 (80%)** retained relevant evidence at rank one. This means no change in the first relevant rank, not that every other candidate stayed in the same position.

Example Q008: “What does a rising term value allow replicas to reject after a network split heals?” The expected distributed_systems.pdf p1 passage says: “A term number lets replicas reject an outdated leader after a network partition heals.” It stayed 1 → 1, with cosine distance **0.438555** and cross-encoder score **4.833509**.

## Regressions and candidate misses

- Reduced relevance by labeled first-relevant rank: **0/15 (0%)**.
- Evidence lost from top three: **0/15 (0%)**.
- Labeled evidence absent from ten candidates: **0/15 (0%)**.

There are no actual examples in those categories to explain. Re-ranking can only reorder its ten input passages; on another dataset, a missed candidate would remain unrecoverable regardless of scoring quality. This mechanism is a limitation, not an invented observed failure.

## Unanswerable cases

Q023–Q025 remain separate from retrieval metrics. They request unsupported specifics or an unrelated combination of concepts. Nearest-neighbor search still returns passages. No generation, abstention or confidence-threshold evaluation was performed, and no mock LLM output is presented as answer-quality evidence.

## Scope and recommended follow-up

The corpus contains only 36 short, clean, synthetic chunks; the held-out set has 15 answerable questions. Shared documents, narrow technical topics and exact evidence-substring labels limit generalization. The run does not establish robustness to OCR, tables, multilingual text, long evidence chains or large distractor collections.

Use new development questions to investigate those conditions, freeze a new independent test set, and benchmark larger corpora and concurrent requests. Any future ranking changes must be assessed independently of this consumed held-out set. No tuning or repeated held-out evaluation was performed.
