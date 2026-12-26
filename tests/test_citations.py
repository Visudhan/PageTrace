"""Phase 5 tests for Pydantic answer validation and citation linking."""

from __future__ import annotations

import json

from backend import citations

SOURCE_MAP = {
    "S1": {
        "source_id": "S1",
        "document_id": "doc-1",
        "filename": "transactions.pdf",
        "page": 3,
        "chunk_id": "chunk-3",
        "excerpt": (
            "Atomicity is the ACID property that treats a transaction as one "
            "indivisible unit. If any operation inside the transaction fails, "
            "the entire transaction is rolled back."
        ),
        "retrieval_rank": 1,
        "original_rank": 2,
        "rerank_score": 6.42,
        "distance": 0.31,
    },
    "S2": {
        "source_id": "S2",
        "document_id": "doc-2",
        "filename": "sailing.pdf",
        "page": 1,
        "chunk_id": "chunk-s",
        "excerpt": "Sailing on a crisp autumn morning requires checking the wind direction and the tide.",
        "retrieval_rank": 2,
        "original_rank": 1,
        "rerank_score": 1.10,
        "distance": 0.58,
    },
}


def _payload(**overrides):
    base = {
        "status": "answer",
        "answer": "The entire transaction is rolled back [S1].",
        "claims": [
            {
                "text": "If any operation inside the transaction fails, the entire transaction is rolled back [S1].",
                "source_ids": ["S1"],
            }
        ],
    }
    base.update(overrides)
    return json.dumps(base)


def test_valid_answer_links_backend_owned_metadata():
    result = citations.validate_answer_payload(_payload(), SOURCE_MAP)
    assert result.status == "answer"
    assert result.error is None
    assert result.answer == "The entire transaction is rolled back."
    assert len(result.citations) == 1
    citation = result.citations[0]
    assert citation["filename"] == "transactions.pdf"
    assert citation["page"] == 3
    assert citation["chunk_id"] == "chunk-3"
    assert citation["retrieval_rank"] == 1
    assert citation["original_rank"] == 2
    assert citation["rerank_score"] == 6.42
    assert "rolled back" in citation["excerpt"]
    assert result.claims == [
        {
            "text": "If any operation inside the transaction fails, the entire transaction is rolled back.",
            "source_ids": ["S1"],
        }
    ]


def test_insufficient_evidence_returns_clear_fallback():
    raw = json.dumps({"status": "insufficient_evidence", "answer": "", "claims": []})
    result = citations.validate_answer_payload(raw, SOURCE_MAP)
    assert result.status == "insufficient_evidence"
    assert result.answer == citations.INSUFFICIENT_EVIDENCE_MESSAGE
    assert result.citations == [] and result.claims == []


def test_unknown_or_missing_source_ids_are_rejected():
    unknown = _payload(
        claims=[{"text": "The entire transaction is rolled back.", "source_ids": ["S99"]}]
    )
    result = citations.validate_answer_payload(unknown, SOURCE_MAP)
    assert result.status == "invalid_citations"
    assert "S99" in (result.error or "")

    empty = _payload(claims=[{"text": "The transaction is rolled back.", "source_ids": []}])
    assert citations.validate_answer_payload(empty, SOURCE_MAP).status == "invalid_citations"


def test_valid_id_does_not_prove_factual_support():
    unsupported = _payload(
        answer="A rollback takes 12 seconds [S1].",
        claims=[{"text": "A rollback takes 12 seconds.", "source_ids": ["S1"]}],
    )
    result = citations.validate_answer_payload(unsupported, SOURCE_MAP)
    assert result.status == "invalid_citations"
    assert result.answer is None
    assert "not supported" in (result.error or "")

    unrelated = _payload(
        answer="The crew hoists the mainsail [S1].",
        claims=[{"text": "The crew hoists the mainsail near the rocky harbour.", "source_ids": ["S1"]}],
    )
    assert citations.validate_answer_payload(unrelated, SOURCE_MAP).status == "invalid_citations"


def test_model_generated_page_or_filename_is_ignored():
    forged = _payload(
        answer="The transaction is rolled back [S1].",
        claims=[
            {
                "text": "If any operation inside the transaction fails, the entire transaction is rolled back.",
                "source_ids": ["S1"],
                "page": 999,
                "filename": "invented.pdf",
            }
        ],
    )
    result = citations.validate_answer_payload(forged, SOURCE_MAP)
    assert result.status == "invalid_model_response"
    assert result.citations == []


def test_malformed_or_incomplete_json_is_rejected():
    for raw in (
        "not json at all",
        json.dumps({"status": "maybe", "answer": "x", "claims": []}),
        json.dumps({"status": "answer", "answer": "", "claims": []}),
        json.dumps({"status": "answer", "answer": "Rollback.", "claims": []}),
    ):
        result = citations.validate_answer_payload(raw, SOURCE_MAP)
        assert result.status == "invalid_model_response"


def test_claim_is_supported_helper():
    evidence = ["If any operation inside the transaction fails, the entire transaction is rolled back."]
    assert citations.claim_is_supported(
        "the entire transaction is rolled back", evidence
    )
    assert not citations.claim_is_supported("the rollback takes 4 seconds", evidence)
