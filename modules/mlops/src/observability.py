"""Observability: LangSmith tracing plus an in-process metrics registry.

Two complementary views of the same traffic:

* **LangSmith** (optional): every LLM call, guardrail check, retrieval and
  chatbot turn becomes a span in a trace tree, viewable at smith.langchain.com.
  Turned on by LANGSMITH_API_KEY (+ LANGSMITH_TRACING=true, the default when a
  key is present). Everything sent is PII-redacted first by the client's
  hide_inputs / hide_outputs hooks, so no learner's email, phone or name in a
  prompt ever leaves the server, even inside a trace.
* **Local metrics** (always on): counters and latencies for the same events, in
  a bounded ring buffer, and handed to an installed sink (the backend persists
  them in `telemetry_events`) so the admin panel can chart them without
  LangSmith.

    @traced("gemini.generate", run_type="llm")
    def complete(...): ...

    record("llm", "gemini", latency_ms=812, ok=True, model="gemini-…")

Like agent_trace.py, nothing here may break a request: every failure is
swallowed and logged, and the module imports nothing from the backend.
"""

from __future__ import annotations

import functools
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Deque, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LangSmith
# ---------------------------------------------------------------------------

_client = None
_client_lock = threading.Lock()


def _env(*keys: str, default: str = "") -> str:
    for k in keys:
        v = os.getenv(k, "").strip()
        if v:
            return v
    return default


def langsmith_enabled() -> bool:
    """True when an API key is configured and tracing is not explicitly off."""
    if not _env("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"):
        return False
    flag = _env("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", default="true")
    return flag.lower() in ("1", "true", "yes", "on")


def langsmith_project() -> str:
    return _env("LANGSMITH_PROJECT", "LANGCHAIN_PROJECT", default="vidyasaathi")


def langsmith_status() -> Dict[str, Any]:
    """For the admin panel. Never includes the key."""
    endpoint = _env("LANGSMITH_ENDPOINT", "LANGCHAIN_ENDPOINT", default="https://api.smith.langchain.com")
    # api.smith.langchain.com -> smith.langchain.com, eu.api... -> eu.smith..., aws.api... -> aws.smith...
    host = endpoint.split("://", 1)[-1].split("/", 1)[0]
    web = "https://" + (host.replace("api.", "", 1) if "api." in host else "smith.langchain.com")
    return {"enabled": langsmith_enabled(), "project": langsmith_project(), "endpoint": endpoint,
            "url": f"{web}/projects?search={langsmith_project()}" if langsmith_enabled() else None}


def _redact_value(value: Any, depth: int = 0) -> Any:
    """Recursively replace PII in any string inside a trace payload."""
    if depth > 6:
        return "…"
    if isinstance(value, str):
        try:
            from modules.guardrails.src.pii import redact
            return redact(value)[0]
        except Exception:
            return value
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if str(k).lower() in _SECRET_KEYS else _redact_value(v, depth + 1))
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_value(v, depth + 1) for v in value]
    return value


_SECRET_KEYS = frozenset({"api_key", "password", "password_hash", "token", "secret", "authorization",
                          "x-goog-api-key", "email", "phone"})


def _get_client():
    global _client
    if _client is not None:
        return _client
    with _client_lock:
        if _client is None:
            from langsmith import Client
            _client = Client(
                api_key=_env("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"),
                api_url=_env("LANGSMITH_ENDPOINT", "LANGCHAIN_ENDPOINT", default="https://api.smith.langchain.com"),
                hide_inputs=_redact_value,
                hide_outputs=_redact_value,
            )
    return _client


def traced(name: str, run_type: str = "chain", **meta: Any) -> Callable:
    """Decorator: a LangSmith span when enabled, a plain call otherwise.

    The enabled check runs per call, so setting the key does not need the
    decorated modules to be re-imported.
    """

    def deco(fn: Callable) -> Callable:
        traced_fn: Dict[str, Callable] = {}

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if not langsmith_enabled():
                return fn(*args, **kwargs)
            try:
                if "fn" not in traced_fn:
                    from langsmith import traceable
                    traced_fn["fn"] = traceable(name=name, run_type=run_type, client=_get_client(),
                                                project_name=langsmith_project(), metadata=meta or None)(fn)
                inner = traced_fn["fn"]
            except Exception:
                logger.debug("LangSmith tracing unavailable", exc_info=True)
                return fn(*args, **kwargs)
            return inner(*args, **kwargs)

        return wrapper

    return deco


def flush() -> None:
    """Send buffered spans (used by the evaluation CLIs before exiting)."""
    if _client is not None:
        try:
            _client.flush()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Local metrics registry
# ---------------------------------------------------------------------------

_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=5000)
_LOCK = threading.Lock()
_sinks: List[Callable[[Dict[str, Any]], None]] = []
STARTED_AT = time.time()


def add_sink(sink: Callable[[Dict[str, Any]], None]) -> None:
    if sink not in _sinks:
        _sinks.append(sink)


def record(kind: str, name: str, latency_ms: Optional[float] = None, ok: bool = True, **attrs: Any) -> None:
    """One observation: kind = llm | guardrail | rate_limit | chatbot | retrieval | http."""
    event = {"kind": kind, "name": name, "ok": bool(ok),
             "latency_ms": round(float(latency_ms), 2) if latency_ms is not None else None,
             "attrs": {k: v for k, v in attrs.items() if isinstance(v, (str, int, float, bool, type(None)))},
             "ts": time.time(), "at": datetime.now(timezone.utc).isoformat()}
    with _LOCK:
        _BUFFER.append(event)
    for sink in list(_sinks):
        try:
            sink(event)
        except Exception:
            logger.debug("metrics sink failed", exc_info=True)


def _pct(values: List[float], q: float) -> Optional[float]:
    if not values:
        return None
    values = sorted(values)
    idx = min(len(values) - 1, max(0, int(round(q * (len(values) - 1)))))
    return round(values[idx], 1)


def summarize(events: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Counts, error rate and latency percentiles per kind/name."""
    groups: Dict[str, Dict[str, Any]] = {}
    for e in events:
        key = f"{e['kind']}:{e['name']}"
        g = groups.setdefault(key, {"kind": e["kind"], "name": e["name"], "count": 0, "errors": 0, "lat": []})
        g["count"] += 1
        g["errors"] += 0 if e.get("ok", True) else 1
        if e.get("latency_ms") is not None:
            g["lat"].append(float(e["latency_ms"]))
    out = []
    for g in groups.values():
        lat = g.pop("lat")
        out.append({**g, "error_rate": round(g["errors"] / g["count"], 4) if g["count"] else 0.0,
                    "p50_ms": _pct(lat, 0.5), "p95_ms": _pct(lat, 0.95),
                    "avg_ms": round(sum(lat) / len(lat), 1) if lat else None})
    return {"series": sorted(out, key=lambda x: (-x["count"], x["kind"]))}


def snapshot(window_sec: float = 3600.0) -> Dict[str, Any]:
    """Summary of this process's events within the window."""
    cutoff = time.time() - window_sec
    with _LOCK:
        events = [e for e in _BUFFER if e["ts"] >= cutoff]
    return {"window_sec": window_sec, "events": len(events), **summarize(events)}


def recent(kind: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    with _LOCK:
        items = [e for e in _BUFFER if kind is None or e["kind"] == kind]
    return items[-limit:][::-1]


class timer:
    """with timer() as t: ...; t.ms"""

    def __enter__(self):
        self._t0 = time.perf_counter()
        self.ms = 0.0
        return self

    def __exit__(self, *exc):
        self.ms = (time.perf_counter() - self._t0) * 1000
        return False
