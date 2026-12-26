"""Phase 4 tests for the frozen evaluation dataset, metrics and fallback detection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend import config, reranker
from evaluation import generate_pdfs, metrics, run as eval_run


def test_frozen_dataset_isolation_and_split_counts():
    manifest = json.loads(generate_pdfs.MANIFEST_PATH.read_text(encoding="utf-8"))
    assert generate_pdfs.build_manifest() == manifest
    assert manifest["evidence_verified"] is True
    assert len(manifest["pdfs"]) == 4
    assert manifest["total_chunks"] >= 30
    assert manifest["split_counts"] == {
        "dev": {"answerable": 5, "unanswerable": 2},
        "heldout": {"answerable": 15, "unanswerable": 3},
    }
    questions = generate_pdfs.load_questions()
    assert len(questions) == 25
    assert sum(q["answerable"] for q in questions) == 20
    assert sum(not q["answerable"] for q in questions) == 5

    groups: dict[str, set[str]] = {}
    for q in questions:
        groups.setdefault(q["paraphrase_group"], set()).add(q["split"])
    assert all(len(splits) == 1 for splits in groups.values())
    assert any(
        sum(
            1
            for other in questions
            if other["paraphrase_group"] == q["paraphrase_group"]
        )
        > 1
        for q in questions
    )
    assert not str(generate_pdfs.PDF_DIR).startswith(str(config.get_data_dir()))
    assert generate_pdfs.QUESTIONS_PATH.is_file()

    with pytest.raises(RuntimeError, match="Phase 7"):
        eval_run.run(split=config.EVAL_HELDOUT_SPLIT)


def test_metric_calculations_with_known_examples():
    ranks = [1, 2, 3, None, 1]
    assert metrics.hit_at_k(ranks, 1) == 0.4
    assert metrics.hit_at_k(ranks, 3) == 0.8
    assert metrics.hit_at_k(ranks, 10) == 0.8
    assert metrics.mrr_at_k(ranks, 3) == pytest.approx((1 + 0.5 + 1 / 3 + 0 + 1) / 5)
    assert metrics.mrr_at_k([None, None], 3) == 0.0
    assert metrics.median([10.0, 2.0, 6.0]) == 6.0
    assert metrics.median([]) is None

    rows = [
        {
            "question_id": "A",
            "answerable": True,
            "comparison_status": "complete",
            "baseline_rank": 3,
            "reranked_rank": 1,
            "candidate_relevant_rank": 3,
            "retrieval_ms": 10.0,
            "rerank_ms": 20.0,
            "total_ms": 30.0,
        },
        {
            "question_id": "B",
            "answerable": True,
            "comparison_status": "complete",
            "baseline_rank": 1,
            "reranked_rank": 2,
            "candidate_relevant_rank": 1,
            "retrieval_ms": 12.0,
            "rerank_ms": 22.0,
            "total_ms": 34.0,
        },
        {
            "question_id": "C",
            "answerable": False,
            "comparison_status": "complete",
            "baseline_rank": None,
            "reranked_rank": None,
            "candidate_relevant_rank": None,
            "retrieval_ms": 99.0,
            "rerank_ms": 99.0,
            "total_ms": 198.0,
        },
    ]
    agg = metrics.aggregate_metrics(rows)
    assert agg["answerable_count"] == 2
    assert agg["baseline"] == {"hit@1": 0.5, "hit@3": 1.0, "mrr@3": 0.6667}
    assert agg["reranked"] == {"hit@1": 0.5, "hit@3": 1.0, "mrr@3": 0.75}
    assert agg["initial_candidate_hit@10"] == 1.0
    assert agg["latency_ms"]["median_retrieval"] == 11.0
    assert agg["latency_ms"]["median_reranking"] == 21.0
    assert agg["latency_ms"]["median_total"] == 32.0
    assert agg["comparison"] == {
        "improved": ["A"],
        "unchanged": [],
        "regressed": ["B"],
        "lost_from_top3": [],
    }


def _isolated_eval(tmp_path, monkeypatch):
    runtime = tmp_path / "eval_runtime"

    def isolate(split):
        runtime.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("RAG_DATA_DIR", str(runtime / "data"))
        monkeypatch.setenv("RAG_CHROMA_DIR", str(runtime / "chroma"))
        monkeypatch.setenv(
            "RAG_INDEX_STATE_PATH", str(runtime / "data" / "index_state.json")
        )
        return runtime

    monkeypatch.setattr(eval_run, "_isolate_runtime", isolate)
    return runtime


def test_real_dev_comparison_uses_identical_candidates(tmp_path, monkeypatch):
    runtime = _isolated_eval(tmp_path, monkeypatch)
    result = eval_run.run(split=config.EVAL_DEV_SPLIT, out_dir=tmp_path / "results")
    assert result["status"] == "complete"
    assert result["failure_reason"] is None
    assert runtime.is_dir()
    assert config.get_data_dir() != str(config.ROOT_DIR / "data")
    assert result["corpus"]["total_chunks"] == 36
    assert result["aggregates"]["answerable_count"] == 5
    assert result["aggregates"]["initial_candidate_hit@10"] == 1.0
    assert result["memory"]["final"]["peak_working_set_mb"] > 0
    assert result["memory"]["final"]["peak_private_mb"] > 0

    dev_questions = [q for q in generate_pdfs.load_questions() if q["split"] == "dev"]
    assert [row["question_id"] for row in result["per_question"]] == [
        q["question_id"] for q in dev_questions
    ]
    for row in result["per_question"]:
        assert row["fallback_used"] is False
        assert row["comparison_status"] == "complete"
        candidate_ids = row["candidate_ids"]
        assert 0 < len(candidate_ids) <= config.RERANK_CANDIDATE_COUNT
        assert all(
            item["chunk_id"] in candidate_ids for item in row["baseline_top3"]
        )
        assert all(
            item["chunk_id"] in candidate_ids for item in row["reranked_top3"]
        )
        assert [item["original_rank"] for item in row["baseline_top3"]] == [1, 2, 3]
        assert [item["rank"] for item in row["reranked_top3"]] == [1, 2, 3]
        if row["answerable"]:
            assert row["candidate_relevant_rank"] is not None
        else:
            assert row["baseline_rank"] is None and row["reranked_rank"] is None


def test_evaluation_fallback_detection_never_counts_fallback_as_success(
    tmp_path, monkeypatch
):
    _isolated_eval(tmp_path, monkeypatch)

    def unavailable(question, candidates, batch_size=None):
        raise reranker.ModelUnavailableError("cross-encoder unavailable during eval")

    monkeypatch.setattr(eval_run.reranker, "rerank_candidates", unavailable)
    result = eval_run.run(split=config.EVAL_DEV_SPLIT, out_dir=tmp_path / "results")
    assert result["status"] == "failed_incomplete"
    assert result["aggregates"] is None
    assert "cross-encoder unavailable during eval" in result["failure_reason"]
    assert all(
        row["comparison_status"] == "failed_incomplete"
        and row["fallback_used"] is False
        and row["reranked_rank"] is None
        for row in result["per_question"]
    )
    saved = json.loads(
        next((tmp_path / "results").glob("dev_*.json")).read_text(encoding="utf-8")
    )
    assert saved["status"] == "failed_incomplete"
    assert saved["aggregates"] is None
