import os

import pytest
import requests

from roundcheck import llm


class Resp:
    def __init__(self, status, content="", usage=None, headers=None):
        self.status_code, self.text, self.headers = status, content, headers or {}
        self._json = {"choices": [{"message": {"content": content}}], "usage": usage or {}}

    def json(self):
        return self._json


@pytest.fixture
def keys(monkeypatch, tmp_path):
    monkeypatch.setenv("ROUNDCHECK_CACHE_DIR", str(tmp_path / "cache"))  # never read a real run's cache
    monkeypatch.delenv("ROUNDCHECK_NO_CACHE", raising=False)
    for env in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(env, raising=False)
    monkeypatch.delenv("ROUNDCHECK_CACHE", raising=False)
    monkeypatch.setattr(llm, "ollama_up", lambda: True)  # never probe a real localhost in tests
    llm.CALL_LOG.clear()
    return {"groq": "k1", "gemini": "k2", "openrouter": "k3"}


def fake_post(replies):
    calls = []

    def post(url, headers, json, timeout):
        calls.append(url)
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return post, calls


def test_falls_back_on_429_then_repairs_bad_json(monkeypatch, keys):
    post, calls = fake_post([
        Resp(429, "rate limited"), Resp(429, "rate limited"),        # groq, its two models
        Resp(200, "not json {", {"prompt_tokens": 5}),               # gemini, bad JSON
        Resp(200, "still not json"),                                 # gemini repair retry
        Resp(200, '{"ok": true}', {"prompt_tokens": 7, "completion_tokens": 3}),  # openrouter
    ])
    monkeypatch.setattr(llm.requests, "post", post)
    data, log = llm.chat_json("sys", "user", "{}", "test", api_keys=keys)
    assert data == {"ok": True}
    assert (log.provider, log.prompt_tokens, log.completion_tokens, log.ok) == ("openrouter", 7, 3, True)
    assert [c.provider for c in llm.CALL_LOG] == ["groq", "groq", "gemini", "gemini", "openrouter"]
    assert "429" in llm.CALL_LOG[0].error and "invalid JSON" in llm.CALL_LOG[2].error
    assert not any(k in c.error for c in llm.CALL_LOG for k in keys.values())


def test_repair_retry_succeeds_and_think_is_stripped(monkeypatch, keys):
    post, _ = fake_post([Resp(200, "oops"), Resp(200, '<think>x</think>```json\n{"a": 1}\n```')])
    monkeypatch.setattr(llm.requests, "post", post)
    data, log = llm.chat_json("s", "u", "{}", "t", api_keys=keys)
    assert data == {"a": 1} and log.provider == "groq"


def test_skips_missing_keys_and_local_only(monkeypatch, keys):
    post, calls = fake_post([Resp(200, '{"x": 1}')])
    monkeypatch.setattr(llm.requests, "post", post)
    llm.chat_json("s", "u", "{}", "t", api_keys={"openrouter": "k3"})
    assert calls == ["https://openrouter.ai/api/v1/chat/completions"]

    post, calls = fake_post([Resp(200, '{"x": 1}')])
    monkeypatch.setattr(llm.requests, "post", post)
    llm.chat_json("s", "u", "{}", "t", api_keys=keys, local_only=True, use_cache=False)
    assert calls == ["http://127.0.0.1:11434/v1/chat/completions"]


def test_all_fail_raises(monkeypatch, keys):
    post, _ = fake_post([Resp(500), Resp(503), requests.Timeout("slow"), Resp(429), Resp(502),
                         requests.ConnectionError("down")])
    monkeypatch.setattr(llm.requests, "post", post)
    with pytest.raises(llm.LLMUnavailable):
        llm.chat_json("s", "u", "{}", "t", api_keys=keys)
    n = len(llm.OPENROUTER_MODELS)
    assert len(llm.CALL_LOG) == 4 + n and not any(c.ok for c in llm.CALL_LOG)


@pytest.mark.skipif(not os.environ.get("RUN_LIVE"), reason="live call; set RUN_LIVE=1")
def test_live_one_call():
    data, log = llm.chat_json("Return the sum.", "2+3", '{"sum": int}', "live-test")
    assert data.get("sum") == 5 and log.ok


def test_cache_hit_costs_zero_calls(monkeypatch, keys):
    post, calls = fake_post([Resp(200, '{"v": 1}', {"prompt_tokens": 9})])
    monkeypatch.setattr(llm.requests, "post", post)
    first, _ = llm.chat_json("s", "same doc", "{}", "t", api_keys=keys, use_cache=True)
    again, log = llm.chat_json("s", "same doc", "{}", "t", api_keys={}, use_cache=True)  # no keys needed for a hit
    assert first == again == {"v": 1} and len(calls) == 1
    assert (log.provider, log.model, log.prompt_tokens, log.completion_tokens, log.ok) == ("cache", llm.GROQ_MODEL, 0, 0, True)
    assert [c.provider for c in llm.CALL_LOG] == ["groq", "cache"]


def test_cache_can_be_disabled(monkeypatch, keys):
    post, calls = fake_post([Resp(200, '{"v": 1}'), Resp(200, '{"v": 2}'), Resp(200, '{"v": 3}')])
    monkeypatch.setattr(llm.requests, "post", post)
    llm.chat_json("s", "u", "{}", "t", api_keys=keys, use_cache=True)
    assert llm.chat_json("s", "u", "{}", "t", api_keys=keys, use_cache=False)[0] == {"v": 2}
    monkeypatch.setenv("ROUNDCHECK_NO_CACHE", "1")
    assert llm.chat_json("s", "u", "{}", "t", api_keys=keys, use_cache=True)[0] == {"v": 3} and len(calls) == 3


def test_corrupt_cache_entry_is_a_miss(monkeypatch, keys):
    path = llm._cache_path("s", "u", "{}", "t")
    os.makedirs(os.path.dirname(path))
    open(path, "w").write("{broken")
    post, calls = fake_post([Resp(200, '{"v": 1}')])
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.chat_json("s", "u", "{}", "t", api_keys=keys, use_cache=True)[0] == {"v": 1} and len(calls) == 1


def test_retry_after_waited_once_then_falls_through(monkeypatch, keys):
    slept = []
    monkeypatch.setattr(llm.time, "sleep", slept.append)
    post, calls = fake_post([
        Resp(429, "slow down", headers={"Retry-After": "2"}), Resp(429, "still", headers={"Retry-After": "2"}),  # groq
        Resp(429, "small model too"),                       # groq, the smaller model
        Resp(429, "later", headers={"Retry-After": "60"}),  # gemini: too long, no wait
        Resp(200, '{"ok": 1}'),                             # openrouter
    ])
    monkeypatch.setattr(llm.requests, "post", post)
    data, log = llm.chat_json("s", "u", "{}", "t", api_keys=keys, use_cache=False)
    assert slept == [2.0] and len(calls) == 5 and log.provider == "openrouter"


def test_retry_after_success(monkeypatch, keys):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    post, calls = fake_post([Resp(429, "", headers={"Retry-After": "1"}), Resp(200, '{"ok": 1}')])
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.chat_json("s", "u", "{}", "t", api_keys=keys)[1].provider == "groq" and len(calls) == 2


def test_per_session_call_log_and_key_masked(monkeypatch, keys):
    post, _ = fake_post([Resp(401, "bad key k1 given in organization `org_01abcDEF`"), Resp(200, '{"a": 1}')])
    monkeypatch.setattr(llm.requests, "post", post)
    mine = []
    llm.chat_json("s", "u", "{}", "t", api_keys=keys, call_log=mine)
    assert llm.CALL_LOG == [] and [c.provider for c in mine] == ["groq", "gemini"]
    assert "k1" not in mine[0].error and "***" in mine[0].error
    assert "01abc" not in mine[0].error  # the call log is shown to every visitor


def test_input_is_capped(monkeypatch, keys):
    sent = []
    monkeypatch.setattr(llm.requests, "post", lambda url, headers, json, timeout: sent.append(json) or Resp(200, "{}"))
    llm.chat_json("s", "x" * (llm.MAX_INPUT_CHARS + 500), "{}", "t", api_keys=keys)
    assert len(sent[0]["messages"][-1]["content"]) == llm.MAX_INPUT_CHARS


# ---------- cache off by default, OpenRouter list, Ollama probe and timeouts, fallback reason ----------

def test_default_call_writes_no_cache_file(monkeypatch, keys, tmp_path):
    monkeypatch.setattr(llm, "_post", lambda *a: ('{"v": 1}', {}))
    llm.chat_json("s", "secret term sheet text", "{}", "t", api_keys=keys)
    assert not (tmp_path / "cache").exists() or not any((tmp_path / "cache").iterdir())
    monkeypatch.setenv("ROUNDCHECK_CACHE", "1")  # explicit opt-in still works
    llm.chat_json("s", "secret term sheet text", "{}", "t", api_keys=keys)
    assert len(list((tmp_path / "cache").iterdir())) == 1


def test_openrouter_models_tried_in_order_and_reason_logged(monkeypatch, keys):
    seen = []

    def post(base, model, key, messages, timeout):
        seen.append(model)
        if model == llm.OPENROUTER_MODELS[0]:
            raise requests.HTTPError("HTTP 429: rate-limited upstream")
        return '{"ok": 1}', {"prompt_tokens": 3}
    monkeypatch.setattr(llm, "_post", post)
    data, log = llm.chat_json("s", "u", "{}", "t", api_keys={"openrouter": "k3"})
    assert seen == llm.OPENROUTER_MODELS[:2] and log.model == llm.OPENROUTER_MODELS[1] and log.ok
    assert "fell back after" in log.error and "429" in log.error
    assert all(m.endswith(":free") for m in llm.OPENROUTER_MODELS) and 2 <= len(llm.OPENROUTER_MODELS) <= 3


def test_bad_openrouter_key_not_retried_per_model(monkeypatch, keys):
    seen = []
    monkeypatch.setattr(llm, "_post", lambda b, m, *a: seen.append(m) or (_ for _ in ()).throw(requests.HTTPError("HTTP 401: no")))
    monkeypatch.setattr(llm, "ollama_up", lambda: False)
    with pytest.raises(llm.LLMUnavailable):
        llm.chat_json("s", "u", "{}", "t", api_keys={"openrouter": "k3"})
    assert seen == [llm.OPENROUTER_MODELS[0]]


def test_ollama_probe_skips_and_timeouts(monkeypatch, keys):
    monkeypatch.setattr(llm, "ollama_up", lambda: False)
    monkeypatch.setattr(llm, "_post", lambda *a: pytest.fail("must not call a dead Ollama"))
    with pytest.raises(llm.LLMUnavailable):
        llm.chat_json("s", "u", "{}", "t", api_keys={})
    assert llm.CALL_LOG[-1].provider == "ollama" and "connection" in llm.CALL_LOG[-1].error
    timeouts = []
    monkeypatch.setattr(llm, "_post", lambda b, m, k, msgs, t: timeouts.append(t) or ('{"a": 1}', {}))
    llm.chat_json("s", "u", "{}", "t", local_only=True)  # local-only: no probe, long timeout
    monkeypatch.setattr(llm, "ollama_up", lambda: True)
    llm.chat_json("s", "u", "{}", "t", api_keys={})        # hosted fallback: short timeout
    assert timeouts == [240, 60]
    monkeypatch.setenv("ROUNDCHECK_OLLAMA_TIMEOUT", "900")
    assert llm.ollama_timeout(True) == 900 and llm.ollama_timeout(False) == 60


def test_json_wrapped_in_prose_is_parsed_without_a_repair_call(monkeypatch, keys):
    post, calls = fake_post([Resp(200, 'Sure! Here is the JSON:\n{"terms": [{"key": "mfn"}]}\nHope this helps.')])
    monkeypatch.setattr(llm.requests, "post", post)
    data, _ = llm.chat_json("sys", "user", "{}", "test", api_keys=keys)
    assert data == {"terms": [{"key": "mfn"}]} and len(calls) == 1


def test_timeout_falls_through_with_bounded_timeout(monkeypatch, keys):
    seen = []

    def post(url, headers, json, timeout):
        seen.append(timeout)
        if len(seen) == 1:
            raise requests.Timeout("read timed out")
        return Resp(200, '{"ok": 1}')
    monkeypatch.setattr(llm.requests, "post", post)
    data, log = llm.chat_json("sys", "user", "{}", "test", api_keys=keys)
    assert data == {"ok": 1} and log.model == llm.GROQ_SMALL and "timeout" in log.error and log.error.startswith("fell back after groq")
    assert seen == [llm.TIMEOUT["groq"]] * 2


def test_call_log_is_safe_across_threads(monkeypatch, keys):
    from concurrent.futures import ThreadPoolExecutor
    monkeypatch.setattr(llm.requests, "post", lambda url, headers, json, timeout: Resp(200, '{"ok": 1}'))
    logs = [[] for _ in range(8)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda log: llm.chat_json("s", "u", "{}", "t", api_keys=keys, call_log=log), logs))
    assert all(len(log) == 1 and log[0].ok for log in logs) and llm.CALL_LOG == []
