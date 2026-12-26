"""Lazy MiniLM embeddings on CPU.

PyTorch and sentence-transformers are imported only when an embedding is
actually requested, so /health and Phase 2 endpoints stay lightweight.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import os
from pathlib import Path

import numpy as np

from backend import config
from backend.token_limits import QuestionTooLongError

logger = logging.getLogger(__name__)


class ModelSnapshotError(RuntimeError):
    """Raised when the MiniLM snapshot cannot be found or is unusable."""


@functools.lru_cache(maxsize=1)
def get_model_snapshot() -> tuple[Path, str, str, str]:
    """Resolve the local MiniLM snapshot and return (path, revision, hashes).

    Returns the snapshot directory, its Hugging Face commit revision, the
    SHA-256 of tokenizer.json, and the SHA-256 of the model weights file.
    These identifiers make index versioning explicit.
    """
    from huggingface_hub import snapshot_download

    try:
        snapshot = Path(
            snapshot_download(config.EMBEDDING_MODEL_ID, local_files_only=True)
        )
    except Exception as cache_exc:
        logger.info(
            "MiniLM not cached locally (%s); downloading %s",
            cache_exc,
            config.EMBEDDING_MODEL_ID,
        )
        try:
            snapshot = Path(snapshot_download(config.EMBEDDING_MODEL_ID))
        except Exception as download_exc:
            raise ModelSnapshotError(
                f"Could not load or download {config.EMBEDDING_MODEL_ID}: {download_exc}"
            ) from download_exc

    revision = snapshot.name
    tokenizer_path = snapshot / "tokenizer.json"
    weights_path = snapshot / "model.safetensors"
    if not weights_path.is_file():
        weights_path = snapshot / "pytorch_model.bin"
    if not tokenizer_path.is_file() or not weights_path.is_file():
        raise ModelSnapshotError(
            f"Incomplete MiniLM snapshot at {snapshot}: missing tokenizer or weights."
        )

    tokenizer_sha = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
    weights_sha = hashlib.sha256(weights_path.read_bytes()).hexdigest()
    return snapshot, revision, tokenizer_sha, weights_sha


def get_model_revision() -> str:
    """Return the actual cached model weights revision (commit SHA)."""
    return get_model_snapshot()[1]


@functools.lru_cache(maxsize=1)
def get_embedding_model():
    """Load the cached MiniLM model once per process, on CPU, with 4 threads."""
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(config.TORCH_THREADS)
    snapshot, revision, _, _ = get_model_snapshot()
    logger.info("Loading MiniLM snapshot %s on CPU (%d threads)", revision, config.TORCH_THREADS)

    model = SentenceTransformer(str(snapshot), device="cpu", local_files_only=True)

    # The cached tokenizer.json has padding and truncation at 128 tokens baked in.
    # Disabling both on the underlying fast tokenizer guarantees 200-token chunks
    # are never silently truncated before embedding.
    backend_tokenizer = getattr(getattr(model, "tokenizer", None), "backend_tokenizer", None)
    if backend_tokenizer is not None and hasattr(backend_tokenizer, "no_truncation"):
        backend_tokenizer.no_truncation()
        backend_tokenizer.no_padding()
    elif hasattr(model, "tokenizer") and hasattr(model.tokenizer, "no_truncation"):
        model.tokenizer.no_truncation()
        model.tokenizer.no_padding()

    if backend_tokenizer is not None and getattr(backend_tokenizer, "truncation", None):
        raise ModelSnapshotError("MiniLM tokenizer still has truncation enabled.")
    if model.max_seq_length < config.MINILM_MAX_SEQ_LENGTH:
        raise ModelSnapshotError(
            f"MiniLM max_seq_length {model.max_seq_length} is below "
            f"{config.MINILM_MAX_SEQ_LENGTH} (200 content tokens + special tokens)."
        )
    dim_fn = getattr(model, "get_embedding_dimension", None) or getattr(
        model, "get_sentence_embedding_dimension"
    )
    if dim_fn() != config.EMBEDDING_DIM:
        raise ModelSnapshotError(
            f"Expected {config.EMBEDDING_DIM}-dimensional embeddings, got {dim_fn()}."
        )
    return model


def encode_texts(texts: list[str], batch_size: int | None = None) -> np.ndarray:
    """Return L2-normalized (n, 384) float32 embeddings using configurable batches."""
    if not texts:
        return np.empty((0, config.EMBEDDING_DIM), dtype=np.float32)
    model = get_embedding_model()
    effective_batch = max(1, int(batch_size or config.EMBEDDING_BATCH_SIZE))
    vectors = model.encode(
        list(texts),
        batch_size=effective_batch,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors, dtype=np.float32)


def validate_question_length(question: str) -> int:
    """Reject questions that exceed MiniLM's 256-token limit (no silent truncation).

    Returns the token count including [CLS] and [SEP].
    """
    tokenizer = get_embedding_model().tokenizer
    token_ids = tokenizer.encode(question, add_special_tokens=True)
    count = len(token_ids)
    if count > config.MINILM_MAX_SEQ_LENGTH:
        raise QuestionTooLongError(
            f"Question is {count} tokens including special tokens, which exceeds "
            f"the embedding model limit of {config.MINILM_MAX_SEQ_LENGTH} tokens. "
            "Shorten the question."
        )
    return count


def embed_query(question: str) -> list[float]:
    """Embed one search question as a normalized 384-value list."""
    validate_question_length(question)
    return encode_texts([question])[0].tolist()
