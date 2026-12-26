"""Grounded answer orchestration for POST /ask.

Retrieval always runs first and independently of any cloud provider. Only the
question and the selected passages are passed to the answer provider; no
automatic cloud fallback occurs when the provider is unavailable.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from backend import citations, config, llm_provider, prompts, search_service

logger = logging.getLogger(__name__)

_UNSET = object()
PROVIDER_UNSET = _UNSET


def _resolve_provider(
    provider: Any,
) -> tuple[llm_provider.LLMProvider | None, str | None]:
    if provider is not _UNSET:
        if provider is None:
            return None, (
                "Cloud answer generation is disabled (LLM_ENABLED=0); "
                "passages are returned below."
            )
        return provider, None
    try:
        created = llm_provider.create_provider()
    except llm_provider.ConfigurationError as exc:
        return None, str(exc)
    if created is None:
        return None, (
            "Cloud answer generation is disabled (LLM_ENABLED=0); "
            "passages are returned below."
        )
    return created, None


def answer_question(
    question: str,
    document_ids: list[str] | None = None,
    rerank: bool | None = None,
    context_passages: int | None = None,
    provider: Any = _UNSET,
) -> dict[str, Any]:
    """Run retrieval, then generate and validate a grounded answer."""
    if not question.strip():
        raise ValueError("question must not be empty.")

    k = config.DEFAULT_ANSWER_CONTEXT_PASSAGES if context_passages is None else int(
        context_passages
    )
    k = max(1, min(k, config.MAX_ANSWER_CONTEXT_PASSAGES))
    use_rerank = config.ANSWER_RERANK_DEFAULT if rerank is None else bool(rerank)

    started = time.perf_counter()
    search_result = search_service.search(
        question,
        k=k,
        document_ids=document_ids,
        rerank=use_rerank,
    )
    retrieval_ms = (time.perf_counter() - started) * 1000.0
    results = list(search_result["results"])

    def response(
        status: str,
        answer: str | None = None,
        error: str | None = None,
        citing: list[dict[str, Any]] | None = None,
        claims: list[dict[str, Any]] | None = None,
        gen_ms: float = 0.0,
        usage: dict[str, int | None] | None = None,
        provider_obj: llm_provider.LLMProvider | None = None,
    ) -> dict[str, Any]:
        return {
            "status": status,
            "answer": answer,
            "error": error,
            "citations": citing or [],
            "claims": claims or [],
            "results": results,
            "reranked": bool(search_result.get("reranked", False)),
            "candidate_count": search_result.get("candidate_count"),
            "rerank_warning": search_result.get("rerank_warning"),
            "provider": getattr(provider_obj, "name", None),
            "model": getattr(provider_obj, "model", None),
            "usage": usage or {"input_tokens": None, "output_tokens": None},
            "latency_ms": {
                "retrieval": round(retrieval_ms, 3),
                "generation": round(gen_ms, 3),
                "total": round(retrieval_ms + gen_ms, 3),
            },
        }

    if not results:
        return response(
            "insufficient_evidence",
            answer=citations.INSUFFICIENT_EVIDENCE_MESSAGE,
        )

    active_provider, provider_error = _resolve_provider(provider)
    if active_provider is None:
        return response("provider_unavailable", error=provider_error)

    system_instruction, user_input, source_map = prompts.build_grounded_prompt(
        question, results
    )
    gen_started = time.perf_counter()
    try:
        llm_response = active_provider.generate(
            system_instruction=system_instruction,
            user_input=user_input,
            schema=citations.AnswerPayload.model_json_schema(),
            max_output_tokens=config.ANSWER_MAX_OUTPUT_TOKENS,
        )
    except (
        llm_provider.ConfigurationError,
        llm_provider.ProviderUnavailableError,
        llm_provider.ProviderTimeoutError,
    ) as exc:
        return response(
            "provider_unavailable",
            error=str(exc),
            gen_ms=(time.perf_counter() - gen_started) * 1000.0,
            provider_obj=active_provider,
        )
    except llm_provider.RateLimitError as exc:
        return response(
            "rate_limit_exceeded",
            error=str(exc),
            gen_ms=(time.perf_counter() - gen_started) * 1000.0,
            provider_obj=active_provider,
        )
    except llm_provider.InvalidModelResponseError as exc:
        return response(
            "invalid_model_response",
            error=str(exc),
            gen_ms=(time.perf_counter() - gen_started) * 1000.0,
            provider_obj=active_provider,
        )
    except Exception as exc:
        logger.warning("Unexpected answer provider failure: %s", type(exc).__name__)
        return response(
            "provider_unavailable",
            error="Answer provider failed unexpectedly; passages are returned below.",
            gen_ms=(time.perf_counter() - gen_started) * 1000.0,
            provider_obj=active_provider,
        )

    gen_ms = (time.perf_counter() - gen_started) * 1000.0
    usage = {
        "input_tokens": llm_response.input_tokens,
        "output_tokens": llm_response.output_tokens,
    }
    validated = citations.validate_answer_payload(llm_response.text, source_map)
    return response(
        validated.status,
        answer=validated.answer,
        error=validated.error,
        citing=validated.citations,
        claims=validated.claims,
        gen_ms=gen_ms,
        usage=usage,
        provider_obj=active_provider,
    )
