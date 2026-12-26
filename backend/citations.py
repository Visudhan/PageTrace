"""Pydantic response validation and backend-owned citation linking.

The model returns only claims with short source IDs. Every citation's real
document, filename, page and excerpt are attached by Python from the selected
passages; model-generated filenames, pages or unknown IDs are never trusted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from backend import config

INSUFFICIENT_EVIDENCE_MESSAGE = "I couldn't find that in the selected PDFs."

_CITATION_TAG = re.compile(r"\s*\[S\d+\]")
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
_WORD = re.compile(r"[a-z0-9]+")
_WHITESPACE = re.compile(r"\s+")
_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
        "have", "in", "is", "it", "its", "of", "on", "or", "that", "the",
        "their", "this", "to", "was", "were", "with",
    }
)


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    source_ids: list[str]


class AnswerPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["answer", "insufficient_evidence"]
    answer: str
    claims: list[Claim]


@dataclass(frozen=True)
class ValidationResult:
    status: str
    answer: str | None
    citations: list[dict[str, Any]]
    claims: list[dict[str, Any]]
    error: str | None


def _clean_text(text: str) -> str:
    """Strip model-emitted [S#] tags and normalize whitespace for support checks."""
    return _WHITESPACE.sub(" ", _CITATION_TAG.sub("", text)).strip()


def _content_tokens(text: str) -> set[str]:
    return {
        token
        for token in _WORD.findall(text.lower())
        if token not in _STOPWORDS and len(token) > 1
    }


def claim_is_supported(
    claim_text: str,
    excerpts: list[str],
    threshold: float | None = None,
) -> bool:
    """Check that a claim is grounded in at least one of its cited excerpts.

    This is a conservative lexical guard, not a claim verifier: a valid source
    ID proves provenance, while this check catches numbers or assertions that
    are absent from the cited text.
    """
    claim = _clean_text(claim_text)
    evidence = " ".join(_clean_text(item) for item in excerpts)
    claim_lower = claim.lower()
    evidence_lower = evidence.lower()
    if not claim_lower:
        return False
    if claim_lower in evidence_lower:
        return True

    # Hallucinated numeric details (e.g. "takes 12 seconds") are never allowed.
    if set(_NUMBER.findall(claim)) - set(_NUMBER.findall(evidence)):
        return False

    claim_tokens = _content_tokens(claim)
    if not claim_tokens:
        return claim_lower in evidence_lower
    evidence_tokens = _content_tokens(evidence)
    overlap = len(claim_tokens & evidence_tokens)
    limit = config.ANSWER_CLAIM_SUPPORT_THRESHOLD if threshold is None else threshold
    return (overlap / len(claim_tokens)) >= limit


def validate_answer_payload(
    raw_text: str,
    source_map: dict[str, dict[str, Any]],
    threshold: float | None = None,
) -> ValidationResult:
    """Validate structured JSON and link every claim to backend-owned metadata."""
    try:
        payload = AnswerPayload.model_validate_json(raw_text)
    except (ValidationError, ValueError):
        return ValidationResult(
            status="invalid_model_response",
            answer=None,
            citations=[],
            claims=[],
            error="Model response did not match the required JSON schema.",
        )

    if payload.status == "insufficient_evidence":
        return ValidationResult(
            status="insufficient_evidence",
            answer=INSUFFICIENT_EVIDENCE_MESSAGE,
            citations=[],
            claims=[],
            error=None,
        )

    answer = _clean_text(payload.answer)
    if not answer:
        return ValidationResult(
            status="invalid_model_response",
            answer=None,
            citations=[],
            claims=[],
            error="Model returned an answer status with an empty answer.",
        )
    if not payload.claims:
        return ValidationResult(
            status="invalid_model_response",
            answer=None,
            citations=[],
            claims=[],
            error="Model returned an answer without any cited claims.",
        )

    validated_claims: list[dict[str, Any]] = []
    cited_ids: list[str] = []
    for claim in payload.claims:
        claim_text = _clean_text(claim.text)
        if not claim_text:
            return ValidationResult(
                status="invalid_model_response",
                answer=None,
                citations=[],
                claims=[],
                error="Model returned a claim with empty text.",
            )
        if not claim.source_ids:
            return ValidationResult(
                status="invalid_citations",
                answer=None,
                citations=[],
                claims=[],
                error="Model returned a claim without source IDs.",
            )
        unique_ids = list(dict.fromkeys(str(item) for item in claim.source_ids))
        for source_id in unique_ids:
            if source_id not in source_map:
                return ValidationResult(
                    status="invalid_citations",
                    answer=None,
                    citations=[],
                    claims=[],
                    error=f"Model cited unknown source ID '{source_id}'.",
                )
        excerpts = [source_map[source_id]["excerpt"] for source_id in unique_ids]
        if not claim_is_supported(claim_text, excerpts, threshold=threshold):
            return ValidationResult(
                status="invalid_citations",
                answer=None,
                citations=[],
                claims=[],
                error="A claim was not supported by its cited passages.",
            )
        validated_claims.append({"text": claim_text, "source_ids": unique_ids})
        for source_id in unique_ids:
            if source_id not in cited_ids:
                cited_ids.append(source_id)

    citations = [dict(source_map[source_id]) for source_id in cited_ids]
    return ValidationResult(
        status="answer",
        answer=answer,
        citations=citations,
        claims=validated_claims,
        error=None,
    )
