"""One LLM interface, several providers. Selected by env var LLM_PROVIDER.

  LLM_PROVIDER=mock       (default) replay recorded JSON from mock_responses/, no key needed
  LLM_PROVIDER=gemini     Gemini via google-genai; model from LLM_MODEL (default gemini-2.5-flash)
  LLM_PROVIDER=groq       open-weights models hosted by Groq; key from GROQ_API_KEY,
                          models from LLM_MODEL, comma-separated (default openai/gpt-oss-120b, then openai/gpt-oss-20b)

Every provider has the same call: complete_json(task, system, user, schema) -> dict.
The LLM only extracts text; callers validate the dict with Pydantic, and code
(never the LLM) computes dates, arithmetic and status.

Mock key = sha256(task + "\n" + user)[:16]. `user` holds only the input data
(the rendered messages), and instructions live in `system`, so changing the
prompt wording does not invalidate recordings; changing the thread does.
"""
import hashlib
import json
import os
from pathlib import Path
from typing import Protocol

MOCK_DIR = Path(__file__).resolve().parent / "mock_responses"


class LLMError(RuntimeError):
    """Provider unavailable, missing recording, refusal, or non-JSON output."""


class LLM(Protocol):
    name: str

    def complete_json(self, task: str, system: str, user: str, schema: dict) -> dict: ...


def mock_key(task: str, user: str) -> str:
    return hashlib.sha256(f"{task}\n{user}".encode("utf-8")).hexdigest()[:16]


class MockLLM:
    name = "mock"

    def __init__(self, directory: Path = MOCK_DIR):
        self.directory = Path(directory)

    def path_for(self, task: str, user: str) -> Path:
        return self.directory / f"{task}_{mock_key(task, user)}.json"

    def complete_json(self, task: str, system: str, user: str, schema: dict) -> dict:
        path = self.path_for(task, user)
        if not path.exists():
            raise LLMError(
                f"Mock provider has no recorded response for this input ({path.name}). "
                "The mock only covers sample_data/thread.txt; set LLM_PROVIDER=groq "
                "and GROQ_API_KEY (hosted open-weights model) to run on other threads."
            )
        data = json.loads(path.read_text(encoding="utf-8"))
        # Keys starting with "_" are recording notes, not model output.
        return {k: v for k, v in data.items() if not k.startswith("_")}


class GeminiLLM:
    name = "gemini"

    def __init__(self, model: str | None = None):
        try:
            from google import genai
        except ImportError as e:
            raise LLMError("LLM_PROVIDER=gemini needs `pip install google-genai`.") from e
        self.model = model or os.getenv("LLM_MODEL", "gemini-2.5-flash")
        self.client = genai.Client()  # reads GEMINI_API_KEY / GOOGLE_API_KEY

    def complete_json(self, task: str, system: str, user: str, schema: dict) -> dict:
        from google.genai import types

        response = self.client.models.generate_content(
            model=self.model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system + "\n\nReturn JSON matching this schema:\n" + json.dumps(schema),
                response_mime_type="application/json",
            ),
        )
        try:
            return json.loads(response.text or "")
        except json.JSONDecodeError as e:
            raise LLMError(f"{task}: model returned non-JSON output.") from e


class _RateLimited(Exception):
    def __init__(self, wait: float | None):
        self.wait = wait


class GroqLLM:
    """Open-weights models hosted by Groq, through its OpenAI-compatible chat API.
    Standard library only. Key from GROQ_API_KEY (server-side env var, never sent to the
    browser).

    Models: LLM_MODEL, a comma-separated list tried in order, or DEFAULT_MODELS. On Groq each
    model has its own rate limit, so when the first is busy (or retired, or returns bad JSON)
    the next one answers. Which model answered doesn't change what is trusted: every answer is
    validated by Pydantic and every quote by verify.py.

    Uses JSON mode (response_format json_object) with the schema written into the system
    prompt. Strict json_schema mode is only on some models.

    Free-tier keys have a small tokens-per-minute budget. Besides the fallback chain:
    identical prompts (the example chips everyone clicks) are answered from memory, since
    temperature is 0; and when every model is busy, a short wait is retried once.
    """
    name = "groq"
    URL = "https://api.groq.com/openai/v1/chat/completions"
    # llama-3.3-70b-versatile returned model_not_found on a free-tier key (Dec 2026), so it is not a default.
    DEFAULT_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
    DEFAULT_MODEL = DEFAULT_MODELS[0]
    CACHE_SIZE = 256
    MAX_WAIT_S = 12.0
    _cache: "dict[str, dict]" = {}
    _unavailable: "set[str]" = set()  # models Groq said don't exist for this key; skipped from then on

    def __init__(self, model: str | None = None, timeout: float = 60):
        self.key = os.getenv("GROQ_API_KEY", "").strip()
        if not self.key:
            raise LLMError("LLM_PROVIDER=groq needs GROQ_API_KEY (create one at console.groq.com).")
        chosen = model or os.getenv("LLM_MODEL") or ""
        self.models = [m.strip() for m in chosen.split(",") if m.strip()] or list(self.DEFAULT_MODELS)
        self.model = self.models[0]
        self.timeout = timeout

    def complete_json(self, task: str, system: str, user: str, schema: dict) -> dict:
        import hashlib

        key = hashlib.sha256(json.dumps([self.models, system, user, schema]).encode("utf-8")).hexdigest()
        if key in GroqLLM._cache:
            return json.loads(json.dumps(GroqLLM._cache[key]))  # a copy, so callers can't change it
        out = self._complete(task, system, user, schema)
        if len(GroqLLM._cache) >= self.CACHE_SIZE:
            GroqLLM._cache.pop(next(iter(GroqLLM._cache)))
        GroqLLM._cache[key] = out
        return json.loads(json.dumps(out))

    def _complete(self, task: str, system: str, user: str, schema: dict) -> dict:
        import logging
        import time

        log = logging.getLogger("clearlease.llm")
        waits: dict[str, float] = {}
        last_error: LLMError | None = None
        models = [m for m in self.models if m not in GroqLLM._unavailable] or self.models
        for model in models:
            try:
                return self._call(model, task, system, user, schema)
            except _RateLimited as e:
                if e.wait is not None:
                    waits[model] = e.wait
            except (AuthError, Unreachable):  # the same for every model
                raise
            except LLMError as e:  # retired model, bad JSON, server error: try the next model
                log.warning("Groq %s failed on %s: %s", model, task, e)
                last_error = e
        if waits:
            model, wait = min(waits.items(), key=lambda kv: kv[1])
            if wait <= self.MAX_WAIT_S:
                time.sleep(wait + 0.25)
                try:
                    return self._call(model, task, system, user, schema)
                except _RateLimited:
                    pass
        if last_error and not waits:
            raise last_error
        raise LLMError("The AI service is busy (rate limit). Try again in a minute.")

    @staticmethod
    def _retry_after(err, detail: str) -> float | None:
        """Seconds Groq asks us to wait, from the retry-after header or 'try again in 7.5s'."""
        import re
        try:
            value = err.headers.get("retry-after") if err.headers else None
            if value:
                return float(value)
        except (TypeError, ValueError):
            pass
        m = re.search(r"try again in (?:(\d+)m)?(\d+(?:\.\d+)?)s", detail)
        return (int(m.group(1) or 0) * 60 + float(m.group(2))) if m else None

    def _call(self, model: str, task: str, system: str, user: str, schema: dict) -> dict:
        import logging
        import urllib.error
        import urllib.request

        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system + "\n\nReply with one JSON object that matches this JSON schema, "
                                                       "and nothing else:\n" + json.dumps(schema)},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
            "max_tokens": 2048,
            "response_format": {"type": "json_object"},
        }
        if "gpt-oss" in model:  # reasoning models: keep the hidden reasoning short so the answer fits
            body["reasoning_effort"] = "low"
        req = urllib.request.Request(self.URL, data=json.dumps(body).encode("utf-8"), headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json", "User-Agent": "clearlease-demo/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:300]
            if e.code == 429:
                logging.getLogger("clearlease.llm").warning("Groq rate limit on %s (%s): %s", task, model, detail)
                raise _RateLimited(self._retry_after(e, detail)) from e
            if e.code in (401, 403):  # same key for every model, so stop here
                raise AuthError("The AI service rejected the API key. Check GROQ_API_KEY.") from e
            if e.code == 404 or "model_not_found" in detail or "decommissioned" in detail:
                GroqLLM._unavailable.add(model)
            raise LLMError(f"Groq returned HTTP {e.code} for model {model!r}: {detail}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise Unreachable("Can't reach the AI service right now. Try again shortly.") from e
        try:
            text = data["choices"][0]["message"]["content"]
            return json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
            raise LLMError(f"{task}: the model returned something that isn't valid JSON.") from e


class AuthError(LLMError):
    pass


class Unreachable(LLMError):
    pass



def load_env_file(path) -> list[str]:
    """Read KEY=VALUE lines from a .env file into os.environ, so the key doesn't have to be set
    in every terminal. Variables already set in the environment win. Blank lines and # comments
    are skipped; surrounding quotes are removed. Returns the names it set (never the values)."""
    from pathlib import Path

    path = Path(path)
    if not path.is_file():
        return []
    set_names = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if name and name not in os.environ:
            os.environ[name] = value
            set_names.append(name)
    return set_names


PROVIDERS = {"mock": MockLLM, "groq": GroqLLM, "gemini": GeminiLLM}


def get_llm(provider: str | None = None) -> LLM:
    name = (provider or os.getenv("LLM_PROVIDER") or "mock").lower()
    if name not in PROVIDERS:
        raise LLMError(f"Unknown LLM_PROVIDER={name!r}; use one of {sorted(PROVIDERS)}.")
    return PROVIDERS[name]()
