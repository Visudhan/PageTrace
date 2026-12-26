"""Local RAG backend: PDF ingestion, semantic search, re-ranking and grounded answers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from backend import (
    answers,
    config,
    ingest,
    llm_provider,
    retrieval,
    search_service,
    storage,
    token_limits,
)

logger = logging.getLogger(__name__)
app = FastAPI()


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1)
    k: int = Field(default=config.DEFAULT_TOP_K, ge=1, le=config.MAX_TOP_K)
    document_ids: list[str] | None = None
    rerank: bool | None = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    document_ids: list[str] | None = None
    rerank: bool | None = None
    context_passages: int = Field(
        default=config.DEFAULT_ANSWER_CONTEXT_PASSAGES,
        ge=1,
        le=config.MAX_ANSWER_CONTEXT_PASSAGES,
    )


def get_llm_provider() -> Any:
    """FastAPI dependency so tests can inject a mock provider without network calls.

    The default sentinel defers provider creation until after retrieval so a
    missing key or unknown provider still returns passages with an explicit
    `provider_unavailable` status instead of an HTTP 500.
    """
    return answers.PROVIDER_UNSET


def _index_uploaded_document(document_id: str) -> str | None:
    """Index a newly saved document; return an error string if indexing failed.

    Upload remains successful even if indexing fails; unindexed or partially
    indexed documents are invisible to /search.
    """
    state = retrieval.load_state()
    entry = (state or {}).get("documents", {}).get(document_id)
    if entry and entry.get("status") == "complete":
        return None
    try:
        retrieval.index_document(document_id, state=state)
    except Exception as exc:
        logger.exception("Indexing failed for document %s", document_id)
        return str(exc)
    return None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/documents")
async def upload_document(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    try:
        record, duplicate = ingest.ingest_pdf(content, file.filename)
    except ingest.IngestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    index_error = _index_uploaded_document(record["document_id"])
    return {
        **record,
        "duplicate": duplicate,
        "indexed": index_error is None,
        **({"index_error": index_error} if index_error else {}),
        "chunks": storage.load_chunks(record["document_id"]),
    }


@app.get("/documents")
def list_documents(include_chunks: bool = Query(False)) -> dict:
    documents = storage.list_documents()
    if include_chunks:
        for document in documents:
            document["chunks"] = storage.load_chunks(document["document_id"])
    return {"documents": documents}


@app.post("/search")
def search_documents(payload: SearchRequest) -> dict:
    if not payload.question.strip():
        raise HTTPException(status_code=422, detail="question must not be empty.")
    try:
        return search_service.search(
            payload.question,
            k=payload.k,
            document_ids=payload.document_ids,
            rerank=payload.rerank,
        )
    except token_limits.QuestionTooLongError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/ask")
def ask_question(
    payload: AskRequest,
    provider: Any = Depends(get_llm_provider),
) -> dict[str, Any]:
    if not payload.question.strip():
        raise HTTPException(status_code=422, detail="question must not be empty.")
    try:
        return answers.answer_question(
            payload.question,
            document_ids=payload.document_ids,
            rerank=payload.rerank,
            context_passages=payload.context_passages,
            provider=provider,
        )
    except token_limits.QuestionTooLongError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
