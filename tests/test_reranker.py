"""Phase 4 tests for cross-encoder loading, memory safeguards and re-ranking."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from backend import config, embeddings, memory, reranker, retrieval, token_limits
from tests import pdf_fixtures as fx


def _upload(client: TestClient, pages: list[str], filename: str) -> dict:
    response = client.post(
        "/documents", files={"file": (filename, fx.make_text_pdf(pages), "application/pdf")}
    )
    assert response.status_code == 200, response.text
    assert response.json()["indexed"] is True
    return response.json()


def test_cross_encoder_loads_once_on_cpu_with_memory_safeguards(monkeypatch):
    original_threshold = config.RERANK_MIN_FREE_RAM_MB
    reranker.get_cross_encoder.cache_clear()
    try:
        monkeypatch.setattr(config, "RERANK_MIN_FREE_RAM_MB", 999_999_999)
        with pytest.raises(reranker.ModelUnavailableError, match="threshold"):
            reranker.get_cross_encoder()
        assert "before_cross_encoder" in reranker.memory_snapshots()

        monkeypatch.setattr(config, "RERANK_MIN_FREE_RAM_MB", original_threshold)
        model = reranker.get_cross_encoder()
        assert reranker.get_cross_encoder() is model  # single cached instance
        import torch

        assert torch.get_num_threads() <= 4
        assert torch.cuda.is_available() is False
        assert model.model.training is False
        snapshots = reranker.memory_snapshots()
        assert "before_cross_encoder" in snapshots and "after_cross_encoder" in snapshots
        assert snapshots["before_cross_encoder"]["working_set_mb"] > 0
        assert snapshots["after_cross_encoder"]["peak_working_set_mb"] >= snapshots[
            "before_cross_encoder"
        ]["peak_working_set_mb"]
        assert snapshots["after_cross_encoder"]["peak_private_mb"] > 0
        assert memory.process_memory().peak_working_set_mb > 0
        meta = reranker.model_metadata()
        assert meta["revision"] == config.RERANK_MODEL_REVISION
        assert len(meta["weights_sha256"]) == 64
        assert meta["batch_size"] == 2 and meta["max_length"] == 512
    finally:
        monkeypatch.setattr(config, "RERANK_MIN_FREE_RAM_MB", original_threshold)


def test_memory_pressure_retries_batch_one_without_masking_programming_errors(monkeypatch):
    original_batch = reranker._run_batch
    calls: list[int] = []

    def pressure_on_large_batch(model, batch):
        calls.append(len(batch))
        if len(batch) > 1:
            raise reranker._MemoryPressure("simulated out of memory")
        return original_batch(model, batch)

    monkeypatch.setattr(reranker, "_run_batch", pressure_on_large_batch)
    scores = reranker.score_pairs("What is atomicity?", ["All steps succeed or undo.", "Sailing knots."])
    assert len(scores) == 2
    assert calls[0] == 2
    assert all(math.isfinite(value) for value in scores)
    assert calls[1:] == [1, 1]

    def always_oom(model, batch):
        raise MemoryError("not enough memory")

    monkeypatch.setattr(reranker, "_run_batch", always_oom)
    with pytest.raises(reranker.ModelUnavailableError, match="batch size 1"):
        reranker.score_pairs("atomicity", ["All steps succeed or undo."])

    def programming_bug(model, batch):
        raise KeyError("bad key in caller")

    monkeypatch.setattr(reranker, "_run_batch", programming_bug)
    with pytest.raises(KeyError, match="bad key in caller"):
        reranker.score_pairs("atomicity", ["All steps succeed or undo."])


def test_real_reranking_score_ordering_and_original_rank_preservation(client: TestClient):
    _upload(client, fx.DBMS_CONCEPT_PAGES, "concepts.pdf")
    question = "If one operation fails, what happens to the rest of the transaction?"
    candidates = retrieval.search(question, k=10)
    assert len(candidates) >= 10

    response = client.post("/search", json={"question": question, "k": 3, "rerank": True})
    assert response.status_code == 200
    body = response.json()
    assert body["reranked"] is True
    assert body["rerank_warning"] is None
    assert body["candidate_count"] == len(candidates)
    results = body["results"]
    assert len(results) == 3
    assert [item["rank"] for item in results] == [1, 2, 3]
    scores = [item["rerank_score"] for item in results]
    assert scores == sorted(scores, reverse=True)
    assert all(isinstance(score, float) for score in scores)
    assert "Atomicity" in results[0]["text"]

    candidate_by_id = {item["chunk_id"]: item for item in candidates}
    for item in results:
        assert item["chunk_id"] in candidate_by_id
        assert item["distance"] == candidate_by_id[item["chunk_id"]]["distance"]
        assert item["original_rank"] == candidates.index(candidate_by_id[item["chunk_id"]]) + 1

    baseline = client.post("/search", json={"question": question, "k": 3, "rerank": False})
    assert baseline.status_code == 200
    assert set(baseline.json().keys()) == {"results"}
    assert [item["chunk_id"] for item in baseline.json()["results"]] == [
        item["chunk_id"] for item in candidates[:3]
    ]


def test_long_question_boundaries_for_both_tokenizers():
    embedding_tokenizer = embeddings.get_embedding_model().tokenizer
    max_embed_content = config.MINILM_MAX_SEQ_LENGTH - 2  # [CLS] and [SEP]
    embed_ok = "word " * max_embed_content
    assert embeddings.validate_question_length(embed_ok) == config.MINILM_MAX_SEQ_LENGTH
    embed_too_long = "word " * (max_embed_content + 1)
    with pytest.raises(token_limits.QuestionTooLongError, match="256"):
        embeddings.validate_question_length(embed_too_long)

    ce = reranker.get_cross_encoder()
    max_ce_content = (
        min(config.RERANK_MAX_LENGTH, ce.model.config.max_position_embeddings)
        - config.RERANK_SPECIAL_TOKENS
        - config.RERANK_MIN_PASSAGE_TOKENS
    )
    assert reranker.validate_question_length("word " * max_ce_content, model=ce)
    with pytest.raises(token_limits.QuestionTooLongError, match="512"):
        reranker.validate_question_length("word " * (max_ce_content + 1), model=ce)


def test_passage_only_truncation_preserves_question_within_512_tokens():
    ce = reranker.get_cross_encoder()
    question = "How does write-ahead logging protect committed updates during a crash?"
    question_ids = reranker.validate_question_length(question, model=ce)
    passage = "A durable log records each committed change before dirty pages reach disk. " * 40
    budget = min(config.RERANK_MAX_LENGTH, ce.model.config.max_position_embeddings)
    input_ids, token_type_ids, attention_mask = reranker._encode_pair(
        ce.tokenizer, question_ids, passage, budget
    )
    assert len(input_ids) == budget
    assert input_ids[1 : 1 + len(question_ids)] == question_ids
    assert len(input_ids) == len(token_type_ids) == len(attention_mask)
    scores = reranker.score_pairs(question, [passage, "Unrelated sailing knots."])
    assert len(scores) == 2
    assert all(math.isfinite(value) for value in scores)
    assert scores[0] > scores[1]


def test_document_filtering_empty_database_fewer_than_ten_and_empty_selection(
    client: TestClient,
):
    question = "What does atomicity mean for a transaction?"
    assert client.post("/search", json={"question": question, "rerank": True}).json() == {
        "results": []
    }

    first = _upload(client, fx.DBMS_PAGES, "dbms.pdf")
    second = _upload(
        client,
        ["A deadlock happens when two transactions each hold a lock the other needs."],
        "deadlock.pdf",
    )
    reranked = client.post("/search", json={"question": question, "rerank": True}).json()
    assert reranked["reranked"] is True
    assert reranked["candidate_count"] == 3  # fewer than 10 available chunks
    assert [item["rank"] for item in reranked["results"]] == [1, 2, 3]
    assert sorted(item["original_rank"] for item in reranked["results"]) == [1, 2, 3]
    candidates = retrieval.search(question, k=10)
    assert {item["chunk_id"]: item["original_rank"] for item in reranked["results"]} == {
        item["chunk_id"]: position for position, item in enumerate(candidates, start=1)
    }

    filtered = client.post(
        "/search",
        json={
            "question": question,
            "rerank": True,
            "document_ids": [second["document_id"]],
        },
    ).json()
    assert filtered["reranked"] is True
    assert all(
        item["document_id"] == second["document_id"] for item in filtered["results"]
    )
    assert client.post(
        "/search", json={"question": question, "rerank": True, "document_ids": []}
    ).json() == {"results": []}
    assert first["document_id"] != second["document_id"]


def test_model_unavailable_falls_back_with_warning_but_programming_errors_propagate(
    client: TestClient, monkeypatch
):
    _upload(client, fx.DBMS_CONCEPT_PAGES[:4], "concepts.pdf")
    question = "What is a primary key?"
    baseline = client.post("/search", json={"question": question, "k": 3}).json()["results"]

    def unavailable():
        raise reranker.ModelUnavailableError("simulated offline cross-encoder")

    monkeypatch.setattr(reranker, "get_cross_encoder", unavailable)
    response = client.post("/search", json={"question": question, "k": 3, "rerank": True})
    assert response.status_code == 200
    body = response.json()
    assert body["reranked"] is False
    assert "Re-ranking unavailable" in body["rerank_warning"]
    assert "simulated offline cross-encoder" in body["rerank_warning"]
    assert [(r["chunk_id"], r["distance"]) for r in body["results"]] == [
        (r["chunk_id"], r["distance"]) for r in baseline
    ]

    def broken_code(question, candidates, batch_size=None):
        raise ZeroDivisionError("unrelated programming error")

    monkeypatch.setattr(reranker, "rerank_candidates", broken_code)
    with pytest.raises(ZeroDivisionError, match="unrelated programming error"):
        client.post("/search", json={"question": question, "k": 3, "rerank": True})
