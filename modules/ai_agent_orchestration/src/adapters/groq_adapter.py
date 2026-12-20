"""Groq: the fallback LLM provider when Gemini is unavailable.

Groq serves open models through an OpenAI-compatible Chat Completions API.
The Gemini adapter calls `groq_complete` when Gemini has no key, is in its
failure cooldown, is deferred by the client rate limiter, or fails on every
configured model. Only if Groq also fails does a request fall back to the
deterministic offline teacher.

Env: GROQ_API_KEY (empty = disabled), GROQ_MODEL, optional GROQ_FALLBACK_MODEL,
GROQ_RATE_LIMIT_RPM / _BURST / _MAX_WAIT_SEC.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Dict, List

import httpx

from modules.mlops.src.observability import record
from modules.mlops.src.rate_limit import limiter

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.3-70b-versatile"
TIMEOUT_SEC = 60.0
MAX_TOKENS = 8192
RETRY_STATUSES = {429, 500, 502, 503, 504}


def groq_key() -> str:
    return os.getenv("GROQ_API_KEY", "").strip()


def groq_configured() -> bool:
    return bool(groq_key())


def groq_models() -> List[str]:
    main = os.getenv("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    extra = os.getenv("GROQ_FALLBACK_MODEL", "").strip()
    return [main] + ([extra] if extra and extra != main else [])


def _post(payload: dict) -> httpx.Response:
    headers = {"Authorization": f"Bearer {groq_key()}", "Content-Type": "application/json"}
    for attempt in range(2):
        limiter("groq").acquire()
        try:
            with httpx.Client(timeout=TIMEOUT_SEC) as client:
                resp = client.post(GROQ_URL, headers=headers, json=payload)
        except httpx.TransportError:
            if attempt:
                raise
            time.sleep(2.0)
            continue
        if resp.status_code in RETRY_STATUSES and not attempt:
            try:
                time.sleep(min(10.0, max(2.0, float(resp.headers.get("retry-after", 2)))))
            except ValueError:
                time.sleep(2.0)
            continue
        return resp
    return resp


def groq_complete(messages: List[Dict[str, str]], json_mode: bool = True) -> str:
    """Text from Groq. Raises if no key is set or every model fails."""
    if not groq_configured():
        raise RuntimeError("GROQ_API_KEY is not set")
    msgs = [{"role": "assistant" if m.get("role") in ("assistant", "model") else m.get("role", "user"),
             "content": m.get("content", "")} for m in messages]
    last: Exception = RuntimeError("no Groq model tried")
    for model in groq_models():
        payload = {"model": model, "messages": msgs, "temperature": 0.2, "max_tokens": MAX_TOKENS}
        # JSON mode requires the word "json" in the prompt; every prompt here asks for JSON,
        # but don't send the flag if one doesn't, or Groq rejects the request.
        if json_mode and any("json" in (m["content"] or "").lower() for m in msgs):
            payload["response_format"] = {"type": "json_object"}
        t0 = time.perf_counter()
        try:
            resp = _post(payload)
            if resp.status_code == 400 and "response_format" in payload:
                payload.pop("response_format")  # model or prompt not JSON-mode compatible: plain text
                resp = _post(payload)
            resp.raise_for_status()
            data = resp.json()
            text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            usage = data.get("usage") or {}
            if text.strip():
                record("llm", "groq", latency_ms=(time.perf_counter() - t0) * 1000, ok=True, model=model,
                       prompt_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"))
                return text
            last = RuntimeError("empty Groq response")
            record("llm", "groq", latency_ms=(time.perf_counter() - t0) * 1000, ok=False, model=model, error="empty")
        except Exception as exc:  # network, quota, HTTP error, rate limiter
            # Never log the response body or headers: they can echo the request.
            logger.warning("Groq call for '%s' failed (%s)", model, type(exc).__name__)
            record("llm", "groq", latency_ms=(time.perf_counter() - t0) * 1000, ok=False, model=model,
                   error=type(exc).__name__)
            last = exc
    raise RuntimeError(f"Groq failed on all models: {type(last).__name__}")
