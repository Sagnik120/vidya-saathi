"""Repo-wide pytest setup: test runs must never send traces to the real
LangSmith project configured in .env (set before any app module loads .env)."""
import os

os.environ["LANGSMITH_TRACING"] = "false"
