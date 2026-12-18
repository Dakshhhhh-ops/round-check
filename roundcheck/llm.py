"""Free-model JSON chat over OpenAI-compatible endpoints.

Chain: Groq -> Gemini -> OpenRouter (2-3 :free models, in order) -> Ollama (local). Providers without a key are
skipped; outside local-only mode Ollama is skipped when a 1 s probe of /api/version fails. A 429/5xx moves on to the
next entry, and the successful entry's `error` field records what it fell back from.
Every attempt is appended to CALL_LOG. Keys are never logged.
Cache: OFF by default, because cached answers are document text on disk. Opt in with use_cache=True or
ROUNDCHECK_CACHE=1 (the eval scripts' --cache flag). Entries live in ROUNDCHECK_CACHE_DIR (default
<tmp>/roundcheck-llm-cache); a hit is logged as provider "cache" with 0 tokens. ROUNDCHECK_NO_CACHE=1 always wins.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import time

import requests

from .types import CallLog

GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_SMALL = "openai/gpt-oss-20b"  # Groq counts the free limits per model, so this one still answers when the first is used up
GEMINI_MODEL = "gemini-2.5-flash-lite"
# Tried in order on 429/5xx. All three had prompt/completion/request pricing 0 on GET
# https://openrouter.ai/api/v1/models on 15 Dec 2026; the first two answered a test call that day,
# gemma was rate-limited upstream (429).
OPENROUTER_MODELS = ["nvidia/nemotron-3.5-super-vl:free", "google/gemma-4-31b-it:free"]  # meta/muse-ember-1.1:free removed 18 Dec: 404 on every call
OPENROUTER_MODEL = OPENROUTER_MODELS[0]  # kept for callers that print one model name
OLLAMA_MODEL = os.environ.get("ROUNDCHECK_OLLAMA_MODEL", "qwen3:4b")
# not "localhost": on Windows ::1 is tried first and hung on the dev laptop. /api/version, not /api/tags:
# measured 15 Dec 2026, /api/version answered in 0.005 s, /api/tags in 0.9-5 s (it lists models from disk).
OLLAMA_PROBE_URL = "http://127.0.0.1:11434/api/version"

# (name, base_url, model, env var for the key; None = no key needed)
PROVIDERS = [
    ("groq", "https://api.groq.com/openai/v1", GROQ_MODEL, "GROQ_API_KEY"),
    ("groq", "https://api.groq.com/openai/v1", GROQ_SMALL, "GROQ_API_KEY"),
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai", GEMINI_MODEL, "GEMINI_API_KEY"),
    *[("openrouter", "https://openrouter.ai/api/v1", m, "OPENROUTER_API_KEY") for m in OPENROUTER_MODELS],
    ("ollama", "http://127.0.0.1:11434/v1", OLLAMA_MODEL, None),
]
TIMEOUT = {"groq": 30, "gemini": 45, "openrouter": 60, "ollama": 240}  # seconds; "ollama" = local-only value
OLLAMA_FALLBACK_TIMEOUT = 60  # Ollama as the last hosted fallback: fail fast instead of hanging the app
DEFAULT_TIMEOUT = 60
MAX_RETRY_AFTER = 10  # wait once on a 429 if the provider asks for at most this many seconds, else fall through
MAX_INPUT_CHARS = 40_000  # hard cap on the user prompt: free tiers have small context and token-per-minute limits

CALL_LOG: list[CallLog] = []


class LLMUnavailable(RuntimeError):
    """Every provider failed or none was configured."""


def _key(name: str, env: str, api_keys: dict | None) -> str | None:
    api_keys = api_keys or {}
    return api_keys.get(name) or api_keys.get(env) or os.environ.get(env) or None


def ollama_timeout(local_only: bool) -> int:
    """240 s (or ROUNDCHECK_OLLAMA_TIMEOUT) when the founder chose local-only; 60 s as a fallback behind hosted."""
    if not local_only:
        return OLLAMA_FALLBACK_TIMEOUT
    try:
        return int(os.environ.get("ROUNDCHECK_OLLAMA_TIMEOUT") or TIMEOUT["ollama"])
    except ValueError:
        return TIMEOUT["ollama"]


def ollama_up() -> bool:
    """1 s probe so a hosted user without Ollama never waits on a dead localhost port."""
    try:
        return requests.get(OLLAMA_PROBE_URL, timeout=1).status_code == 200
    except requests.RequestException:
        return False


def provider_chain_label() -> str:
    return " -> ".join(f"{n}:{m}" for n, _, m, _ in PROVIDERS)


def _short_reason(name: str, err: str) -> str:
    m = re.search(r"HTTP (\d{3})", err)
    return f"{name} {m.group(1)}" if m else f"{name} {'timeout' if 'timed out' in err.lower() else 'error'}"


def _parse_json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        data = json.loads(text)
    except ValueError:  # "Here is the JSON: {...}": keep the outermost object, else the repair retry asks again
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise
        data = json.loads(text[a:b + 1])
    if not isinstance(data, dict):
        raise ValueError("reply is JSON but not an object")
    return data


def cache_dir() -> str:
    return os.environ.get("ROUNDCHECK_CACHE_DIR") or os.path.join(tempfile.gettempdir(), "roundcheck-llm-cache")


def _cache_path(system: str, user: str, schema_hint: str, purpose: str) -> str:
    raw = json.dumps([system, user, schema_hint, purpose], ensure_ascii=False)
    return os.path.join(cache_dir(), hashlib.sha256(raw.encode("utf-8")).hexdigest() + ".json")


def _cache_read(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as f:
            entry = json.load(f)
        return entry if isinstance(entry.get("result"), dict) else None
    except (OSError, ValueError, AttributeError):  # missing or corrupt entry = a miss
        return None


def _cache_write(path: str, entry: dict) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"  # threads of one process must not share a tmp file
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        os.replace(tmp, path)  # atomic: a reader never sees half a file
    except OSError:
        pass  # read-only disk: the answer is still returned, only the next run pays again


def _retry_after(r) -> float | None:
    try:
        wait = float(r.headers.get("Retry-After"))
    except (TypeError, ValueError):  # absent or an HTTP date
        return None
    return wait if 0 <= wait <= MAX_RETRY_AFTER else None


def _post(base, model, key, messages, timeout):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = {"model": model, "messages": messages, "temperature": 0,
            "response_format": {"type": "json_object"}}
    for attempt in range(2):
        r = requests.post(f"{base}/chat/completions", headers=headers, json=body, timeout=timeout)
        wait = _retry_after(r) if r.status_code == 429 and attempt == 0 else None
        if wait is None:
            break
        time.sleep(wait)
    if r.status_code >= 400:  # 429, 5xx, auth errors: all fall through to the next provider
        raise requests.HTTPError(f"HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    usage = data.get("usage") or {}
    return data["choices"][0]["message"].get("content") or "", usage


def chat_json(system: str, user: str, schema_hint: str, purpose: str,
              api_keys: dict | None = None, local_only: bool = False,
              use_cache: bool | None = None, call_log: list | None = None) -> tuple[dict, CallLog]:
    """Return (parsed JSON object, CallLog of the successful call). Raises LLMUnavailable.

    `user` is cut to MAX_INPUT_CHARS; callers that care (extract.py) warn before sending.
    call_log: where attempts are appended (pass one list per user session); default the module CALL_LOG.
    use_cache: None = ROUNDCHECK_CACHE=1 decides (off by default).
    """
    call_log = CALL_LOG if call_log is None else call_log
    user = user[:MAX_INPUT_CHARS]
    if use_cache is None:
        use_cache = os.environ.get("ROUNDCHECK_CACHE") == "1"
    use_cache = use_cache and os.environ.get("ROUNDCHECK_NO_CACHE") != "1"
    path = _cache_path(system, user, schema_hint, purpose)
    if use_cache and (entry := _cache_read(path)):
        log = CallLog(provider="cache", model=str(entry.get("model", "")), purpose=purpose,
                      prompt_tokens=0, completion_tokens=0, ok=True)
        call_log.append(log)
        return entry["result"], log
    messages = [
        {"role": "system", "content": f"{system}\nReply with one JSON object only, matching:\n{schema_hint}"},
        {"role": "user", "content": user},
    ]
    errors, fell_from, dead = [], [], set()
    for name, base, model, env in PROVIDERS:
        if (local_only and name != "ollama") or name in dead:
            continue
        key = _key(name, env, api_keys) if env else None
        if env and not key:
            continue
        if name == "ollama" and not local_only and not ollama_up():
            log = CallLog(provider=name, model=model, purpose=purpose, prompt_tokens=0, completion_tokens=0,
                          ok=False, error=f"skipped: no connection to {OLLAMA_PROBE_URL} (1 s probe)")
            call_log.append(log)
            errors.append(f"{name}: {log.error}")
            continue
        timeout = ollama_timeout(local_only) if name == "ollama" else TIMEOUT.get(name, DEFAULT_TIMEOUT)
        msgs = list(messages)
        if name == "ollama":  # qwen3 soft switch: skip the slow thinking phase
            msgs[-1] = {"role": "user", "content": user + "\n/no_think"}
        for attempt in range(2):  # second attempt = one JSON-repair retry
            log = CallLog(provider=name, model=model, purpose=purpose, prompt_tokens=0,
                          completion_tokens=0, ok=False)
            call_log.append(log)
            try:
                content, usage = _post(base, model, key, msgs, timeout)
            except (requests.RequestException, KeyError, IndexError, ValueError) as e:
                msg = str(e).replace(key, "***") if key else str(e)
                log.error = re.sub(r"\borg[_-]\w+", "org_***", msg)[:300]  # bodies may echo the key or the account id
                if re.search(r"HTTP 40[13]", log.error):  # bad key: the provider's other models fail the same way
                    dead.add(name)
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
            if fell_from:  # shown in the app's call log so the founder sees why a slower/other model answered
                log.error = f"fell back after {', '.join(fell_from)}"
            if use_cache:
                _cache_write(path, {"provider": name, "model": model, "purpose": purpose, "result": result})
            return result, log
        errors.append(f"{name}: {log.error}")
        fell_from.append(_short_reason(f"{name}:{model}", log.error))
    raise LLMUnavailable("No LLM provider answered: " + ("; ".join(errors) or "no provider configured"))
