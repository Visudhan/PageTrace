"""Explicit-embedding Chroma index and cosine-distance retrieval."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from backend import config, embeddings, storage

logger = logging.getLogger(__name__)


class IndexingError(RuntimeError):
    """Raised when an index update or rebuild cannot be completed safely."""


def index_metadata() -> dict[str, str | int]:
    """Flat, Chroma-compatible metadata describing the exact index version."""
    snapshot, revision, tokenizer_sha, weights_sha = embeddings.get_model_snapshot()
    return {
        "schema_version": config.SCHEMA_VERSION,
        "model_id": config.EMBEDDING_MODEL_ID,
        "model_revision": revision,
        "model_snapshot": str(snapshot),
        "model_weights_sha256": weights_sha,
        "tokenizer_revision": revision,
        "tokenizer_sha256": tokenizer_sha,
        "distance_metric": config.DISTANCE_METRIC,
        "embedding_dim": config.EMBEDDING_DIM,
        "chunk_size_tokens": config.CHUNK_SIZE_TOKENS,
        "chunk_overlap_tokens": config.CHUNK_OVERLAP_TOKENS,
        "normalize_embeddings": "true",
    }


def base_collection_name(metadata: dict[str, str | int] | None = None) -> str:
    """Stable collection name derived from schema and model weights revision."""
    meta = metadata or index_metadata()
    digest = hashlib.sha256(
        json.dumps(meta, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:12]
    return f"{config.CHROMA_COLLECTION_PREFIX}_v{config.SCHEMA_VERSION}_{digest}"


def get_client():
    """Create a PersistentClient pointed at the configured local directory."""
    import chromadb
    from chromadb.config import Settings

    config.get_chroma_dir().mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(config.get_chroma_dir()),
        settings=Settings(anonymized_telemetry=False),
    )


def open_collection(name: str, client=None, create: bool = False):
    """Open a collection configured for explicit cosine-distance vectors."""
    client = client or get_client()
    configuration = {"hnsw": {"space": config.DISTANCE_METRIC}}
    if create:
        collection = client.get_or_create_collection(
            name=name,
            configuration=configuration,
            metadata=index_metadata(),
            embedding_function=None,
        )
    else:
        collection = client.get_collection(name=name, embedding_function=None)

    actual_space = (collection.configuration_json or {}).get("hnsw", {}).get("space")
    if actual_space != config.DISTANCE_METRIC:
        raise IndexingError(
            f"Collection {name} uses {actual_space!r} distance, expected "
            f"{config.DISTANCE_METRIC!r}."
        )
    return collection


def load_state() -> dict[str, Any] | None:
    """Return the atomic index pointer, or None if no index exists yet."""
    path = config.get_index_state_path()
    if not path.is_file():
        return None
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def save_state(state: dict[str, Any]) -> None:
    storage.write_json_atomic(config.get_index_state_path(), state)


def _initial_state() -> dict[str, Any]:
    metadata = index_metadata()
    return {
        "collection": base_collection_name(metadata),
        "metadata": metadata,
        "documents": {},
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def current_collection(client=None):
    """Return (collection, state) for the active pointer, or (None, state)."""
    state = load_state()
    if state is None:
        return None, None
    client = client or get_client()
    name = state.get("collection")
    try:
        return open_collection(name, client=client, create=False), state
    except Exception as exc:
        logger.warning("Active Chroma collection %s unavailable: %s", name, exc)
        return None, state


def _chunk_metadata(chunk: dict[str, Any]) -> dict[str, str | int]:
    return {
        "chunk_id": str(chunk["chunk_id"]),
        "document_id": str(chunk["document_id"]),
        "filename": str(chunk["filename"]),
        "page": int(chunk["page"]),
        "position": int(chunk["position"]),
        "token_count": int(chunk["token_count"]),
    }


def index_document(
    document_id: str,
    collection=None,
    state: dict[str, Any] | None = None,
    client=None,
) -> dict[str, Any]:
    """Idempotently upsert all chunks of one document; mark it complete last.

    A document is visible to /search only after every chunk is stored and the
    state pointer records status='complete'. An interruption leaves the document
    unsearchable, and retrying reuses the same deterministic chunk IDs.
    """
    chunks = storage.load_chunks(document_id)
    if not chunks:
        raise IndexingError(f"Document {document_id} has no chunks to index.")

    if state is None:
        state = load_state() or _initial_state()
    if collection is None:
        collection = open_collection(state["collection"], client=client, create=True)

    batch_size = config.EMBEDDING_BATCH_SIZE
    all_ids = [str(chunk["chunk_id"]) for chunk in chunks]
    if len(set(all_ids)) != len(all_ids):
        raise IndexingError(f"Duplicate chunk IDs found for document {document_id}.")

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        vectors = embeddings.encode_texts(
            [str(chunk["text"]) for chunk in batch], batch_size=batch_size
        )
        if vectors.shape != (len(batch), config.EMBEDDING_DIM):
            raise IndexingError("Unexpected embedding batch shape.")
        collection.upsert(
            ids=[str(chunk["chunk_id"]) for chunk in batch],
            embeddings=vectors.tolist(),
            documents=[str(chunk["text"]) for chunk in batch],
            metadatas=[_chunk_metadata(chunk) for chunk in batch],
        )

    found = set(collection.get(ids=all_ids, include=[])["ids"])
    if not set(all_ids).issubset(found):
        raise IndexingError(
            f"Only {len(found & set(all_ids))}/{len(all_ids)} chunks persisted "
            f"for document {document_id}."
        )

    state.setdefault("documents", {})[document_id] = {
        "status": "complete",
        "chunk_count": len(chunks),
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_state(state)
    return {"document_id": document_id, "chunks_indexed": len(chunks)}


def indexed_document_ids(collection, state: dict[str, Any]) -> list[str]:
    """Return only documents whose chunks are all present in the active collection."""
    if not state:
        return []
    ready_ids = [
        doc["document_id"]
        for doc in storage.list_documents()
        if doc.get("status") == "ready"
    ]
    allowed: list[str] = []
    for document_id in ready_ids:
        entry = state.get("documents", {}).get(document_id)
        if not entry or entry.get("status") != "complete":
            continue
        chunk_ids = [str(chunk["chunk_id"]) for chunk in storage.load_chunks(document_id)]
        if not chunk_ids or entry.get("chunk_count") != len(chunk_ids):
            continue
        found = set(collection.get(ids=chunk_ids, include=[])["ids"])
        if set(chunk_ids).issubset(found):
            allowed.append(document_id)
    return sorted(allowed)


def search(
    question: str,
    k: int = config.DEFAULT_TOP_K,
    document_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Search completed documents by cosine distance (smaller is closer)."""
    if not question.strip():
        return []
    k = max(1, min(int(k), config.MAX_TOP_K))
    if document_ids is not None and len(document_ids) == 0:
        return []

    collection, state = current_collection()
    if collection is None or state is None or collection.count() == 0:
        return []

    allowed = set(indexed_document_ids(collection, state))
    if document_ids is not None:
        allowed &= set(document_ids)
    if not allowed:
        return []

    query_vector = embeddings.embed_query(question)
    response = collection.query(
        query_embeddings=[query_vector],
        n_results=k,
        where={"document_id": {"$in": sorted(allowed)}},
        include=["documents", "metadatas", "distances"],
    )

    results: list[dict[str, Any]] = []
    for chunk_id, distance, metadata, text in zip(
        response["ids"][0],
        response["distances"][0],
        response["metadatas"][0],
        response["documents"][0],
    ):
        results.append(
            {
                "chunk_id": chunk_id,
                "document_id": metadata["document_id"],
                "filename": metadata["filename"],
                "page": int(metadata["page"]),
                "position": int(metadata["position"]),
                "text": text,
                "distance": float(distance),
            }
        )
    results.sort(key=lambda item: item["distance"])
    return results


def rebuild_index() -> dict[str, Any]:
    """Blue-green rebuild into a fresh collection; switch pointer only on success.

    If anything fails, the new collection is deleted and the previous working
    index pointer and collection remain untouched.
    """
    previous_state = load_state()
    previous_name = previous_state.get("collection") if previous_state else None
    metadata = index_metadata()
    new_name = f"{base_collection_name(metadata)}_rb_{uuid.uuid4().hex[:8]}"
    new_state = {
        "collection": new_name,
        "metadata": metadata,
        "documents": {},
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    client = get_client()
    new_collection = open_collection(new_name, client=client, create=True)
    try:
        ready_documents = [
            doc["document_id"]
            for doc in storage.list_documents()
            if doc.get("status") == "ready"
        ]
        for document_id in ready_documents:
            index_document(
                document_id, collection=new_collection, state=new_state, client=client
            )
        expected_chunks = sum(
            len(storage.load_chunks(document_id)) for document_id in ready_documents
        )
        if new_collection.count() != expected_chunks:
            raise IndexingError(
                f"Rebuild count mismatch: {new_collection.count()} vs {expected_chunks}."
            )
        save_state(new_state)  # atomic pointer switch
    except Exception:
        try:
            client.delete_collection(new_name)
        except Exception as cleanup_exc:
            logger.warning("Could not delete failed rebuild collection: %s", cleanup_exc)
        raise

    if previous_name and previous_name != new_name:
        try:
            client.delete_collection(previous_name)
        except Exception as cleanup_exc:
            logger.warning("Could not delete old collection %s: %s", previous_name, cleanup_exc)

    return {
        "collection": new_name,
        "documents": len(new_state["documents"]),
        "chunks": new_collection.count(),
    }
