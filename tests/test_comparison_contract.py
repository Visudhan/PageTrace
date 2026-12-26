"""Comparison consumes one complete, rank-preserving search response."""

from unittest.mock import Mock

import pytest

from backend import embeddings, reranker, retrieval, search_service


@pytest.mark.parametrize("k,available", [(10, 10), (20, 20), (10, 3)])
def test_full_pool_request_retrieves_once_and_preserves_both_orderings(monkeypatch, k, available):
    candidates = [
        {"chunk_id": f"chunk-{i}", "document_id": "doc", "filename": "synthetic.pdf",
         "page": i + 1, "position": i, "text": f"Synthetic passage {i}", "distance": i / 20}
        for i in range(available)
    ]
    retrieve = Mock(return_value=candidates)
    score = Mock(side_effect=lambda question, items: [
        {**item, "rerank_score": float(available - i)} for i, item in enumerate(reversed(items))
    ])
    monkeypatch.setattr(embeddings, "validate_question_length", Mock())
    monkeypatch.setattr(retrieval, "search", retrieve)
    monkeypatch.setattr(reranker, "rerank_candidates", score)
    response = search_service.search("Synthetic question", k=k, document_ids=["doc"], rerank=True)
    retrieve.assert_called_once_with("Synthetic question", k=k, document_ids=["doc"])
    score.assert_called_once_with("Synthetic question", candidates)
    assert response["reranked"] is True
    assert response["candidate_count"] == len(response["results"]) == available
    original = sorted(response["results"], key=lambda item: item["original_rank"])
    assert [item["chunk_id"] for item in original] == [item["chunk_id"] for item in candidates]
    assert [item["rank"] for item in response["results"]] == list(range(1, available + 1))
    assert [item["distance"] for item in original] == [item["distance"] for item in candidates]


def test_full_pool_failure_is_explicit_and_keeps_semantic_ranks(monkeypatch):
    candidates = [{"chunk_id": "chunk-1", "text": "Synthetic passage", "distance": 0.25}]
    retrieve = Mock(return_value=candidates)
    monkeypatch.setattr(embeddings, "validate_question_length", Mock())
    monkeypatch.setattr(retrieval, "search", retrieve)
    monkeypatch.setattr(reranker, "rerank_candidates", Mock(side_effect=reranker.ModelUnavailableError("unavailable")))
    response = search_service.search("Synthetic question", k=10, rerank=True)
    retrieve.assert_called_once()
    assert response["reranked"] is False
    assert response["rerank_warning"]
    assert response["candidate_count"] == 1
    assert response["results"][0]["rank"] == response["results"][0]["original_rank"] == 1
    assert response["results"][0]["rerank_score"] is None
