"""Run the frozen dev-split comparison: vector search vs cross-encoder re-ranking.

The heldout split requires explicit Phase 7 opt-in.
Candidates are retrieved once per question; both variants use that exact list.
Failures of the cross-encoder are recorded as incomplete comparisons and are
never treated as successful re-ranking results.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluation import generate_pdfs, metrics
from backend import config, embeddings, ingest, memory, reranker, retrieval, search_service

logger = logging.getLogger(__name__)
EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
MANIFEST_PATH = EVAL_DIR / "manifest.json"
CANDIDATE_COUNT = config.RERANK_CANDIDATE_COUNT


def _isolate_runtime(split: str) -> Path:
    runtime = EVAL_DIR / ".runtime" / split
    if runtime.exists():
        shutil.rmtree(runtime)
    runtime.mkdir(parents=True)
    os.environ["RAG_DATA_DIR"] = str(runtime / "data")
    os.environ["RAG_CHROMA_DIR"] = str(runtime / "chroma")
    os.environ["RAG_INDEX_STATE_PATH"] = str(runtime / "data" / "index_state.json")
    return runtime


def _rank_of(results: list[dict], question: dict) -> int | None:
    return metrics.first_relevant_rank(results, question)


def _annotate(candidates: list[dict], rank_field: str) -> list[dict]:
    return [
        {
            **item,
            "original_rank": position,
            rank_field: position,
            "rerank_score": None,
        }
        for position, item in enumerate(candidates, start=1)
    ]


def run(split: str = config.EVAL_DEV_SPLIT, out_dir: Path = RESULTS_DIR, *, allow_heldout: bool = False) -> dict[str, Any]:
    if split != config.EVAL_DEV_SPLIT and not (split == "heldout" and allow_heldout):
        raise RuntimeError(
            f"The '{split}' split is frozen and reserved for Phase 7; only '{config.EVAL_DEV_SPLIT}' may run in Phase 4."
        )

    frozen_manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if generate_pdfs.build_manifest() != frozen_manifest:
        raise RuntimeError("Evaluation dataset changed; frozen manifest no longer matches.")
    questions = [
        q for q in generate_pdfs.load_questions() if q["split"] == split
    ]
    if not questions:
        raise RuntimeError(f"No questions found for split '{split}'.")

    runtime = _isolate_runtime(split)
    before_load = memory.process_memory().as_dict()

    # Ingest only the isolated evaluation PDFs.
    for record in frozen_manifest["pdfs"]:
        path = generate_pdfs.PDF_DIR / record["filename"]
        ingested, duplicate = ingest.ingest_pdf(path.read_bytes(), record["filename"])
        assert not duplicate and ingested["document_id"] == record["document_id"]
        indexed = retrieval.index_document(ingested["document_id"])
        assert indexed["chunks_indexed"] == record["chunk_count"]
    collection, state = retrieval.current_collection()
    assert collection is not None and state is not None
    assert collection.count() == frozen_manifest["total_chunks"]

    # Warm-up calls are excluded from all timing measurements.
    warmup = "Warm up semantic search for evaluation."
    search_service.search(warmup, k=3, rerank=False)
    warmup_candidates = retrieval.search(warmup, k=CANDIDATE_COUNT)
    try:
        reranker.rerank_candidates(warmup, warmup_candidates)
        warmup_ok = True
        warmup_error = None
    except Exception as exc:
        warmup_ok = False
        warmup_error = f"{type(exc).__name__}: {exc}"

    after_warmup = memory.process_memory().as_dict()
    per_question: list[dict[str, Any]] = []
    first_failure: str | None = warmup_error

    for q in questions:
        question_text = q["question"]
        embeddings.validate_question_length(question_text)
        t0 = time.perf_counter()
        candidates = retrieval.search(question_text, k=CANDIDATE_COUNT)
        retrieval_ms = (time.perf_counter() - t0) * 1000.0
        baseline = _annotate(candidates[: config.DEFAULT_TOP_K], "rank")

        row: dict[str, Any] = {
            "question_id": q["question_id"],
            "answerable": q["answerable"],
            "question": question_text,
            "expected_document_ids": q["expected_document_ids"],
            "expected_pages": q["expected_pages"],
            "expected_evidence": q["expected_evidence"],
            "paraphrase_group": q["paraphrase_group"],
            "candidate_count": len(candidates),
            "candidate_ids": [c["chunk_id"] for c in candidates],
            "candidates": candidates,
            "candidate_relevant_rank": (
                _rank_of(candidates, q) if q["answerable"] else None
            ),
            "baseline_rank": _rank_of(baseline, q) if q["answerable"] else None,
            "reranked_rank": None,
            "retrieval_ms": round(retrieval_ms, 3),
            "rerank_ms": None,
            "total_ms": None,
            "fallback_used": False,
            "comparison_status": "complete" if warmup_ok else "failed_incomplete",
            "baseline_top3": [
                {
                    "chunk_id": item["chunk_id"],
                    "rank": item["rank"],
                    "original_rank": item["original_rank"],
                    "document_id": item["document_id"],
                    "filename": item["filename"],
                    "page": item["page"],
                    "distance": round(item["distance"], 6),
                }
                for item in baseline
            ],
            "reranked_top3": [],
        }
        if not warmup_ok:
            per_question.append(row)
            continue

        try:
            t1 = time.perf_counter()
            ordered = reranker.rerank_candidates(question_text, candidates)
            rerank_ms = (time.perf_counter() - t1) * 1000.0
        except Exception as exc:
            row["comparison_status"] = "failed_incomplete"
            row["rerank_error"] = f"{type(exc).__name__}: {exc}"
            if first_failure is None:
                first_failure = row["rerank_error"]
            per_question.append(row)
            continue

        top3 = ordered[: config.DEFAULT_TOP_K]
        row["reranked_candidates"] = ordered
        row["reranked_full_rank"] = _rank_of(ordered, q) if q["answerable"] else None
        row["reranked_rank"] = _rank_of(top3, q) if q["answerable"] else None
        row["rerank_ms"] = round(rerank_ms, 3)
        row["total_ms"] = round(retrieval_ms + rerank_ms, 3)
        row["reranked_top3"] = [
            {
                "chunk_id": item["chunk_id"],
                "rank": position,
                "original_rank": item["original_rank"],
                "document_id": item["document_id"],
                "filename": item["filename"],
                "page": item["page"],
                "distance": round(item["distance"], 6),
                "rerank_score": round(item["rerank_score"], 6),
            }
            for position, item in enumerate(top3, start=1)
        ]
        per_question.append(row)

    final_memory = memory.process_memory().as_dict()
    complete = all(row["comparison_status"] == "complete" for row in per_question)
    aggregates = (
        metrics.aggregate_metrics(per_question, peak_memory=final_memory)
        if complete
        else None
    )
    result = {
        "status": "complete" if complete else "failed_incomplete",
        "split": split,
        "dataset_version": frozen_manifest["dataset_version"],
        "question_sha256": frozen_manifest["question_sha256"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runtime_dir": f"evaluation/.runtime/{split}",
        "corpus": {
            "documents": [
                {
                    "filename": r["filename"],
                    "document_id": r["document_id"],
                    "chunk_count": r["chunk_count"],
                }
                for r in frozen_manifest["pdfs"]
            ],
            "total_chunks": frozen_manifest["total_chunks"],
        },
        "models": {
            "embedding": {
                "id": config.EMBEDDING_MODEL_ID,
                "revision": embeddings.get_model_revision(),
            },
            "reranker": {k: v for k, v in reranker.model_metadata().items() if k != "snapshot"} if warmup_ok else None,
        },
        "settings": {
            "candidate_count": CANDIDATE_COUNT,
            "top_k": config.DEFAULT_TOP_K,
            "rerank_batch_size": config.RERANK_BATCH_SIZE,
            "rerank_max_length": config.RERANK_MAX_LENGTH,
            "torch_threads": config.TORCH_THREADS,
            "min_free_ram_mb": config.RERANK_MIN_FREE_RAM_MB,
            "cuda": False,
        },
        "memory": {
            "before_model_load": before_load,
            "after_warmup": after_warmup,
            "final": final_memory,
            "reranker_load": reranker.memory_snapshots(),
        },
        "failure_reason": first_failure,
        "aggregates": aggregates,
        "per_question": per_question,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_path = out_dir / f"{split}_{stamp}.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"evaluation status: {result['status']}")
    print(f"results written: {output_path}")
    if aggregates:
        print("baseline:", aggregates["baseline"], "reranked:", aggregates["reranked"])
        print("initial candidate hit@10:", aggregates["initial_candidate_hit@10"])
        print("latency_ms:", aggregates["latency_ms"])
        print("peak memory:", final_memory)
        print("comparison:", aggregates["comparison"])
    else:
        print("comparison failed/incomplete:", first_failure)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", default=config.EVAL_DEV_SPLIT)
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--allow-heldout", action="store_true", help="Explicitly authorize final held-out retrieval evaluation")
    args = parser.parse_args()
    result = run(split=args.split, out_dir=args.out_dir, allow_heldout=args.allow_heldout)
    if result["status"] != "complete":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
