"""JSON-based local persistence for documents and chunks."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from backend import config

_LOCK = threading.RLock()


def _write_bytes_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(content)
    os.replace(tmp, path)


def _write_json_atomic(path: Path, data: Any) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    _write_bytes_atomic(path, payload)


def write_json_atomic(path: Path, data: Any) -> None:
    """Atomically write JSON for shared state files (e.g. the index pointer)."""
    with _LOCK:
        _write_json_atomic(path, data)


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_manifest() -> dict[str, dict[str, Any]]:
    """Return {document_id: document metadata} from disk."""
    return _read_json(config.get_manifest_path(), {})


def get_document(document_id: str) -> dict[str, Any] | None:
    return load_manifest().get(document_id)


def list_documents() -> list[dict[str, Any]]:
    """Return documents newest first, without their chunk lists by default."""
    records = list(load_manifest().values())
    return sorted(records, key=lambda rec: rec.get("created_at", ""), reverse=True)


def load_chunks(document_id: str) -> list[dict[str, Any]]:
    return _read_json(config.get_chunks_dir() / f"{document_id}.json", [])


def upload_path(document_id: str) -> Path:
    return config.get_uploads_dir() / f"{document_id}.pdf"


def save_document(
    record: dict[str, Any], chunks: list[dict[str, Any]], pdf_bytes: bytes
) -> None:
    """Persist PDF bytes, chunks and manifest atomically under a single lock.

    The manifest is written last so it never points to incomplete files.
    """
    document_id = record["document_id"]
    with _LOCK:
        _write_bytes_atomic(upload_path(document_id), pdf_bytes)
        _write_json_atomic(config.get_chunks_dir() / f"{document_id}.json", chunks)
        manifest = load_manifest()
        manifest[document_id] = record
        _write_json_atomic(config.get_manifest_path(), manifest)
