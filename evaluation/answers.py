"""Dev-only evaluation of grounded answer generation and citations.

The heldout split is locked until Phase 7: only `dev` may be evaluated here.
Default provider is a deterministic offline extractive mock so the full answer
pipeline can be verified without network calls or API keys. A live Gemini run
requires explicit opt-in (RUN_LIVE_LLM_EVAL=1, LLM_ENABLED=1, key in .env) and
uses only the synthetic evaluation PDFs. No API key or private text is logged.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend import answers as answer_service
from backend import citations, config, embeddings, ingest, llm_provider, memory, reranker, retrieval
from evaluation import generate_pdfs, metrics

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
MANIFEST_PATH = EVAL_DIR / "manifest.json"

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "does", "do", "for",
        "from", "has", "have", "how", "if", "in", "is", "it", "its", "made", "many",
        "max", "maximum", "must", "of", "on", "or", "same", "that", "the", "their",
        "this", "to", "was", "were", "what", "when", "where", "which", "who", "with",
    }
)
_UNIT_WORDS = frozenset(
    {"milliseconds", "seconds", "minutes", "hours", "bytes", "sailboats", "dollars", "percent"}
)
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
_WORD = re.compile(r"[a-z0-9]+")


class ExtractiveGroundedProvider(llm_provider.MockProvider):
    """Offline deterministic baseline: quote the most relevant evidence sentence.

    Uses only the question and the passages supplied in the prompt; it never
    reads expected_evidence labels. Abstains on numeric/unit words missing from
    the passages (the simple analog of an unsupported question).
    """

    def __init__(self) -> None:
        super().__init__([])

    def generate(self, system_instruction, user_input, schema, max_output_tokens):
        question = user_input.splitlines()[0].removeprefix("Question: ").strip()
        question_words = set(_WORD.findall(question.lower())) - _STOPWORDS
        required_units = question_words & _UNIT_WORDS
        question_numbers = set(_NUMBER.findall(question))

        passages: list[tuple[str, str]] = []
        current_id: str | None = None
        current_lines: list[str] = []
        for line in user_input.splitlines():
            match = re.match(r"^\[(S\d+)\] (.+)$", line.strip())
            if match:
                if current_id is not None:
                    passages.append((current_id, " ".join(current_lines)))
                current_id, first = match.groups()
                current_lines = [first.strip()]
            elif current_id is not None and not line.startswith("<<<END_EVIDENCE_"):
                current_lines.append(line.strip())
        if current_id is not None:
            passages.append((current_id, " ".join(current_lines)))

        best: tuple[int, str, str] | None = None
        for source_id, passage in passages:
            for sentence in re.split(r"(?<=\.)\s+", passage.strip()):
                words = set(_WORD.findall(sentence.lower()))
                if required_units - words or question_numbers - set(_NUMBER.findall(sentence)):
                    continue
                score = len(question_words & words)
                if score >= 2 and (best is None or score >= best[0]):
                    best = (score, source_id, sentence.strip())

        if best is None:
            payload = {"status": "insufficient_evidence", "answer": "", "claims": []}
        else:
            _, source_id, sentence = best
            payload = {
                "status": "answer",
                "answer": f"{sentence} [{source_id}].",
                "claims": [{"text": sentence, "source_ids": [source_id]}],
            }
        self.responses.insert(0, json.dumps(payload))
        return super().generate(
            system_instruction, user_input, schema, max_output_tokens
        )


def _isolate_runtime() -> Path:
    runtime = EVAL_DIR / ".runtime" / "answers_dev"
    if runtime.exists():
        shutil.rmtree(runtime)
    runtime.mkdir(parents=True)
    os.environ["RAG_DATA_DIR"] = str(runtime / "data")
    os.environ["RAG_CHROMA_DIR"] = str(runtime / "chroma")
    os.environ["RAG_INDEX_STATE_PATH"] = str(runtime / "data" / "index_state.json")
    return runtime


def _tokens(text: str) -> set[str]:
    return {word for word in _WORD.findall(text.lower()) if word not in _STOPWORDS}


def _resolve_provider(mode: str) -> tuple[Any, str]:
    if mode == "mock":
        return ExtractiveGroundedProvider(), "offline_extractive_mock"
    if mode != "gemini":
        raise ValueError(f"Unsupported evaluation provider: {mode}")
    if os.environ.get("RUN_LIVE_LLM_EVAL", "0").strip().lower() not in {"1", "true", "yes"}:
        raise RuntimeError(
            "Live Gemini evaluation requires RUN_LIVE_LLM_EVAL=1 and LLM_ENABLED=1 "
            "(synthetic evaluation PDFs only)."
        )
    if not config.LLM_ENABLED:
        raise RuntimeError("Live Gemini evaluation requires LLM_ENABLED=1.")
    provider = llm_provider.create_provider()
    if provider is None:
        raise RuntimeError("No live provider configured.")
    return provider, "live_gemini"


def run(provider_mode: str = "mock", out_dir: Path = RESULTS_DIR) -> dict[str, Any]:
    frozen_manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if generate_pdfs.build_manifest() != frozen_manifest:
        raise RuntimeError("Evaluation dataset changed; frozen manifest no longer matches.")
    questions = [
        q for q in generate_pdfs.load_questions() if q["split"] == config.EVAL_DEV_SPLIT
    ]
    if not questions:
        raise RuntimeError("No dev questions found.")

    provider, provider_kind = _resolve_provider(provider_mode)
    runtime = _isolate_runtime()
    before_load = memory.process_memory().as_dict()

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
    warmup = "Warm up grounded answer pipeline for evaluation."
    warm_provider = ExtractiveGroundedProvider()
    answer_service.answer_question(warmup, provider=warm_provider)
    after_warmup = memory.process_memory().as_dict()

    per_question: list[dict[str, Any]] = []
    for q in questions:
        embeddings.validate_question_length(q["question"])
        body = answer_service.answer_question(
            q["question"],
            context_passages=config.DEFAULT_ANSWER_CONTEXT_PASSAGES,
            rerank=True,
            provider=provider,
        )
        expected_docs = set(q["expected_document_ids"])
        expected_pages = set(q["expected_pages"])
        evidence_tokens = _tokens(q["expected_evidence"])
        answer_tokens = _tokens(body["answer"] or "")
        excerpt_tokens = _tokens(" ".join(c["excerpt"] for c in body["citations"]))
        evidence_overlap = (
            round(len(evidence_tokens & (answer_tokens | excerpt_tokens)) / len(evidence_tokens), 4)
            if evidence_tokens
            else None
        )
        supported_claims = 0
        for claim in body["claims"]:
            cited_excerpts = [
                c["excerpt"] for c in body["citations"] if c["source_id"] in claim["source_ids"]
            ]
            if cited_excerpts and citations.claim_is_supported(claim["text"], cited_excerpts):
                supported_claims += 1
        unsupported_claims = len(body["claims"]) - supported_claims
        citation_correct = bool(
            body["citations"]
            and any(
                c["document_id"] in expected_docs and int(c["page"]) in expected_pages
                for c in body["citations"]
            )
        )
        if q["answerable"]:
            correct_abstention = None
            unnecessary_abstention = body["status"] == "insufficient_evidence"
            answer_correct = (
                body["status"] == "answer"
                and citation_correct
                and unsupported_claims == 0
                and (evidence_overlap or 0) >= 0.6
            )
        else:
            correct_abstention = body["status"] == "insufficient_evidence"
            unnecessary_abstention = None
            answer_correct = correct_abstention

        per_question.append(
            {
                "question_id": q["question_id"],
                "answerable": q["answerable"],
                "question": q["question"],
                "paraphrase_group": q["paraphrase_group"],
                "status": body["status"],
                "answer": body["answer"],
                "error": body["error"],
                "citation_correct": citation_correct,
                "citations": [
                    {
                        "source_id": c["source_id"],
                        "document_id": c["document_id"],
                        "filename": c["filename"],
                        "page": c["page"],
                        "retrieval_rank": c["retrieval_rank"],
                        "original_rank": c["original_rank"],
                        "rerank_score": c["rerank_score"],
                    }
                    for c in body["citations"]
                ],
                "claim_count": len(body["claims"]),
                "supported_claims": supported_claims,
                "unsupported_claims": unsupported_claims,
                "expected_evidence_token_overlap": evidence_overlap,
                "answer_correct_proxy": answer_correct,
                "correct_abstention": correct_abstention,
                "unnecessary_abstention": unnecessary_abstention,
                "reranked": body["reranked"],
                "rerank_warning": body["rerank_warning"],
                "usage": body["usage"],
                "latency_ms": body["latency_ms"],
            }
        )

    final_memory = memory.process_memory().as_dict()
    answerable = [row for row in per_question if row["answerable"]]
    unanswerable = [row for row in per_question if not row["answerable"]]
    input_tokens = [row["usage"]["input_tokens"] for row in per_question if row["usage"]["input_tokens"] is not None]
    output_tokens = [row["usage"]["output_tokens"] for row in per_question if row["usage"]["output_tokens"] is not None]
    # Gemini 3.5 Flash Lite paid rates USD per 1M tokens (free tier = $0).
    estimated_cost_usd = (
        round((sum(input_tokens) * 0.30 + sum(output_tokens) * 2.50) / 1_000_000, 6)
        if input_tokens and output_tokens
        else 0.0
    )
    aggregates = {
        "answerable_count": len(answerable),
        "unanswerable_count": len(unanswerable),
        "answer_correct_proxy": round(
            sum(1 for r in answerable if r["answer_correct_proxy"]) / len(answerable), 4
        ),
        "citation_correctness": round(
            sum(1 for r in answerable if r["citation_correct"]) / len(answerable), 4
        ),
        "faithfulness": round(
            sum(r["supported_claims"] for r in per_question) / max(1, sum(r["claim_count"] for r in per_question)),
            4,
        ),
        "unsupported_claims": sum(r["unsupported_claims"] for r in per_question),
        "correct_abstentions": f"{sum(1 for r in unanswerable if r['correct_abstention'])}/{len(unanswerable)}",
        "unnecessary_abstentions": f"{sum(1 for r in answerable if r['unnecessary_abstention'])}/{len(answerable)}",
        "latency_ms": {
            "median_generation": metrics.median([r["latency_ms"]["generation"] for r in per_question]),
            "mean_generation": metrics.mean([r["latency_ms"]["generation"] for r in per_question]),
            "p95_generation": metrics.p95([r["latency_ms"]["generation"] for r in per_question]),
            "median_end_to_end": metrics.median([r["latency_ms"]["total"] for r in per_question]),
            "mean_end_to_end": metrics.mean([r["latency_ms"]["total"] for r in per_question]),
            "p95_end_to_end": metrics.p95([r["latency_ms"]["total"] for r in per_question]),
        },
        "tokens": {
            "total_input": sum(input_tokens) if input_tokens else None,
            "total_output": sum(output_tokens) if output_tokens else None,
            "median_input": metrics.median(input_tokens),
            "median_output": metrics.median(output_tokens),
            "estimated_paid_cost_usd": estimated_cost_usd,
        },
        "peak_memory": final_memory,
    }
    result = {
        "status": "complete",
        "split": config.EVAL_DEV_SPLIT,
        "provider_kind": provider_kind,
        "provider": getattr(provider, "name", None),
        "model": getattr(provider, "model", None),
        "dataset_version": frozen_manifest["dataset_version"],
        "question_sha256": frozen_manifest["question_sha256"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runtime_dir": str(runtime),
        "memory": {
            "before_model_load": before_load,
            "after_warmup": after_warmup,
            "final": final_memory,
            "reranker_load": reranker.memory_snapshots(),
        },
        "settings": {
            "context_passages": config.DEFAULT_ANSWER_CONTEXT_PASSAGES,
            "rerank": True,
            "claim_support_threshold": config.ANSWER_CLAIM_SUPPORT_THRESHOLD,
            "max_output_tokens": config.ANSWER_MAX_OUTPUT_TOKENS,
        },
        "aggregates": aggregates,
        "per_question": per_question,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_path = out_dir / f"answers_{config.EVAL_DEV_SPLIT}_{provider_kind}_{stamp}.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"evaluation status: {result['status']} ({provider_kind})")
    print(f"results written: {output_path}")
    print("aggregates:", json.dumps(aggregates, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("mock", "gemini"), default="mock")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    run(provider_mode=args.provider, out_dir=args.out_dir)


if __name__ == "__main__":
    main()
