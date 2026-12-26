"""Phase 2 tests: upload, extraction, chunking, metadata and persistence."""

from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from backend import chunking, config, ingest
from tests import pdf_fixtures as fx


def upload(client: TestClient, content: bytes, filename: str = "sample.pdf"):
    return client.post(
        "/documents",
        files={"file": (filename, content, "application/pdf")},
    )


def long_page_text(repetitions: int = 40) -> str:
    sentence = (
        "A primary key uniquely identifies each row in a relational table. "
    )
    return " ".join([sentence] * repetitions)


def test_successful_upload_and_page_preservation(client: TestClient):
    pdf = fx.make_text_pdf(fx.DBMS_PAGES)
    response = upload(client, pdf, "dbms_notes.pdf")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["filename"] == "dbms_notes.pdf"
    assert body["page_count"] == 2
    assert body["empty_pages"] == []
    assert body["size_bytes"] == len(pdf)
    assert body["duplicate"] is False
    assert body["status"] == "ready"
    assert body["chunk_count"] == 2

    extracted = ingest.extract_pages(pdf)
    chunks = body["chunks"]
    assert [c["page"] for c in chunks] == [1, 2]
    assert [c["position"] for c in chunks] == [0, 0]
    # Chunks preserve the exact extracted text, including PDF line wrapping.
    assert chunks[0]["text"] == extracted[0]
    assert chunks[1]["text"] == extracted[1]
    assert " ".join(extracted[1].split()) == fx.DBMS_PAGES[1]
    assert "Atomicity" in chunks[1]["text"]

    for chunk in chunks:
        assert chunk["document_id"] == body["document_id"]
        assert chunk["filename"] == "dbms_notes.pdf"
        assert chunk["token_count"] > 0
        assert chunk["token_count"] <= config.CHUNK_SIZE_TOKENS
        assert len(chunk["chunk_id"]) == 64


def test_duplicate_upload_is_idempotent(client: TestClient):
    pdf = fx.make_text_pdf(fx.DBMS_PAGES)
    first = upload(client, pdf, "dbms_notes.pdf")
    second = upload(client, pdf, "renamed_copy.pdf")

    assert first.status_code == 200
    assert second.status_code == 200
    first_body, second_body = first.json(), second.json()
    assert first_body["document_id"] == second_body["document_id"]
    assert first_body["duplicate"] is False
    assert second_body["duplicate"] is True
    assert second_body["filename"] == "dbms_notes.pdf"  # original display name kept
    assert second_body["chunks"] == first_body["chunks"]

    listing = client.get("/documents").json()["documents"]
    assert len(listing) == 1


def test_invalid_pdf_rejected(client: TestClient):
    for content in (fx.make_invalid_pdf(), fx.make_corrupt_pdf()):
        response = upload(client, content, "broken.pdf")
        assert response.status_code == 400, response.text
        assert "PDF" in response.json()["detail"] or "read" in response.json()["detail"]


def test_oversized_pdf_rejected(client: TestClient):
    response = upload(client, fx.make_oversized_pdf(), "huge.pdf")
    assert response.status_code == 413, response.text
    assert "10 MB" in response.json()["detail"]
    assert client.get("/documents").json()["documents"] == []


def test_encrypted_pdf_rejected(client: TestClient):
    response = upload(client, fx.make_encrypted_pdf(), "locked.pdf")
    assert response.status_code == 400, response.text
    assert "Encrypted" in response.json()["detail"]


def test_scanned_pdf_rejected_with_ocr_message(client: TestClient):
    response = upload(client, fx.make_scanned_pdf(), "scan.pdf")
    assert response.status_code == 422, response.text
    assert "OCR" in response.json()["detail"]
    assert client.get("/documents").json()["documents"] == []


def test_empty_pages_skipped_with_warning(client: TestClient, caplog):
    pages = [fx.DBMS_PAGES[0], "", "   ", fx.DBMS_PAGES[1]]
    with caplog.at_level(logging.WARNING):
        response = upload(client, fx.make_text_pdf(pages), "with_blanks.pdf")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["page_count"] == 4
    assert body["empty_pages"] == [2, 3]
    assert body["chunk_count"] == 2
    assert [c["page"] for c in body["chunks"]] == [1, 4]
    assert any("empty page" in record.message.lower() for record in caplog.records)


def test_chunk_size_overlap_and_final_fragment_once(client: TestClient):
    page_text = long_page_text(40)
    pdf = fx.make_text_pdf([page_text])
    extracted_page = ingest.extract_pages(pdf)[0]
    tokenizer = chunking.get_tokenizer()
    full = tokenizer.encode(extracted_page, add_special_tokens=False)

    response = upload(client, pdf, "long_page.pdf")
    assert response.status_code == 200, response.text
    chunks = response.json()["chunks"]
    assert len(chunks) >= 3

    # Expected windows: 0..200, 170..370, 340..540, ... last window once.
    expected = []
    start = 0
    while start < len(full.ids):
        end = min(start + config.CHUNK_SIZE_TOKENS, len(full.ids))
        expected.append((start, end))
        if end == len(full.ids):
            break
        start = end - config.CHUNK_OVERLAP_TOKENS

    assert len(chunks) == len(expected)
    for chunk, (start, end) in zip(chunks, expected):
        expected_text = extracted_page[full.offsets[start][0] : full.offsets[end - 1][1]]
        assert chunk["text"] == expected_text
        assert chunk["token_count"] == end - start
        assert chunk["token_count"] <= config.CHUNK_SIZE_TOKENS
        assert chunk["page"] == 1

    # Verify 30-token overlap between each consecutive pair of stored excerpts.
    for (_, end1), (start2, _) in zip(expected, expected[1:]):
        assert start2 == end1 - config.CHUNK_OVERLAP_TOKENS
    for current, following in zip(chunks, chunks[1:]):
        current_ids = tokenizer.encode(current["text"], add_special_tokens=False).ids
        following_ids = tokenizer.encode(following["text"], add_special_tokens=False).ids
        assert current_ids[-config.CHUNK_OVERLAP_TOKENS :] == following_ids[
            : config.CHUNK_OVERLAP_TOKENS
        ]

    # Final fragment is present exactly once (no extra trailing overlap chunk).
    final_excerpt = chunks[-1]["text"]
    assert sum(1 for c in chunks if c["text"] == final_excerpt) == 1
    assert len(set(c["chunk_id"] for c in chunks)) == len(chunks)


def test_chunk_ids_are_deterministic(client: TestClient):
    pdf = fx.make_text_pdf(fx.DBMS_PAGES)
    first = upload(client, pdf).json()
    for chunk in first["chunks"]:
        expected_id = chunking.make_chunk_id(
            first["document_id"], chunk["page"], chunk["position"], chunk["text"]
        )
        assert chunk["chunk_id"] == expected_id

    tokenizer = chunking.get_tokenizer()
    run_a = chunking.chunk_page(
        fx.DBMS_PAGES[0], tokenizer, first["document_id"], "sample.pdf", 1
    )
    run_b = chunking.chunk_page(
        fx.DBMS_PAGES[0], tokenizer, first["document_id"], "sample.pdf", 1
    )
    assert [c["chunk_id"] for c in run_a] == [c["chunk_id"] for c in run_b]


def test_page_numbers_across_long_pages(client: TestClient):
    page_1 = long_page_text(40)  # more than 200 tokens -> multiple chunks
    page_2 = fx.DBMS_PAGES[1]    # one chunk
    response = upload(client, fx.make_text_pdf([page_1, page_2]), "multi_long.pdf")
    assert response.status_code == 200, response.text
    chunks = response.json()["chunks"]
    assert set(c["page"] for c in chunks) == {1, 2}
    assert [c["position"] for c in chunks if c["page"] == 1] == list(
        range(sum(1 for c in chunks if c["page"] == 1))
    )
    assert [c["position"] for c in chunks if c["page"] == 2] == [0]
    assert any("Atomicity" in c["text"] and c["page"] == 2 for c in chunks)


def test_storage_persistence_across_client_restart(data_dir, client: TestClient):
    assert client.get("/documents").json() == {"documents": []}
    pdf = fx.make_text_pdf(fx.DBMS_PAGES)
    uploaded = upload(client, pdf, "dbms_notes.pdf").json()

    # A new TestClient simulates restarting the server against the same data dir.
    with TestClient(__import__("backend.main", fromlist=["app"]).app) as restarted:
        listing = restarted.get("/documents?include_chunks=true").json()["documents"]
        assert len(listing) == 1
        assert listing[0]["document_id"] == uploaded["document_id"]
        assert listing[0]["chunks"] == uploaded["chunks"]

    assert (data_dir / "documents.json").is_file()
    assert (data_dir / "chunks" / f"{uploaded['document_id']}.json").is_file()
    assert (data_dir / "uploads" / f"{uploaded['document_id']}.pdf").read_bytes() == pdf
