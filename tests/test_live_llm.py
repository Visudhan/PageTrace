"""Optional gated live Gemini integration test (synthetic PDFs only).

Run explicitly after placing your key in .env and opting in:
  RUN_LIVE_LLM_TESTS=1 LLM_ENABLED=1 python -m pytest tests/test_live_llm.py -q

Skipped by default: no network calls, no API key needed for the normal suite.
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from backend import config
from tests import pdf_fixtures as fx


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_LLM_TESTS", "0").strip().lower() not in {"1", "true", "yes"},
    reason="Set RUN_LIVE_LLM_TESTS=1 to allow a live Gemini API call.",
)
def test_live_gemini_grounded_answer_on_synthetic_pdf(client: TestClient):
    if not config.LLM_ENABLED or not config.get_gemini_api_key():
        pytest.skip("Requires LLM_ENABLED=1 and GEMINI_API_KEY in backend .env.")

    uploaded = client.post(
        "/documents",
        files={"file": ("concepts.pdf", fx.make_text_pdf(fx.DBMS_CONCEPT_PAGES), "application/pdf")},
    )
    assert uploaded.status_code == 200
    assert uploaded.json()["indexed"] is True

    response = client.post(
        "/ask",
        json={
            "question": "If one operation fails, what happens to the rest of the transaction?",
            "document_ids": [uploaded.json()["document_id"]],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answer", body
    assert body["answer"]
    assert body["citations"]
    assert body["citations"][0]["filename"] == "concepts.pdf"
    assert body["citations"][0]["page"] >= 1
    assert body["provider"] == "gemini"
    assert body["model"] == config.GEMINI_MODEL
    assert body["usage"]["input_tokens"] and body["usage"]["output_tokens"]
    assert body["latency_ms"]["generation"] >= 0


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_LLM_TESTS", "0").strip().lower() not in {"1", "true", "yes"},
    reason="Set RUN_LIVE_LLM_TESTS=1 to allow a live Gemini API call.",
)
def test_live_gemini_abstains_on_absent_fact(client: TestClient):
    if not config.LLM_ENABLED or not config.get_gemini_api_key():
        pytest.skip("Requires LLM_ENABLED=1 and GEMINI_API_KEY in backend .env.")

    uploaded = client.post(
        "/documents",
        files={"file": ("concepts.pdf", fx.make_text_pdf(fx.DBMS_CONCEPT_PAGES), "application/pdf")},
    )
    assert uploaded.status_code == 200

    response = client.post(
        "/ask",
        json={
            "question": "How many seconds does a rollback take?",
            "document_ids": [uploaded.json()["document_id"]],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"insufficient_evidence", "invalid_citations"}
    if body["status"] == "insufficient_evidence":
        assert body["citations"] == []
