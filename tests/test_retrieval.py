"""Phase 3 tests: real MiniLM embeddings, Chroma cosine search and recovery."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient

from backend import config, embeddings, retrieval, storage
from tests import pdf_fixtures as fx


def upload(client: TestClient, pages: list[str], filename: str):
    return client.post(
        "/documents",
        files={"file": (filename, fx.make_text_pdf(pages), "application/pdf")},
    )


def search(client: TestClient, question: str, **payload):
    return client.post("/search", json={"question": question, **payload})


def test_real_minilm_embeddings_cpu_normalized_and_not_truncated():
    assert torch.cuda.is_available() is False
    assert torch.get_num_threads() <= 4
    assert config.EMBEDDING_BATCH_SIZE == 2

    snapshot, revision, tokenizer_sha, weights_sha = embeddings.get_model_snapshot()
    assert snapshot.is_dir()
    assert len(revision) == 40
    assert len(tokenizer_sha) == 64 and len(weights_sha) == 64

    model = embeddings.get_embedding_model()
    assert model.max_seq_length >= config.MINILM_MAX_SEQ_LENGTH

    # A 195-token string (~197 with special tokens) exceeds the cached
    # tokenizer.json's baked-in 128-token truncation limit.
    long_text = " ".join(["database"] * 195)
    token_ids = model.tokenizer.encode(long_text, add_special_tokens=True)
    assert len(token_ids) > 128

    vectors = embeddings.encode_texts([long_text, "Sailing boats at sunrise."])
    assert vectors.shape == (2, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5)
    assert np.isfinite(vectors).all()

    # A genuinely truncated 128-token input must produce a different vector,
    # proving the 200-token chunk was embedded in full.
    truncated = " ".join(["database"] * 125)
    short_vector = embeddings.encode_texts([truncated])[0]
    assert float(np.linalg.norm(vectors[0] - short_vector)) > 0.01
    assert embeddings.encode_texts([]).shape == (0, 384)


def test_collection_uses_explicit_cosine_and_version_metadata(client: TestClient):
    response = upload(client, fx.DBMS_PAGES, "dbms.pdf")
    assert response.status_code == 200
    assert response.json()["indexed"] is True

    collection, state = retrieval.current_collection()
    assert collection is not None and state is not None
    assert collection.configuration_json["hnsw"]["space"] == "cosine"
    assert collection.metadata["distance_metric"] == "cosine"
    assert collection.metadata["schema_version"] == config.SCHEMA_VERSION
    assert collection.metadata["chunk_size_tokens"] == config.CHUNK_SIZE_TOKENS
    assert collection.metadata["chunk_overlap_tokens"] == config.CHUNK_OVERLAP_TOKENS
    assert collection.metadata["embedding_dim"] == config.EMBEDDING_DIM
    assert collection.metadata["model_revision"] == embeddings.get_model_revision()
    assert collection.metadata["tokenizer_revision"] == embeddings.get_model_revision()
    assert len(collection.metadata["model_weights_sha256"]) == 64
    assert len(collection.metadata["tokenizer_sha256"]) == 64
    assert collection.count() == 2


def test_real_ranking_on_twelve_dbms_concepts_and_distractors(client: TestClient):
    corpus_resp = upload(client, fx.DBMS_CORPUS_PAGES, "dbms_concepts.pdf")
    assert corpus_resp.status_code == 200, corpus_resp.text
    chunks = corpus_resp.json()["chunks"]
    assert len(chunks) == len(fx.DBMS_CORPUS_PAGES) == 15
    assert len(set(c["chunk_id"] for c in chunks)) == 15
    assert [c["page"] for c in chunks] == list(range(1, 16))

    # Paraphrased questions whose wording differs from the source sentences.
    cases = [
        ("When a single step fails, what happens to the whole unit of work?", 3),
        ("How does the system stop two transactions from blocking each other forever?", 10),
        ("Which balanced tree structure supports ordered range scans through linked leaf pages?", 7),
        ("Why can an exact-match lookup not use a hash structure for ordered ranges?", 8),
        ("How are transitive dependencies between non-key columns removed?", 9),
        ("What guarantees a committed update is still there after a power cut?", 6),
    ]
    for question, expected_page in cases:
        response = search(client, question, k=5)
        assert response.status_code == 200, response.text
        results = response.json()["results"]
        assert len(results) == 5
        distances = [r["distance"] for r in results]
        assert distances == sorted(distances), f"Unordered distances for {question!r}"
        assert results[0]["page"] == expected_page, (
            f"Expected page {expected_page} at rank 1 for {question!r}; got "
            f"{[(r['page'], r['distance']) for r in results]}"
        )
        assert results[0]["filename"] == "dbms_concepts.pdf"
        assert results[0]["text"] == chunks[expected_page - 1]["text"]
        assert 0.0 <= results[0]["distance"] < results[-1]["distance"]

    # Unrelated distractor pages are present in the corpus but should not lead
    # DBMS questions.
    top_pages = {
        search(client, question, k=5).json()["results"][0]["page"]
        for question, _ in cases
    }
    assert top_pages.isdisjoint({13, 14, 15})


def test_search_validation_default_k_document_filter_and_empty_selection(client: TestClient):
    first = upload(client, fx.DBMS_PAGES, "dbms.pdf").json()
    second = upload(
        client,
        [
            "A deadlock happens when two transactions each hold a lock the other needs.",
            "Checkpointing flushes dirty pages so crash recovery scans less log.",
        ],
        "transactions.pdf",
    ).json()
    assert first["indexed"] is True and second["indexed"] is True

    # Default k is 3; both documents are searchable.
    default = search(client, "How are deadlocks detected in a database?")
    assert default.status_code == 200
    results = default.json()["results"]
    assert len(results) == 3
    assert [r["distance"] for r in results] == sorted(r["distance"] for r in results)
    assert results[0]["document_id"] == second["document_id"]
    assert results[0]["page"] == 1

    # Document filter restricts results to the selected document.
    filtered = search(
        client,
        "How are deadlocks detected in a database?",
        document_ids=[first["document_id"]],
    ).json()["results"]
    assert filtered
    assert all(r["document_id"] == first["document_id"] for r in filtered)

    # Explicitly empty selection returns no results, not all documents.
    empty = search(client, "transactions", document_ids=[])
    assert empty.status_code == 200
    assert empty.json() == {"results": []}

    # Unknown document ID also returns no results.
    assert search(client, "transactions", document_ids=["missing"]).json() == {
        "results": []
    }
    # Invalid payloads.
    assert search(client, "   ").status_code == 422
    assert search(client, "atomicity", k=0).status_code == 422
    assert search(client, "atomicity", k=999).status_code == 422


def test_idempotent_indexing_and_recovery_after_interruption(client: TestClient, monkeypatch):
    pdf = fx.make_text_pdf(fx.DBMS_CONCEPT_PAGES[:4])
    response = client.post(
        "/documents", files={"file": ("idempotent.pdf", pdf, "application/pdf")}
    )
    assert response.status_code == 200
    doc_id = response.json()["document_id"]
    original_chunks = response.json()["chunks"]
    collection, state = retrieval.current_collection()
    assert collection.count() == 4

    # Re-upload and re-index must not create duplicate vectors or new chunk IDs.
    duplicate = client.post(
        "/documents", files={"file": ("idempotent.pdf", pdf, "application/pdf")}
    )
    assert duplicate.json()["duplicate"] is True
    retry = retrieval.index_document(doc_id)
    assert retry == {"document_id": doc_id, "chunks_indexed": 4}
    assert collection.count() == 4
    assert set(collection.get(include=[])["ids"]) == {
        c["chunk_id"] for c in original_chunks
    }

    # Simulate a crash after the first embedding batch on a fresh document.
    second = upload(client, fx.DBMS_CONCEPT_PAGES[4:8], "interrupted.pdf")
    assert second.status_code == 200
    partial_id = second.json()["document_id"]
    partial_chunks = second.json()["chunks"]

    # Undo the successful state entry and drop the vectors to emulate an
    # interruption that left only the first batch of chunks written.
    state = retrieval.load_state()
    state["documents"].pop(partial_id)
    retrieval.save_state(state)
    collection.delete(ids=[c["chunk_id"] for c in partial_chunks[2:]])

    assert partial_id not in retrieval.indexed_document_ids(collection, retrieval.load_state())
    visible = search(client, "two phase locking growing and shrinking phase").json()["results"]
    assert all(r["document_id"] != partial_id for r in visible)

    # Restore normal indexing and retry: IDs and counts are unchanged.
    recovered = retrieval.index_document(partial_id)
    assert recovered == {"document_id": partial_id, "chunks_indexed": 4}
    assert collection.count() == 8
    assert set(collection.get(include=[])["ids"]) == {
        c["chunk_id"] for c in original_chunks + partial_chunks
    }
    assert any(
        r["document_id"] == partial_id
        for r in search(client, "two phase locking growing and shrinking phase").json()[
            "results"
        ]
    )


def test_partially_indexed_document_never_appears_in_search(client: TestClient):
    complete = upload(client, fx.DBMS_PAGES, "complete.pdf").json()
    partial = upload(client, fx.DBMS_CONCEPT_PAGES[8:11], "partial.pdf").json()
    assert complete["indexed"] is True and partial["indexed"] is True

    collection, state = retrieval.current_collection()
    # Remove one chunk's vector and demote the document from complete state.
    partial_chunks = partial["chunks"]
    missing_id = partial_chunks[-1]["chunk_id"]
    collection.delete(ids=[missing_id])
    state["documents"][partial["document_id"]]["status"] = "incomplete"
    retrieval.save_state(state)

    assert partial["document_id"] not in retrieval.indexed_document_ids(
        collection, retrieval.load_state()
    )
    for question in ("third normal form transitive dependencies", "query optimizer"):
        results = search(client, question, k=10).json()["results"]
        assert all(r["document_id"] != partial["document_id"] for r in results)
        assert all(r["distance"] >= 0 for r in results)


def test_failed_rebuild_preserves_previous_working_index(client: TestClient, monkeypatch):
    response = upload(client, fx.DBMS_PAGES, "dbms.pdf")
    assert response.status_code == 200
    before_collection, before_state = retrieval.current_collection()
    before_name = before_state["collection"]
    before_results = search(client, "If one operation fails, what happens?").json()["results"]

    def broken_encode(*args, **kwargs):
        raise RuntimeError("simulated model failure during rebuild")

    original_encode = embeddings.encode_texts
    monkeypatch.setattr(embeddings, "encode_texts", broken_encode)
    with pytest.raises(RuntimeError, match="simulated model failure"):
        retrieval.rebuild_index()
    monkeypatch.setattr(embeddings, "encode_texts", original_encode)

    after_collection, after_state = retrieval.current_collection()
    assert after_state["collection"] == before_name
    assert after_collection.count() == before_collection.count()
    assert search(client, "If one operation fails, what happens?").json()["results"] == before_results
    names = {c.name for c in retrieval.get_client().list_collections()}
    assert names == {before_name}  # failed rebuild collection cleaned up

    summary = retrieval.rebuild_index()
    assert summary["chunks"] == 2
    new_collection, new_state = retrieval.current_collection()
    assert new_state["collection"] == summary["collection"]
    assert new_state["collection"] != before_name
    assert new_collection.metadata["model_revision"] == embeddings.get_model_revision()
    assert search(client, "If one operation fails, what happens?").json()["results"] == before_results


def test_persistence_after_complete_server_restart(data_dir, client: TestClient):
    uploaded = upload(client, fx.DBMS_CONCEPT_PAGES[:6], "restart.pdf").json()
    assert uploaded["indexed"] is True
    state_before = retrieval.load_state()
    results_before = search(
        client, "If one operation fails, what happens to the rest of the transaction?"
    ).json()["results"]
    assert results_before[0]["page"] == 3

    # A fresh Python process loads no modules from this test process.
    script = (
        "import json\n"
        "from fastapi.testclient import TestClient\n"
        "from backend.main import app\n"
        "from backend import retrieval\n"
        "with TestClient(app) as c:\n"
        "    results = c.post('/search', json={"
        "'question': 'If one operation fails, what happens to the rest of the transaction?',"
        " 'k': 3}).json()['results']\n"
        "col, state = retrieval.current_collection()\n"
        "print(json.dumps({'collection': state['collection'],"
        " 'space': col.configuration_json['hnsw']['space'],"
        " 'count': col.count(), 'results': results}))\n"
    )
    env = dict(os.environ, RAG_DATA_DIR=str(data_dir))
    env.pop("RAG_CHROMA_DIR", None)
    env.pop("RAG_INDEX_STATE_PATH", None)
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(config.ROOT_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    restarted = json.loads(proc.stdout.strip().splitlines()[-1])
    assert restarted["collection"] == state_before["collection"]
    assert restarted["space"] == "cosine"
    assert restarted["count"] == len(uploaded["chunks"])
    assert restarted["results"] == results_before
    assert storage.get_document(uploaded["document_id"]) is not None
