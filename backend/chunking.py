"""Token-based page chunking using MiniLM's standalone tokenizer."""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import urllib.request
from pathlib import Path

from tokenizers import Tokenizer

from backend import config

logger = logging.getLogger(__name__)


def download_tokenizer(destination: Path) -> Path:
    """Download only MiniLM's tokenizer.json (about 0.45 MB), no model weights."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_name(destination.name + ".tmp")
    try:
        with urllib.request.urlopen(config.TOKENIZER_URL, timeout=30) as response:
            tmp.write_bytes(response.read())
        tmp.replace(destination)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            f"Could not download {config.TOKENIZER_URL}: {exc}"
        ) from exc
    return destination


@functools.lru_cache(maxsize=1)
def get_tokenizer() -> Tokenizer:
    """Load the tokenizer once per process, with padding and truncation disabled.

    MiniLM's tokenizer.json enables padding/truncation at 128 tokens by default.
    Both must be disabled so content tokens and character offsets reflect the
    real page text and allow 200-token chunks.
    """
    path = config.find_cached_tokenizer_file()
    if path is None:
        local_path = config.get_local_tokenizer_path()
        path = (
            local_path
            if local_path.is_file()
            else download_tokenizer(local_path)
        )
    tokenizer = Tokenizer.from_file(str(path))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    return tokenizer


def make_chunk_id(document_id: str, page: int, position: int, text: str) -> str:
    """Stable ID derived from document ID, page, position and exact excerpt."""
    payload = json.dumps(
        {
            "document_id": document_id,
            "page": page,
            "position": position,
            "text": text,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _original_excerpt(text: str, offsets: list[tuple[int, int]], start: int, end: int) -> str:
    """Map a token window back to the exact substring of the original page text."""
    spans = [offsets[i] for i in range(start, end) if offsets[i][1] > offsets[i][0]]
    if not spans:
        return ""
    char_start = min(span[0] for span in spans)
    char_end = max(span[1] for span in spans)
    return text[char_start:char_end]


def chunk_page(
    page_text: str,
    tokenizer: Tokenizer,
    document_id: str,
    filename: str,
    page: int,
    chunk_size: int = config.CHUNK_SIZE_TOKENS,
    overlap: int = config.CHUNK_OVERLAP_TOKENS,
) -> list[dict[str, object]]:
    """Split one page into overlapping token windows, preserving original excerpts."""
    if not page_text.strip():
        return []

    encoding = tokenizer.encode(page_text, add_special_tokens=False)
    ids = encoding.ids
    offsets = encoding.offsets
    if not ids:
        return []

    chunks: list[dict[str, object]] = []
    start = 0
    while start < len(ids):
        end = min(start + chunk_size, len(ids))
        excerpt = _original_excerpt(page_text, offsets, start, end)
        if excerpt:
            position = len(chunks)
            chunks.append(
                {
                    "chunk_id": make_chunk_id(document_id, page, position, excerpt),
                    "document_id": document_id,
                    "filename": filename,
                    "page": page,
                    "position": position,
                    "token_count": end - start,
                    "text": excerpt,
                }
            )
        if end == len(ids):
            break
        start = end - overlap  # chunk_size > overlap guarantees forward progress
    return chunks


def chunk_pages(
    pages: list[str], document_id: str, filename: str
) -> tuple[list[dict[str, object]], list[int]]:
    """Chunk every page independently; return (chunks, empty_page_numbers)."""
    tokenizer = get_tokenizer()
    chunks: list[dict[str, object]] = []
    empty_pages: list[int] = []

    for page_number, page_text in enumerate(pages, start=1):
        if not page_text.strip():
            empty_pages.append(page_number)
            logger.warning("Skipping empty page %s of %s", page_number, filename)
            continue
        chunks.extend(
            chunk_page(page_text, tokenizer, document_id, filename, page_number)
        )
    return chunks, empty_pages
