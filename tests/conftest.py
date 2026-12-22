"""Tests never read the project's .env, so a real GROQ_API_KEY there can't be used (or spent)
by the test suite. Every test runs with the default, LLM_PROVIDER=mock, unless it sets its own."""
import os

os.environ["CLEARLEASE_IGNORE_ENV_FILE"] = "1"
os.environ.pop("LLM_PROVIDER", None)
os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("LLM_MODEL", None)
