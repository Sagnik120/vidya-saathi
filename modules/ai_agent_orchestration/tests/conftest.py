import pytest

from modules.ai_agent_orchestration.src.adapters import gemini_adapter


@pytest.fixture(autouse=True)
def _no_gemini_cooldown():
    """A simulated outage in one test must not skip another test's call."""
    gemini_adapter._cooldown["until"] = 0.0
    yield
    gemini_adapter._cooldown["until"] = 0.0


@pytest.fixture(autouse=True)
def _no_real_groq(monkeypatch):
    """Unit tests must not reach a real provider or tracer through a developer's .env:
    a working GROQ_API_KEY turned "fall back offline" into a live Groq answer.
    Tests that exercise Groq set their own fake key."""
    monkeypatch.setenv("GROQ_API_KEY", "")  # empty, not unset: config would re-read .env into an unset var
    # LangSmith ships spans over httpx too, which tests that patch httpx would count.
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
