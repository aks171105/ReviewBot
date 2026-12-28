"""Gemini and mock providers. Mock output is never marked as a live model response."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from pydantic import ValidationError

from reviewbot.errors import ConfigurationError, LLMResponseError, QuotaExhaustedError
from reviewbot.models import ReviewLLMOutput, Suggestion
from reviewbot.prompt import SYSTEM_PROMPT


@dataclass
class LLMResult:
    suggestions: list[Suggestion] = field(default_factory=list)
    schema_errors: list[str] = field(default_factory=list)
    provider: str = "mock"
    model: str = "mock-llm"
    version: str = ""
    live: bool = False
    status: str = "ok"
    message: str = ""


class MockLLM:
    """Deterministic provider for tests and explicit local demos."""

    def __init__(
        self, suggestions: list[dict] | None = None, error: Exception | None = None, raw: str | None = None
    ) -> None:
        self._suggestions = suggestions
        self._error = error
        self._raw = raw

    def generate(self, user_prompt: str) -> LLMResult:
        del user_prompt
        if self._error:
            raise self._error
        if self._raw is not None:
            suggestions, errors = parse_model_json(self._raw)
            return LLMResult(
                suggestions=suggestions, schema_errors=errors, provider="mock", model="mock-llm", live=False
            )
        suggestions, errors = parse_model_json(json.dumps({"suggestions": self._suggestions or []}))
        return LLMResult(
            suggestions=suggestions, schema_errors=errors, provider="mock", model="mock-llm", live=False
        )


class GeminiLLM:
    """Official google-genai client. Tools are not enabled."""

    def __init__(
        self, api_key: str, model: str, *, timeout_ms: int, max_output_tokens: int, max_attempts: int = 2
    ) -> None:
        if not api_key:
            raise ConfigurationError("GEMINI_API_KEY is missing")
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.max_attempts = max_attempts
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise ConfigurationError("google-genai is not installed") from exc
        self._types = types
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )

    def generate(self, user_prompt: str) -> LLMResult:
        types = self._types
        config = types.GenerateContentConfig(
            temperature=0.0,
            seed=7,
            max_output_tokens=self.max_output_tokens,
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_json_schema=ReviewLLMOutput.model_json_schema(),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.MINIMAL,
                include_thoughts=False,
            ),
        )
        last_error: Exception | None = None
        for attempt in range(self.max_attempts):
            try:
                response = self._client.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=config,
                )
            except Exception as exc:
                if _is_quota(exc):
                    raise QuotaExhaustedError(
                        "Gemini free-tier quota is exhausted. ReviewBot stopped without trying a paid model."
                    ) from exc
                if _is_transient(exc) and attempt + 1 < self.max_attempts:
                    last_error = exc
                    continue
                raise LLMResponseError(f"Gemini request failed: {exc.__class__.__name__}") from exc
            text = getattr(response, "text", None) or ""
            if not text.strip():
                raise LLMResponseError("Gemini returned an empty response")
            suggestions, errors = parse_model_json(text)
            return LLMResult(
                suggestions=suggestions,
                schema_errors=errors,
                provider="gemini",
                model=self.model,
                live=True,
                version=getattr(response, "model_version", None) or "",
                status="ok",
            )
        raise LLMResponseError(
            f"Gemini request failed: {last_error.__class__.__name__ if last_error else 'unknown'}"
        )


def parse_model_json(payload: str) -> tuple[list[Suggestion], list[str]]:
    """Parse model JSON. Invalid items become schema errors and valid items are kept."""
    text = payload.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMResponseError(f"model returned malformed JSON: {exc}") from exc
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("suggestions"), list):
        items = data["suggestions"]
    else:
        raise LLMResponseError("model JSON did not contain a suggestions array")
    suggestions: list[Suggestion] = []
    errors: list[str] = []
    for index, item in enumerate(items):
        try:
            suggestions.append(Suggestion.model_validate(item))
        except ValidationError as exc:
            errors.append(f"suggestion {index} failed schema validation: {exc.errors()[0]['msg']}")
    return suggestions, errors


def _is_quota(exc: Exception) -> bool:
    text = str(exc).lower()
    name = exc.__class__.__name__.lower()
    return "resource_exhausted" in text or "quota" in text or "429" in text or "rate" in name


def _is_transient(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(token in text for token in ("503", "unavailable", "deadline", "timeout", "502", "504"))
