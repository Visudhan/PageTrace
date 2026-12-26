"""PDF validation, page-by-page extraction and document ingestion."""

from __future__ import annotations

import hashlib
import io
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from backend import chunking, config, storage

logger = logging.getLogger(__name__)


class IngestError(Exception):
    """Base error mapped to an HTTP status code by the API layer."""

    status_code = 400


class OversizedPDFError(IngestError):
    status_code = 413


class InvalidPDFError(IngestError):
    status_code = 400


class EncryptedPDFError(IngestError):
    status_code = 400


class ScannedPDFError(IngestError):
    status_code = 422


def extract_pages(content: bytes) -> list[str]:
    """Validate PDF bytes and extract text for each physical page (1-based order)."""
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise OversizedPDFError(
            f"File exceeds the {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit."
        )
    if not content.lstrip().startswith(b"%PDF-"):
        raise InvalidPDFError("File is not a PDF (missing %PDF- header).")

    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise InvalidPDFError(f"Could not read PDF file: {exc}") from exc

    if reader.is_encrypted:
        raise EncryptedPDFError(
            "Encrypted or password-protected PDFs are not supported."
        )
    if len(reader.pages) == 0:
        raise InvalidPDFError("PDF contains no pages.")

    pages: list[str] = []
    for page_number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise InvalidPDFError(
                f"Could not extract text from page {page_number}: {exc}"
            ) from exc
        if not text.strip():
            logger.warning("Page %s has no extractable text", page_number)
        pages.append(text)
    return pages


def ingest_pdf(content: bytes, filename: str | None) -> tuple[dict[str, Any], bool]:
    """Ingest PDF bytes; return (document record, was_duplicate).

    Duplicate detection uses the SHA-256 hash of the file bytes, which is also
    the deterministic document ID used in later phases.
    """
    pages = extract_pages(content)
    document_id = hashlib.sha256(content).hexdigest()
    display_name = Path(filename or "upload.pdf").name or "upload.pdf"

    existing = storage.get_document(document_id)
    if existing is not None:
        return existing, True

    chunks, empty_pages = chunking.chunk_pages(pages, document_id, display_name)
    if not chunks:
        raise ScannedPDFError(
            "No extractable text found on any page. This looks like a scanned "
            "image PDF and requires OCR before ingestion."
        )

    record: dict[str, Any] = {
        "document_id": document_id,
        "filename": display_name,
        "size_bytes": len(content),
        "page_count": len(pages),
        "empty_pages": empty_pages,
        "chunk_count": len(chunks),
        "status": "ready",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    storage.save_document(record, chunks, content)
    return record, False
