"""Groq chat-completions client (OpenAI-compatible HTTPS). Owner: Sunny (Member 3 – RAG & AI Question Answering).

The LLM is OPTIONAL: it only phrases answers from passages we give it. Any failure raises
LLMUnavailable and qa.py switches to the extractive answer — a failure is never an API error.

Policy (kept small and predictable):
  - no GROQ_API_KEY                → LLMUnavailable immediately (no network call)
  - 429 or 5xx                     → wait 1 s, retry once, then try the fallback model
  - timeout / network error        → go straight to the fallback model (a retry would double the wait)
  - other 4xx (bad model/request)  → try the fallback model; 401/403 (bad key) → give up
Worst case ≈ 2 models × 2 tries × LLM_TIMEOUT_S. temperature 0 → repeatable answers.
The API key is only ever placed in the Authorization header; it is never logged.
"""
import logging
import time

import httpx

from app.config import settings

log = logging.getLogger("policylens.llm")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
TEMPERATURE = 0
MAX_TOKENS = 300
RETRY_DELAY_S = 1.0
_RETRYABLE = {429, 500, 502, 503, 504}
REASONING_PREFIXES = ("openai/gpt-oss",)  # Groq's current production models (Llama 3.x shut down 2026-08)
REASONING_EXTRA_TOKENS = 1024


class LLMUnavailable(Exception):
    """The LLM could not produce an answer (no key, timeout, rate limit, server error...)."""


class _GiveUp(Exception):
    """Internal: stop trying any model (e.g. the key itself is rejected)."""


def is_enabled() -> bool:
    return settings.llm_enabled


def _payload(model: str, messages: list[dict], max_tokens: int) -> dict:
    body = {"model": model, "messages": messages, "temperature": TEMPERATURE, "max_tokens": max_tokens}
    if model.startswith(REASONING_PREFIXES):
        # Reasoning models spend hidden "thinking" tokens from the same budget before the answer.
        # Keep the thinking short and give it room, or the visible answer comes back empty.
        body["reasoning_effort"] = "low"
        body["max_tokens"] = max_tokens + REASONING_EXTRA_TOKENS
    return body


def _post(model: str, messages: list[dict], max_tokens: int) -> httpx.Response:
    return httpx.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {settings.groq_api_key.strip()}"},
        json=_payload(model, messages, max_tokens),
        timeout=settings.llm_timeout_s,
    )


def _try_model(model: str, messages: list[dict], max_tokens: int) -> str | None:
    """Return the reply text, or None to move on to the next model."""
    for attempt in range(2):  # first try + 1 retry
        try:
            response = _post(model, messages, max_tokens)
        except httpx.HTTPError as exc:  # timeout, DNS, connection refused...
            log.warning("LLM %s request failed: %s", model, type(exc).__name__)
            return None
        if response.status_code == 200:
            try:
                content = response.json()["choices"][0]["message"]["content"] or ""
            except (ValueError, KeyError, IndexError, TypeError):
                log.warning("LLM %s returned an unexpected body", model)
                return None
            if not content.strip():
                log.warning("LLM %s returned an empty answer", model)
                return None
            return content
        if response.status_code in (401, 403):
            log.warning("LLM rejected the API key (HTTP %s)", response.status_code)
            raise _GiveUp()
        if response.status_code in _RETRYABLE and attempt == 0:
            log.info("LLM %s HTTP %s — retrying once", model, response.status_code)
            time.sleep(RETRY_DELAY_S)
            continue
        log.warning("LLM %s HTTP %s", model, response.status_code)
        return None
    return None


def chat(messages: list[dict], max_tokens: int = MAX_TOKENS) -> tuple[str, str]:
    """Send chat messages; return (reply text, model that answered). Raises LLMUnavailable."""
    if not is_enabled():
        raise LLMUnavailable("GROQ_API_KEY is not set")
    models = [settings.groq_model]
    if settings.groq_fallback_model and settings.groq_fallback_model != settings.groq_model:
        models.append(settings.groq_fallback_model)
    try:
        for model in models:
            reply = _try_model(model, messages, max_tokens)
            if reply is not None:
                return reply.strip(), model
    except _GiveUp:
        pass
    raise LLMUnavailable("all LLM attempts failed")
