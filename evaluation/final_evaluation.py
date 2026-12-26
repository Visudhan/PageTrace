"""Phase 7 offline verification and development-only performance measurements."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

# Set before importing config (which loads .env without overriding environment).
os.environ["LLM_ENABLED"] = "0"
os.environ["RUN_LIVE_LLM_TESTS"] = "0"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from backend import config, embeddings, ingest, memory, reranker, retrieval
from evaluation import generate_pdfs, metrics, run

ROOT = Path(__file__).resolve().parent


def save(name, value):
    path = ROOT / name
    # Preserve original artifacts rather than silently overwriting a measurement.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def preflight():
    frozen = json.loads(generate_pdfs.MANIFEST_PATH.read_text(encoding="utf-8"))
    assert generate_pdfs.build_manifest() == frozen
    questions = generate_pdfs.load_questions()
    assert len({q["question_id"] for q in questions}) == len(questions)
    groups = {}
    for q in questions:
        groups.setdefault(q["paraphrase_group"], set()).add(q["split"])
    assert all(len(splits) == 1 for splits in groups.values())
    assert frozen["split_counts"] == {
        "dev": {"answerable": 5, "unanswerable": 2},
        "heldout": {"answerable": 15, "unanswerable": 3},
    }
    embedding = embeddings.get_model_snapshot()
    cross = reranker.get_model_snapshot()
    assert embedding[1] == frozen["chunking"]["embedding_model_revision"]
    assert cross[1] == config.RERANK_MODEL_REVISION
    assert metrics.hit_at_k([1, 3, None, 4], 3) == 0.5
    assert abs(metrics.mrr_at_k([1, 3, None, 4], 3) - 1 / 3) < 1e-12
    result = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "manifest": frozen,
        "manifest_sha256": hashlib.sha256(generate_pdfs.MANIFEST_PATH.read_bytes()).hexdigest(),
        "models": {
            name: {"revision": snap[1], "tokenizer_sha256": snap[2], "weights_sha256": snap[3]}
            for name, snap in [("embedding", embedding), ("cross_encoder", cross)]
        },
        "configuration": {
            "chunk_tokens": config.CHUNK_SIZE_TOKENS,
            "overlap_tokens": config.CHUNK_OVERLAP_TOKENS,
            "candidate_count": config.RERANK_CANDIDATE_COUNT,
            "top_k": config.DEFAULT_TOP_K,
            "embedding_dimension": config.EMBEDDING_DIM,
            "embedding_batch": config.EMBEDDING_BATCH_SIZE,
            "rerank_batch": config.RERANK_BATCH_SIZE,
            "rerank_max_length": config.RERANK_MAX_LENGTH,
            "threads": config.TORCH_THREADS,
            "distance": config.DISTANCE_METRIC,
            "llm_enabled": False,
        },
        "verification": {
            "frozen_manifest_pdf_hashes_document_ids_evidence": True,
            "unique_questions_disjoint_paraphrase_groups_split_counts": True,
            "metric_hand_calculation": True,
            "isolation": "Runner sets data, Chroma and index state under evaluation/.runtime/<split> before ingestion; only manifest PDFs are ingested.",
            "pre_execution_regressions": "63 frontend passed; 56 backend passed, 2 live skipped",
        },
    }
    save("pre_evaluation_verification.json", result)
    print("Pre-evaluation verification passed.")


def timed(fn, *args, **kwargs):
    start = time.perf_counter()
    value = fn(*args, **kwargs)
    return value, (time.perf_counter() - start) * 1000


def distribution(values):
    return {
        "n": len(values), "median_ms": statistics.median(values),
        "p95_ms": sorted(values)[math.ceil(0.95 * len(values)) - 1],
        "min_ms": min(values), "max_ms": max(values),
    }


def benchmark():
    # Fresh process; local model files/OS caches may already be warm.
    runtime = run._isolate_runtime("performance-dev")
    initial = memory.process_memory().as_dict()
    _, embedding_load = timed(embeddings.get_embedding_model)
    _, cross_load = timed(reranker.get_cross_encoder)
    manifest = json.loads(generate_pdfs.MANIFEST_PATH.read_text(encoding="utf-8"))
    ingestion, indexing, encoding = [], [], []
    original_encode = embeddings.encode_texts

    def measured_encode(*args, **kwargs):
        vectors, duration = timed(original_encode, *args, **kwargs)
        encoding.append(duration)
        return vectors

    embeddings.encode_texts = measured_encode
    try:
        for record in manifest["pdfs"]:
            (document, duplicate), duration = timed(
                ingest.ingest_pdf,
                (generate_pdfs.PDF_DIR / record["filename"]).read_bytes(),
                record["filename"],
            )
            assert not duplicate and document["document_id"] == record["document_id"]
            ingestion.append(duration)
            _, duration = timed(retrieval.index_document, document["document_id"])
            indexing.append(duration)
    finally:
        embeddings.encode_texts = original_encode
    collection, _ = retrieval.current_collection()
    assert collection.count() == manifest["total_chunks"]
    questions = [q for q in generate_pdfs.load_questions() if q["split"] == "dev" and q["answerable"]]

    def measure(q):
        start = time.perf_counter()
        candidates, baseline = timed(retrieval.search, q["question"], k=10)
        ordered, ranking = timed(reranker.rerank_candidates, q["question"], candidates)
        total = (time.perf_counter() - start) * 1000
        assert {c["chunk_id"] for c in candidates} == {c["chunk_id"] for c in ordered}
        return {"question_id": q["question_id"], "baseline_ms": baseline, "rerank_ms": ranking, "total_ms": total}

    cold = measure(questions[0])
    for q in questions:
        measure(q)
    rows = [dict(round=i + 1, **measure(q)) for i in range(10) for q in questions]
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "split": "dev", "corpus": "4 frozen synthetic PDFs, 36 chunks, 34614 PDF bytes",
        "hardware": {
            "cpu": "Intel Core i5-11400H @ 2.70 GHz", "cores": 6, "logical_processors": 12,
            "installed_ram_bytes": 8589934592, "os": "Windows 11 Home Single Language 10.0.26300",
            "python": platform.python_version(), "inference": "CPU only", "torch_threads": config.TORCH_THREADS,
        },
        "method": "Fresh process, cached offline weights; 1 first search, 5 excluded warmups, 10 rounds x 5 answerable development questions. P95 uses nearest-rank ceil(.95*n). No HTTP/UI overhead.",
        "cold_process_ms": {
            "embedding_model_load_including_imports": embedding_load,
            "cross_encoder_model_load": cross_load,
            "pdf_processing_including_extraction_chunking_persistence": sum(ingestion),
            "document_embedding_generation": sum(encoding),
            "index_creation_inclusive_embeddings": sum(indexing),
            "index_creation_excluding_embeddings": sum(indexing) - sum(encoding),
        },
        "first_search_after_indexing": cold,
        "warm": {key: distribution([r[key] for r in rows]) for key in ["baseline_ms", "rerank_ms", "total_ms"]},
        "samples": rows,
        "memory_before": initial, "memory_final": memory.process_memory().as_dict(),
        "vector_database_storage_bytes": sum(p.stat().st_size for p in (runtime / "chroma").rglob("*") if p.is_file()),
        "limitations": "One cold-process observation, no reboot/disk-cache flush; memory is process-level Windows high-water counters (MiB despite _mb keys), not total machine usage. Index-exclusive time is inclusive time minus measured embedding calls.",
    }
    save("performance_results.json", result)
    print(json.dumps({k: v for k, v in result.items() if k != "samples"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preflight", "benchmark"])
    args = parser.parse_args()
    preflight() if args.action == "preflight" else benchmark()
