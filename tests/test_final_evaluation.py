"""Offline checks for Phase 7 reporting; never execute held-out questions."""
import pytest

from evaluation import final_evaluation, run


def test_heldout_requires_explicit_authorization():
    with pytest.raises(RuntimeError, match="reserved"):
        run.run(split="heldout")


def test_authorization_still_checks_frozen_manifest(monkeypatch):
    monkeypatch.setattr(run.generate_pdfs, "build_manifest", lambda: {})
    with pytest.raises(RuntimeError, match="dataset changed"):
        run.run(split="heldout", allow_heldout=True)


def test_unknown_split_is_not_authorized():
    with pytest.raises(RuntimeError, match="reserved"):
        run.run(split="unknown", allow_heldout=True)


def test_benchmark_nearest_rank_p95():
    result = final_evaluation.distribution(list(range(1, 51)))
    assert result["median_ms"] == 25.5
    assert result["p95_ms"] == 48
    assert result["n"] == 50


def test_artifact_writer_refuses_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(final_evaluation, "ROOT", tmp_path)
    final_evaluation.save("result.json", {"first": True})
    with pytest.raises(FileExistsError):
        final_evaluation.save("result.json", {"first": False})
