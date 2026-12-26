"""Provider-independent LLM interface for grounded answer generation.

Generation is completely separate from retrieval. The Gemini SDK is imported
lazily so /health, /search and all Phase 1-4 tests work without it. API keys
are read from backend environment variables only and never appear in logs or
error messages.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Protocol

from backend import config

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Base class for answer-provider errors."""


class ConfigurationError(LLMError):
    """Provider is misconfigured (disabled, unknown, or missing API key)."""


class ProviderUnavailableError(LLMError):
    """Provider cannot be reached or rejected the request for a non-quota reason."""


class ProviderTimeoutError(LLMError):
    """Provider did not respond within the configured timeout."""


class RateLimitError(LLMError):
    """Provider returned 429 / quota exhaustion."""


class InvalidModelResponseError(LLMError):
    """Provider returned empty or unusable text."""


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: float = 0.0


class LLMProvider(Protocol):
    """Minimal contract: structured JSON text for one grounded question."""

    name: str
    model: str

    def generate(
        self,
        system_instruction: str,
        user_input: str,
        schema: dict[str, Any],
        max_output_tokens: int,
    ) -> LLMResponse:
        ...


class MockProvider:
    """In-process test double; returns queued strings or raises queued errors."""

    name = "mock"
    model = "mock-1"

    def __init__(self, responses: list[str | Exception] | None = None) -> None:
        self.responses = list(responses or ["{}"])
        self.calls: list[dict[str, Any]] = []

    def generate(
        self,
        system_instruction: str,
        user_input: str,
        schema: dict[str, Any],
        max_output_tokens: int,
    ) -> LLMResponse:
        self.calls.append(
            {
                "system_instruction": system_instruction,
                "user_input": user_input,
                "schema": schema,
                "max_output_tokens": max_output_tokens,
            }
        )
        if not self.responses:
            raise InvalidModelResponseError("MockProvider has no queued responses.")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResponse(
            text=str(item),
            provider=self.name,
            model=self.model,
            input_tokens=0,
            output_tokens=0,
        )


class GeminiProvider:
    """Google Gemini API via the canonical google-genai Interactions API."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        client_factory: Any = None,
    ) -> None:
        if not api_key:
            raise ConfigurationError(
                "GEMINI_API_KEY is not set in the backend environment (.env)."
            )
        self._api_key = api_key
        self.model = model or config.GEMINI_MODEL
        self._timeout = float(timeout if timeout is not None else config.LLM_TIMEOUT_SECONDS)
        self._max_retries = int(
            max_retries if max_retries is not None else config.LLM_MAX_RETRIES
        )
        self._client_factory = client_factory
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if self._client_factory is not None:
            self._client = self._client_factory(api_key=self._api_key)
            return self._client
        try:
            from google import genai
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Gemini SDK is not installed: {type(exc).__name__}"
            ) from exc
        self._client = genai.Client(api_key=self._api_key)
        return self._client

    @staticmethod
    def _map_api_error(exc: Exception) -> LLMError:
        code = int(getattr(exc, "code", 0) or 0)
        text = f"{getattr(exc, 'status', '')} {getattr(exc, 'message', '')}".upper()
        logger.warning("Gemini API failure: %s, code=%s", type(exc).__name__, code)
        if _is_timeout_error(exc) or code in (408, 504):
            return ProviderTimeoutError("Gemini request timed out.")
        if code == 429 or "RESOURCE_EXHAUSTED" in text:
            return RateLimitError("Gemini rate limit or daily quota exceeded (HTTP 429).")
        if code == 401:
            return ProviderUnavailableError(
                "Gemini authentication failed (HTTP 401). Check GEMINI_API_KEY; "
                "new authorization keys can take about one minute to activate."
            )
        if code == 403:
            return ProviderUnavailableError(
                "Gemini API access was denied (HTTP 403). Check key restrictions and billing."
            )
        return ProviderUnavailableError(f"Gemini API error (HTTP {code or 'unknown'}).")

    def generate(
        self,
        system_instruction: str,
        user_input: str,
        schema: dict[str, Any],
        max_output_tokens: int,
    ) -> LLMResponse:
        client = self._get_client()
        attempts = 1 + max(0, self._max_retries)
        last_error: Exception | None = None
        for attempt in range(attempts):
            start = time.perf_counter()
            try:
                interaction = client.interactions.create(
                    model=self.model,
                    input=user_input,
                    system_instruction=system_instruction,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": schema,
                    },
                    generation_config={"max_output_tokens": max_output_tokens},
                    store=False,
                    timeout=self._timeout,
                )
                text = getattr(interaction, "output_text", None)
                if not isinstance(text, str) or not text.strip():
                    raise InvalidModelResponseError(
                        "Gemini returned an empty response body."
                    )
                usage = getattr(interaction, "usage", None)
                return LLMResponse(
                    text=text,
                    provider=self.name,
                    model=self.model,
                    input_tokens=_as_int(getattr(usage, "total_input_tokens", None)),
                    output_tokens=_as_int(getattr(usage, "total_output_tokens", None)),
                    latency_ms=(time.perf_counter() - start) * 1000.0,
                )
            except (LLMError, ConfigurationError) as exc:
                raise exc
            except Exception as exc:
                mapped = self._map_api_error(exc)
                last_error = exc
                if isinstance(mapped, (ProviderTimeoutError, ProviderUnavailableError)) and (
                    int(getattr(exc, "code", 0) or 0) >= 500
                    or isinstance(mapped, ProviderTimeoutError)
                ):
                    if attempt + 1 < attempts:
                        logger.warning(
                            "Gemini transient failure (%s); retrying (%d/%d)",
                            type(exc).__name__,
                            attempt + 2,
                            attempts,
                        )
                        continue
                raise mapped from exc
        raise ProviderUnavailableError(
            f"Gemini request failed after {attempts} attempts: {type(last_error).__name__}"
        )


def _is_timeout_error(exc: Exception) -> bool:
    return isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower()


def _as_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def create_provider() -> LLMProvider | None:
    """Return the configured provider, or None when cloud generation is disabled."""
    if not config.LLM_ENABLED:
        return None
    provider = config.LLM_PROVIDER
    if provider == "gemini":
        return GeminiProvider(config.get_gemini_api_key())
    raise ConfigurationError(
        f"Unsupported LLM_PROVIDER '{provider}'. Supported: gemini."
    )
