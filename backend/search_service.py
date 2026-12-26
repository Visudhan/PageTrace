"""Search orchestration: cosine retrieval plus optional cross-encoder re-ranking.

The Phase 3 `retrieval.search` remains the baseline. When re-ranking is enabled,
the exact same candidate list is rescored; on an expected model failure the
baseline results are returned with an explicit warning.
"""

from __future__ import annotations

import logging
from typing import Any

from backend import config, embeddings, reranker, retrieval

logger = logging.getLogger(__name__)


def search(
    question: str,
    k: int = config.DEFAULT_TOP_K,
    document_ids: list[str] | None = None,
    rerank: bool | None = None,
) -> dict[str, Any]:
    """Return baseline or re-ranked search results with rank provenance."""
    if not question.strip():
        return {"results": []}

    # Embedding model limit (256 tokens) applies to both variants; no silent truncation.
    embeddings.validate_question_length(question)

    use_rerank = config.RERANK_ENABLED if rerank is None else bool(rerank)
    k = max(1, min(int(k), config.MAX_TOP_K))
    candidate_k = max(config.RERANK_CANDIDATE_COUNT, k) if use_rerank else k
    candidates = retrieval.search(question, k=candidate_k, document_ids=document_ids)
    for position, candidate in enumerate(candidates, start=1):
        candidate["original_rank"] = position

    baseline = [
        {**item, "rank": position, "rerank_score": None}
        for position, item in enumerate(candidates[:k], start=1)
    ]
    # Keep the Phase 3 response shape untouched when re-ranking is not requested.
    if not use_rerank or not candidates:
        return {"results": baseline}

    try:
        ordered = reranker.rerank_candidates(question, candidates)
    except reranker.ModelUnavailableError as exc:
        logger.warning("Re-ranking fell back to cosine baseline: %s", exc)
        return {
            "results": baseline,
            "reranked": False,
            "candidate_count": len(candidates),
            "rerank_warning": f"Re-ranking unavailable: {exc}",
        }

    return {
        "results": [
            {**item, "rank": position} for position, item in enumerate(ordered[:k], start=1)
        ],
        "reranked": True,
        "candidate_count": len(candidates),
        "rerank_warning": None,
    }
