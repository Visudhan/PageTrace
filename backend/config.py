"""Small, lightweight settings for Phases 2-4 (models load lazily)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
# Backend-only secrets and settings from root .env (never from the frontend).
load_dotenv(ROOT_DIR / ".env", override=False)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
CHUNK_SIZE_TOKENS = 200
CHUNK_OVERLAP_TOKENS = 30

TOKENIZER_REPO_ID = "sentence-transformers/all-MiniLM-L6-v2"
TOKENIZER_FILENAME = "tokenizer.json"
TOKENIZER_URL = (
    f"https://huggingface.co/{TOKENIZER_REPO_ID}/resolve/main/{TOKENIZER_FILENAME}"
)

# Phase 3: embeddings and vector search
EMBEDDING_MODEL_ID = TOKENIZER_REPO_ID
EMBEDDING_DIM = 384
MINILM_MAX_SEQ_LENGTH = 256  # 200 content tokens + [CLS]/[SEP] = 202
EMBEDDING_BATCH_SIZE = max(1, int(os.environ.get("EMBEDDING_BATCH_SIZE", "2")))
TORCH_THREADS = max(1, min(4, int(os.environ.get("OMP_NUM_THREADS", "4"))))
CHROMA_COLLECTION_PREFIX = "chunks"
INDEX_STATE_FILENAME = "index_state.json"
SCHEMA_VERSION = 1
DISTANCE_METRIC = "cosine"
DEFAULT_TOP_K = 3
MAX_TOP_K = 20

# Phase 4: cross-encoder re-ranking
RERANK_MODEL_ID = "cross-encoder/ms-marco-MiniLM-L6-v2"
RERANK_MODEL_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
RERANK_FILES = (
    "config.json",
    "model.safetensors",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
)
RERANK_MAX_LENGTH = 512  # [CLS] question [SEP] passage [SEP], capped at model limit
RERANK_SPECIAL_TOKENS = 3
RERANK_MIN_PASSAGE_TOKENS = 32
RERANK_BATCH_SIZE = max(1, int(os.environ.get("RERANK_BATCH_SIZE", "2")))
RERANK_ENABLED = os.environ.get("RERANK_ENABLED", "0").strip().lower() in {
    "1", "true", "yes", "on"
}
RERANK_MIN_FREE_RAM_MB = max(
    0, int(os.environ.get("RERANK_MIN_FREE_RAM_MB", "512"))
)
RERANK_CANDIDATE_COUNT = 10
EVAL_DEV_SPLIT = "dev"
EVAL_HELDOUT_SPLIT = "heldout"

# Phase 5: grounded answer generation (explicit cloud opt-in)
LLM_ENABLED = os.environ.get("LLM_ENABLED", "0").strip().lower() in {
    "1", "true", "yes", "on"
}
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "gemini").strip().lower()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
LLM_TIMEOUT_SECONDS = max(1.0, float(os.environ.get("LLM_TIMEOUT_SECONDS", "30")))
LLM_MAX_RETRIES = max(0, min(3, int(os.environ.get("LLM_MAX_RETRIES", "1"))))
DEFAULT_ANSWER_CONTEXT_PASSAGES = 3
MAX_ANSWER_CONTEXT_PASSAGES = 5
ANSWER_RERANK_DEFAULT = True
ANSWER_MAX_OUTPUT_TOKENS = 600
ANSWER_CLAIM_SUPPORT_THRESHOLD = float(
    os.environ.get("ANSWER_CLAIM_SUPPORT_THRESHOLD", "0.45")
)


def get_gemini_api_key() -> str:
    """Read the Gemini API key at call time so tests can isolate env vars."""
    return os.environ.get("GEMINI_API_KEY", "").strip()


def get_data_dir() -> Path:
    """Return the local data folder. Read at call time so tests can isolate data."""
    return Path(os.environ.get("RAG_DATA_DIR", str(ROOT_DIR / "data"))).resolve()


def get_uploads_dir() -> Path:
    return get_data_dir() / "uploads"


def get_chunks_dir() -> Path:
    return get_data_dir() / "chunks"


def get_manifest_path() -> Path:
    return get_data_dir() / "documents.json"


def get_local_tokenizer_path() -> Path:
    return get_data_dir() / "tokenizers" / TOKENIZER_FILENAME


def get_chroma_dir() -> Path:
    return Path(os.environ.get("RAG_CHROMA_DIR", str(get_data_dir() / "chroma"))).resolve()


def get_index_state_path() -> Path:
    return Path(
        os.environ.get("RAG_INDEX_STATE_PATH", str(get_data_dir() / INDEX_STATE_FILENAME))
    ).resolve()


def find_cached_tokenizer_file() -> Path | None:
    """Find MiniLM's tokenizer.json in the standard Hugging Face cache, if present."""
    override = os.environ.get("MINILM_TOKENIZER_PATH")
    if override:
        candidate = Path(override)
        return candidate if candidate.is_file() else None

    cache_home = Path(os.environ.get("HF_HOME", str(Path.home() / ".cache" / "huggingface")))
    hub_dir = Path(os.environ.get("HUGGINGFACE_HUB_CACHE", str(cache_home / "hub")))
    repo_dir = hub_dir / f"models--{TOKENIZER_REPO_ID.replace('/', '--')}"
    matches = sorted((repo_dir / "snapshots").glob(f"*/{TOKENIZER_FILENAME}"))
    return matches[-1] if matches else None
