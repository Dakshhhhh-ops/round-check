import os

import pytest
import requests

from roundcheck import llm


class Resp:
    def __init__(self, status, content="", usage=None):
        self.status_code, self.text = status, content
        self._json = {"choices": [{"message": {"content": content}}], "usage": usage or {}}

    def json(self):
        return self._json


@pytest.fixture
def keys(monkeypatch):
    for env in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(env, raising=False)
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
        Resp(429, "rate limited"),                                   # groq
        Resp(200, "not json {", {"prompt_tokens": 5}),               # gemini, bad JSON
        Resp(200, "still not json"),                                 # gemini repair retry
        Resp(200, '{"ok": true}', {"prompt_tokens": 7, "completion_tokens": 3}),  # openrouter
    ])
    monkeypatch.setattr(llm.requests, "post", post)
    data, log = llm.chat_json("sys", "user", "{}", "test", api_keys=keys)
    assert data == {"ok": True}
    assert (log.provider, log.prompt_tokens, log.completion_tokens, log.ok) == ("openrouter", 7, 3, True)
    assert [c.provider for c in llm.CALL_LOG] == ["groq", "gemini", "gemini", "openrouter"]
    assert "429" in llm.CALL_LOG[0].error and "invalid JSON" in llm.CALL_LOG[1].error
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
    llm.chat_json("s", "u", "{}", "t", api_keys=keys, local_only=True)
    assert calls == ["http://localhost:11434/v1/chat/completions"]


def test_all_fail_raises(monkeypatch, keys):
    post, _ = fake_post([Resp(500), Resp(503), requests.Timeout("slow"), requests.ConnectionError("down")])
    monkeypatch.setattr(llm.requests, "post", post)
    with pytest.raises(llm.LLMUnavailable):
        llm.chat_json("s", "u", "{}", "t", api_keys=keys)
    assert len(llm.CALL_LOG) == 4 and not any(c.ok for c in llm.CALL_LOG)


@pytest.mark.skipif(not os.environ.get("RUN_LIVE"), reason="live call; set RUN_LIVE=1")
def test_live_one_call():
    data, log = llm.chat_json("Return the sum.", "2+3", '{"sum": int}', "live-test")
    assert data.get("sum") == 5 and log.ok
