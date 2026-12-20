"""Gemini → Groq → offline fallback chain. HTTP is stubbed; no network."""

import pytest

from modules.ai_agent_orchestration.src.adapters import gemini_adapter as ga
from modules.ai_agent_orchestration.src.adapters import groq_adapter as gq
from modules.mlops.src import rate_limit

MSGS = [{"role": "system", "content": "Return JSON only."}, {"role": "user", "content": "hi"}]


class _Resp:
    def __init__(self, status, data=None):
        self.status_code, self._data, self.headers = status, data or {}, {}

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setattr(ga, "_cooldown", {"until": 0.0})
    monkeypatch.setattr(ga, "RETRY_DELAYS_SEC", ())
    monkeypatch.setattr(gq.time, "sleep", lambda s: None)
    monkeypatch.delenv("GEMINI_FALLBACK_MODEL", raising=False)
    monkeypatch.delenv("GROQ_FALLBACK_MODEL", raising=False)
    rate_limit.reset()
    yield
    rate_limit.reset()


def _groq_ok(monkeypatch, calls):
    def post(payload):
        calls.append(payload)
        return _Resp(200, {"choices": [{"message": {"content": '{"reply": "from groq"}'}}], "usage": {}})
    monkeypatch.setattr(gq, "_post", post)


def _gemini_status(monkeypatch, status):
    monkeypatch.setattr(ga.GeminiLLMAdapter, "_post_with_retry", lambda self, u, h, p: _Resp(status))


def test_gemini_failure_falls_back_to_groq(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    calls = []
    _groq_ok(monkeypatch, calls)
    _gemini_status(monkeypatch, 503)
    out = ga.GeminiLLMAdapter(api_key="g").complete(MSGS)
    assert out == '{"reply": "from groq"}'
    assert calls[0]["response_format"] == {"type": "json_object"}
    assert calls[0]["messages"][0]["role"] == "system"
    # Gemini is now cooling down: the next call goes straight to Groq.
    _gemini_status(monkeypatch, 200)
    assert ga.GeminiLLMAdapter(api_key="g").complete(MSGS) == '{"reply": "from groq"}'
    assert len(calls) == 2


def test_no_gemini_key_uses_groq_and_factory_is_live(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    calls = []
    _groq_ok(monkeypatch, calls)
    adapter = ga.get_llm_adapter()
    assert isinstance(adapter, ga.GeminiLLMAdapter)
    assert adapter.complete(MSGS) == '{"reply": "from groq"}'


def test_both_fail_offline_or_raise(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setattr(gq, "_post", lambda payload: _Resp(500))
    _gemini_status(monkeypatch, 503)
    offline = ga.GeminiLLMAdapter(api_key="g").complete(MSGS)
    assert offline and "groq" not in offline
    monkeypatch.setattr(ga, "_cooldown", {"until": 0.0})
    with pytest.raises(RuntimeError):
        ga.GeminiLLMAdapter(api_key="g", raise_on_failure=True).complete(MSGS)


def test_no_groq_key_keeps_old_behaviour(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert isinstance(ga.get_llm_adapter(), ga.SmartMockLLMAdapter)
    with pytest.raises(RuntimeError):
        ga.GeminiLLMAdapter(api_key="", raise_on_failure=True).complete(MSGS)


def test_groq_drops_json_mode_on_400(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    seen = []

    def post(payload):
        seen.append(dict(payload))
        if "response_format" in payload:
            return _Resp(400)
        return _Resp(200, {"choices": [{"message": {"content": "plain"}}]})
    monkeypatch.setattr(gq, "_post", post)
    assert gq.groq_complete(MSGS) == "plain"
    assert "response_format" in seen[0] and "response_format" not in seen[1]
