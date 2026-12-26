"""Lazy CPU cross-encoder re-ranking with explicit token-budget control.

Only one CrossEncoder instance is kept per process. Model loading uses the
pinned snapshot revision and downloads only the required files. Questions are
never truncated; passages are truncated to preserve the full question inside
the 512-token budget.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import os
from pathlib import Path
from typing import Any

from backend import config, memory
from backend.token_limits import QuestionTooLongError

logger = logging.getLogger(__name__)

_MEMORY_LOG: dict[str, memory.MemorySnapshot] = {}


class RerankerError(RuntimeError):
    """Base error for cross-encoder re-ranking."""


class ModelUnavailableError(RerankerError):
    """Expected model/runtime failure that allows falling back to baseline search."""


class _MemoryPressure(RuntimeError):
    """Internal signal used to retry inference with a smaller batch."""


def memory_snapshots() -> dict[str, dict[str, float]]:
    """Return memory readings taken around model loading (for diagnostics)."""
    return {key: snapshot.as_dict() for key, snapshot in _MEMORY_LOG.items()}


def model_metadata() -> dict[str, Any]:
    """Describe the pinned cross-encoder snapshot and runtime settings."""
    snapshot, revision, tokenizer_sha, weights_sha = get_model_snapshot()
    return {
        "model_id": config.RERANK_MODEL_ID,
        "revision": revision,
        "snapshot": str(snapshot),
        "tokenizer_sha256": tokenizer_sha,
        "weights_sha256": weights_sha,
        "max_length": config.RERANK_MAX_LENGTH,
        "batch_size": config.RERANK_BATCH_SIZE,
        "threads": config.TORCH_THREADS,
    }


@functools.lru_cache(maxsize=1)
def get_model_snapshot() -> tuple[Path, str, str, str]:
    """Resolve the pinned cross-encoder snapshot as (path, revision, hashes)."""
    from huggingface_hub import snapshot_download

    patterns = list(config.RERANK_FILES)
    try:
        snapshot = Path(
            snapshot_download(
                config.RERANK_MODEL_ID,
                revision=config.RERANK_MODEL_REVISION,
                allow_patterns=patterns,
                local_files_only=True,
            )
        )
    except Exception as cache_exc:
        logger.info(
            "Cross-encoder not cached locally (%s); downloading pinned revision %s",
            cache_exc,
            config.RERANK_MODEL_REVISION,
        )
        try:
            snapshot = Path(
                snapshot_download(
                    config.RERANK_MODEL_ID,
                    revision=config.RERANK_MODEL_REVISION,
                    allow_patterns=patterns,
                )
            )
        except Exception as download_exc:
            raise ModelUnavailableError(
                f"Could not load or download {config.RERANK_MODEL_ID} at "
                f"{config.RERANK_MODEL_REVISION}: {download_exc}"
            ) from download_exc

    tokenizer_path = snapshot / "tokenizer.json"
    weights_path = snapshot / "model.safetensors"
    if not tokenizer_path.is_file() or not weights_path.is_file():
        raise ModelUnavailableError(
            f"Incomplete cross-encoder snapshot at {snapshot}: missing tokenizer or weights."
        )
    tokenizer_sha = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
    weights_sha = hashlib.sha256(weights_path.read_bytes()).hexdigest()
    return snapshot, snapshot.name, tokenizer_sha, weights_sha


def _is_memory_error(exc: BaseException) -> bool:
    """Detect memory/allocation failures without hiding programming errors."""
    if isinstance(exc, MemoryError):
        return True
    message = str(exc).lower()
    return any(
        phrase in message
        for phrase in (
            "out of memory",
            "not enough memory",
            "bad_alloc",
            "memory allocation",
            "malloc",
            "calloc",
            "oom",
        )
    )


@functools.lru_cache(maxsize=1)
def get_cross_encoder():
    """Load the pinned cross-encoder once, on CPU, with a RAM preflight check."""
    before = memory.process_memory()
    _MEMORY_LOG["before_cross_encoder"] = before
    logger.info(
        "Cross-encoder preflight: available RAM %.1f MB (minimum %.1f MB), "
        "process working set %.1f MB, private %.1f MB",
        before.available_ram_mb,
        config.RERANK_MIN_FREE_RAM_MB,
        before.working_set_mb,
        before.private_mb,
    )
    if before.available_ram_mb < config.RERANK_MIN_FREE_RAM_MB:
        raise ModelUnavailableError(
            f"Available RAM {before.available_ram_mb:.1f} MB is below the "
            f"configured {config.RERANK_MIN_FREE_RAM_MB:.1f} MB threshold."
        )

    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    try:
        import torch
        from sentence_transformers import CrossEncoder
    except Exception as exc:
        raise ModelUnavailableError(f"Could not import re-ranking libraries: {exc}") from exc

    torch.set_num_threads(config.TORCH_THREADS)
    snapshot, revision, _, _ = get_model_snapshot()
    logger.info(
        "Loading cross-encoder snapshot %s on CPU (%d threads, batch size %d)",
        revision,
        config.TORCH_THREADS,
        config.RERANK_BATCH_SIZE,
    )
    try:
        model = CrossEncoder(str(snapshot), device="cpu", local_files_only=True)
        model.model.eval()
    except Exception as exc:
        raise ModelUnavailableError(
            f"Could not load cross-encoder snapshot {revision}: {exc}"
        ) from exc

    max_position = int(getattr(model.model.config, "max_position_embeddings", 0))
    if max_position < config.RERANK_MAX_LENGTH:
        raise ModelUnavailableError(
            f"Cross-encoder position limit {max_position} is below "
            f"{config.RERANK_MAX_LENGTH} tokens."
        )
    tokenizer = getattr(model, "tokenizer", None)
    if tokenizer is None or not hasattr(tokenizer, "encode"):
        raise ModelUnavailableError("Cross-encoder tokenizer is unavailable.")

    after = memory.process_memory()
    _MEMORY_LOG["after_cross_encoder"] = after
    logger.info(
        "Cross-encoder loaded: available RAM %.1f MB, process working set %.1f MB "
        "(peak %.1f MB), private %.1f MB (peak %.1f MB)",
        after.available_ram_mb,
        after.working_set_mb,
        after.peak_working_set_mb,
        after.private_mb,
        after.peak_private_mb,
    )
    return model


def validate_question_length(question: str, model=None) -> list[int]:
    """Return question token IDs or raise QuestionTooLongError (no truncation)."""
    if model is None:
        model = get_cross_encoder()
    tokenizer = model.tokenizer
    budget = min(config.RERANK_MAX_LENGTH, int(model.model.config.max_position_embeddings))
    question_budget = budget - config.RERANK_SPECIAL_TOKENS - config.RERANK_MIN_PASSAGE_TOKENS
    question_ids = list(tokenizer.encode(question, add_special_tokens=False))
    if len(question_ids) > question_budget:
        raise QuestionTooLongError(
            f"Question is {len(question_ids)} tokens, exceeding the cross-encoder "
            f"budget of {question_budget} content tokens (combined limit "
            f"{budget} tokens including special tokens and at least "
            f"{config.RERANK_MIN_PASSAGE_TOKENS} passage tokens). Shorten the question."
        )
    return question_ids


def _encode_pair(
    tokenizer: Any,
    question_ids: list[int],
    passage: str,
    budget: int,
) -> tuple[list[int], list[int], list[int]]:
    """Build [CLS] question [SEP] passage [SEP] with passage-only truncation."""
    passage_budget = budget - config.RERANK_SPECIAL_TOKENS - len(question_ids)
    passage_ids = list(
        tokenizer.encode(
            passage,
            add_special_tokens=False,
            truncation=True,
            max_length=passage_budget,
        )
    )
    cls_id = tokenizer.cls_token_id
    sep_id = tokenizer.sep_token_id
    pad_id = tokenizer.pad_token_id
    if any(token_id is None for token_id in (cls_id, sep_id, pad_id)):
        raise ModelUnavailableError("Cross-encoder tokenizer is missing special token IDs.")

    input_ids = [cls_id] + question_ids + [sep_id] + passage_ids + [sep_id]
    token_type_ids = [0] * (len(question_ids) + 2) + [1] * (len(passage_ids) + 1)
    attention_mask = [1] * len(input_ids)
    if len(input_ids) > budget:
        raise ModelUnavailableError(
            f"Encoded pair has {len(input_ids)} tokens, exceeding the {budget}-token limit."
        )
    return input_ids, token_type_ids, attention_mask


def _run_batch(model: Any, batch: list[tuple[list[int], list[int], list[int]]]) -> list[float]:
    import torch

    tokenizer = model.tokenizer
    pad_id = tokenizer.pad_token_id
    width = max(len(item[0]) for item in batch)
    input_ids = [item[0] + [pad_id] * (width - len(item[0])) for item in batch]
    token_type_ids = [item[1] + [0] * (width - len(item[1])) for item in batch]
    attention_mask = [item[2] + [0] * (width - len(item[2])) for item in batch]
    try:
        with torch.inference_mode():
            logits = model.model(
                input_ids=torch.tensor(input_ids, dtype=torch.long),
                token_type_ids=torch.tensor(token_type_ids, dtype=torch.long),
                attention_mask=torch.tensor(attention_mask, dtype=torch.long),
            ).logits.squeeze(-1)
            scores = model.activation_fn(logits)
            return [float(value) for value in scores.cpu().tolist()]
    except (RuntimeError, MemoryError) as exc:
        if _is_memory_error(exc):
            raise _MemoryPressure(str(exc)) from exc
        raise


def score_pairs(
    question: str,
    passages: list[str],
    batch_size: int | None = None,
) -> list[float]:
    """Return raw cross-encoder relevance scores for (question, passage) pairs."""
    if not passages:
        return []
    model = get_cross_encoder()
    question_ids = validate_question_length(question, model=model)
    budget = min(config.RERANK_MAX_LENGTH, int(model.model.config.max_position_embeddings))
    encoded = [
        _encode_pair(model.tokenizer, question_ids, passage, budget) for passage in passages
    ]
    effective_batch = max(1, int(batch_size or config.RERANK_BATCH_SIZE))
    try:
        scores: list[float] = []
        for start in range(0, len(encoded), effective_batch):
            scores.extend(_run_batch(model, encoded[start : start + effective_batch]))
        return scores
    except (_MemoryPressure, MemoryError) as exc:
        if effective_batch == 1:
            raise ModelUnavailableError(
                f"Cross-encoder inference ran out of memory even with batch size 1: {exc}"
            ) from exc
        logger.warning(
            "Cross-encoder memory pressure at batch size %d (%s); retrying with batch size 1.",
            effective_batch,
            exc,
        )
        try:
            scores = []
            for item in encoded:
                scores.extend(_run_batch(model, [item]))
            return scores
        except (_MemoryPressure, MemoryError) as retry_exc:
            raise ModelUnavailableError(
                f"Cross-encoder inference ran out of memory with batch size 1: {retry_exc}"
            ) from retry_exc


def rerank_candidates(
    question: str,
    candidates: list[dict[str, Any]],
    batch_size: int | None = None,
) -> list[dict[str, Any]]:
    """Score candidates and return them ordered by descending relevance score.

    Adds `original_rank` (1-based position in the input list) and `rerank_score`
    without altering any existing field such as `distance`.
    """
    if not candidates:
        return []
    scores = score_pairs(
        question,
        [str(item["text"]) for item in candidates],
        batch_size=batch_size,
    )
    scored = [
        {
            **item,
            "original_rank": int(item.get("original_rank", position)),
            "rerank_score": float(score),
        }
        for position, (item, score) in enumerate(zip(candidates, scores), start=1)
    ]
    scored.sort(key=lambda item: (-item["rerank_score"], item["original_rank"]))
    return scored
