"""Pure retrieval and comparison metrics for the frozen evaluation split."""

from __future__ import annotations

import statistics
from typing import Any


def first_relevant_rank(results: list[dict], question: dict) -> int | None:
    """Return 1-based rank of the first result matching document, page and evidence."""
    expected_docs = set(question["expected_document_ids"])
    expected_pages = set(question["expected_pages"])
    evidence = question["expected_evidence"]
    for position, result in enumerate(results, start=1):
        if (
            result["document_id"] in expected_docs
            and int(result["page"]) in expected_pages
            and evidence in str(result["text"])
        ):
            return position
    return None


def hit_at_k(ranks: list[int | None], k: int) -> float:
    """Fraction of answerable questions with the first relevant rank <= k."""
    if not ranks:
        return 0.0
    return sum(1 for rank in ranks if rank is not None and rank <= k) / len(ranks)


def mrr_at_k(ranks: list[int | None], k: int) -> float:
    """Mean reciprocal rank of the first relevant result within the top k."""
    if not ranks:
        return 0.0
    return sum(
        1.0 / rank if rank is not None and rank <= k else 0.0 for rank in ranks
    ) / len(ranks)


def median(values: list[float]) -> float | None:
    return round(statistics.median(values), 3) if values else None


def mean(values: list[float]) -> float | None:
    return round(statistics.mean(values), 3) if values else None


def p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(0.95 * len(ordered))) - 1))
    return round(ordered[index], 3)


def compare_variants(per_question: list[dict[str, Any]]) -> dict[str, Any]:
    """Count rank improvements, unchanged results and regressions (None = missing)."""
    improved, unchanged, regressed, lost_from_top3 = [], [], [], []
    for row in per_question:
        before = row["baseline_rank"]
        after = row["reranked_rank"]
        before_key = before if before is not None else 10**6
        after_key = after if after is not None else 10**6
        if after_key < before_key:
            improved.append(row["question_id"])
        elif after_key > before_key:
            regressed.append(row["question_id"])
        else:
            unchanged.append(row["question_id"])
        if before is not None and before <= 3 and (after is None or after > 3):
            lost_from_top3.append(row["question_id"])
    return {
        "improved": improved,
        "unchanged": unchanged,
        "regressed": regressed,
        "lost_from_top3": lost_from_top3,
    }


def aggregate_metrics(
    per_question: list[dict[str, Any]],
    peak_memory: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Aggregate answerable-only retrieval metrics and timing summaries."""
    answerable = [
        row for row in per_question if row["answerable"] and row["comparison_status"] == "complete"
    ]
    baseline_ranks = [row["baseline_rank"] for row in answerable]
    reranked_ranks = [row["reranked_rank"] for row in answerable]
    candidate_ranks = [row["candidate_relevant_rank"] for row in answerable]
    retrieval_ms = [row["retrieval_ms"] for row in answerable]
    rerank_ms = [row["rerank_ms"] for row in answerable]
    total_ms = [row["total_ms"] for row in answerable]
    return {
        "answerable_count": len(answerable),
        "baseline": {
            "hit@1": round(hit_at_k(baseline_ranks, 1), 4),
            "hit@3": round(hit_at_k(baseline_ranks, 3), 4),
            "mrr@3": round(mrr_at_k(baseline_ranks, 3), 4),
        },
        "reranked": {
            "hit@1": round(hit_at_k(reranked_ranks, 1), 4),
            "hit@3": round(hit_at_k(reranked_ranks, 3), 4),
            "mrr@3": round(mrr_at_k(reranked_ranks, 3), 4),
        },
        "initial_candidate_hit@10": round(hit_at_k(candidate_ranks, 10), 4),
        "latency_ms": {
            "median_retrieval": median(retrieval_ms),
            "median_reranking": median(rerank_ms),
            "median_total": median(total_ms),
            "mean_retrieval": mean(retrieval_ms),
            "mean_reranking": mean(rerank_ms),
            "mean_total": mean(total_ms),
            "p95_total": p95(total_ms),
        },
        "peak_memory": peak_memory or {},
        "comparison": compare_variants(answerable),
    }
