"""Free-model JSON chat over OpenAI-compatible endpoints.

Chain: Groq -> Gemini -> OpenRouter (:free) -> Ollama (local). Providers without a key are skipped.
Every attempt is appended to CALL_LOG. Keys are never logged.
"""
from __future__ import annotations

import json
import os
import re
import sys

import requests

from .types import CallLog

GROQ_MODEL = "openai/gpt-oss-20b"
GEMINI_MODEL = "gemini-2.5-flash-lite"
OPENROUTER_MODEL = "google/gemma-4-31b-it:free"  # open-weight, pricing 0 on GET /api/v1/models (Dec 2026)
OLLAMA_MODEL = "qwen3:8b"

# (name, base_url, model, env var for the key; None = no key needed)
PROVIDERS = [
    ("groq", "https://api.groq.com/openai/v1", GROQ_MODEL, "GROQ_API_KEY"),
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai", GEMINI_MODEL, "GEMINI_API_KEY"),
    ("openrouter", "https://openrouter.ai/api/v1", OPENROUTER_MODEL, "OPENROUTER_API_KEY"),
    ("ollama", "http://localhost:11434/v1", OLLAMA_MODEL, None),
]
TIMEOUT = {"ollama": 180}
DEFAULT_TIMEOUT = 60

CALL_LOG: list[CallLog] = []


class LLMUnavailable(RuntimeError):
    """Every provider failed or none was configured."""


def _key(name: str, env: str, api_keys: dict | None) -> str | None:
    api_keys = api_keys or {}
    key = api_keys.get(name) or api_keys.get(env) or os.environ.get(env)
    if not key and "streamlit" in sys.modules:  # only read secrets when the app is running
        try:
            key = sys.modules["streamlit"].secrets.get(env)
        except Exception:  # no secrets.toml
            key = None
    return key or None


def _parse_json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("reply is JSON but not an object")
    return data


def _post(base, model, key, messages, timeout):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = {"model": model, "messages": messages, "temperature": 0,
            "response_format": {"type": "json_object"}}
    r = requests.post(f"{base}/chat/completions", headers=headers, json=body, timeout=timeout)
    if r.status_code >= 400:  # 429, 5xx, auth errors: all fall through to the next provider
        raise requests.HTTPError(f"HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    usage = data.get("usage") or {}
    return data["choices"][0]["message"].get("content") or "", usage


def chat_json(system: str, user: str, schema_hint: str, purpose: str,
              api_keys: dict | None = None, local_only: bool = False) -> tuple[dict, CallLog]:
    """Return (parsed JSON object, CallLog of the successful call). Raises LLMUnavailable."""
    messages = [
        {"role": "system", "content": f"{system}\nReply with one JSON object only, matching:\n{schema_hint}"},
        {"role": "user", "content": user},
    ]
    errors = []
    for name, base, model, env in PROVIDERS:
        if local_only and name != "ollama":
            continue
        key = _key(name, env, api_keys) if env else None
        if env and not key:
            continue
        msgs = list(messages)
        if name == "ollama":  # qwen3 soft switch: skip the slow thinking phase
            msgs[-1] = {"role": "user", "content": user + "\n/no_think"}
        for attempt in range(2):  # second attempt = one JSON-repair retry
            log = CallLog(provider=name, model=model, purpose=purpose, prompt_tokens=0,
                          completion_tokens=0, ok=False)
            CALL_LOG.append(log)
            try:
                content, usage = _post(base, model, key, msgs, TIMEOUT.get(name, DEFAULT_TIMEOUT))
            except (requests.RequestException, KeyError, IndexError, ValueError) as e:
                log.error = str(e)[:300]
                break  # transport/HTTP error: go to the next provider
            log.prompt_tokens = int(usage.get("prompt_tokens") or 0)
            log.completion_tokens = int(usage.get("completion_tokens") or 0)
            try:
                result = _parse_json(content)
            except ValueError as e:
                log.error = f"invalid JSON: {e}"[:300]
                msgs = msgs + [{"role": "assistant", "content": content[:2000]},
                               {"role": "user", "content": "That was not valid JSON. Reply with the JSON object only."}]
                continue
            log.ok = True
            return result, log
        errors.append(f"{name}: {log.error}")
    raise LLMUnavailable("No LLM provider answered: " + ("; ".join(errors) or "no provider configured"))
