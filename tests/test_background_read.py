"""AI reads run in the background: the founder keeps working, can stop waiting, and never waits past the limit.
The fake LLM answers only when the test opens `gate`; no test here touches the network."""
import threading
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from roundcheck import extract, llm, whatif  # noqa: E402
from roundcheck.types import CallLog  # noqa: E402
from test_api import AI_KEYS, api, client, confirm_body, err  # noqa: E402
from web.backend import flow  # noqa: E402

GUESS = {"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7.5e6, "runway_months": 18}
AI_TERM = {"key": "investment_amount", "value": 2000000, "page": 1,
           "quote": "Amount Raised: The Investors will invest EUR 2,000,000 in aggregate."}


class FakeLLM:
    def __init__(self):
        self.gate, self.lock, self.started, self.error = threading.Event(), threading.Lock(), [], None

    def __call__(self, system="", user="", schema_hint="", purpose="", call_log=None, **kw):
        log = CallLog("groq", "fake", purpose, 0, 0, False)
        call_log.append(log)
        with self.lock:
            self.started.append(purpose)
        self.gate.wait(20)
        if self.error:
            raise self.error
        log.ok = True
        if purpose == "whatif_plan":
            return {"scenarios": [{"name": "Cap", "changes": [{"key": "participation_cap_multiple", "value": 2,
                                                              "from_question": "capped at 2x"}]}]}, log
        return {"terms": [AI_TERM], "claims": []}, log


@pytest.fixture
def ai(monkeypatch):
    fake = FakeLLM()
    for k in AI_KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setattr(extract, "chat_json", fake)
    monkeypatch.setattr(whatif, "chat_json", fake)
    yield fake
    fake.gate.set()  # let the workers end


def until(fn, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if out := fn():
            return out
        time.sleep(0.02)
    raise AssertionError("timed out")


def start() -> str:
    sid = client.post("/api/sessions").json()["session_id"]
    assert api("POST", sid, "/sample").status_code == 200
    return sid


def ready(sid, path):
    def get():
        r = api("GET", sid, path).json()
        return r if r["status"] == "ready" else None
    return until(get)


def sources(view):
    return {d["doc"]: {t["source"] for g in d["groups"] for t in g["terms"]} for d in view["documents"]}


def to_report(sid):
    view = ready(sid, "/terms")
    assert api("POST", sid, "/terms/confirm", json=confirm_body(view)).status_code == 200
    assert api("POST", sid, "/reveal").status_code == 200


def test_guesses_stay_usable_while_every_document_is_read(ai):
    t0 = time.time()
    sid = start()
    until(lambda: len(ai.started) == 3)  # term sheet, SAFE and deck at the same time
    assert api("GET", sid, "/guesses").status_code == 200
    ai.gate.set()
    until(lambda: all(r.done.is_set() for r in client.app.state.store.get(sid).reads.values()))
    # read, but nothing about it is shown before the guesses are locked
    err(api("GET", sid, "/terms"), 409, "step_locked")
    err(api("POST", sid, "/read-without-ai", json={"what": "terms"}), 409, "step_locked")
    assert api("GET", sid, "").json()["ai_usage"]["calls"] == 0
    assert api("POST", sid, "/guesses", json=GUESS).status_code == 201
    view = api("GET", sid, "/terms").json()
    assert view["status"] == "ready" and "llm" in sources(view)["term"]
    assert time.time() - t0 < 10


def test_terms_report_progress_and_the_founder_can_read_without_ai(ai, monkeypatch):
    sid = start()
    api("POST", sid, "/guesses", json=GUESS)
    r = api("GET", sid, "/terms").json()
    assert r == {"status": "reading", "what": ["term sheet", "existing SAFE"], "elapsed_seconds": 0, "can_skip": False,
                 "limit_seconds": 45}
    err(api("POST", sid, "/terms/confirm", json={"documents": {}}), 409, "still_reading")
    monkeypatch.setattr(flow, "SKIP_AFTER", 0)
    assert api("GET", sid, "/terms").json()["can_skip"] is True
    assert api("POST", sid, "/read-without-ai", json={"what": "terms"}).status_code == 204
    view = api("GET", sid, "/terms").json()
    assert view["status"] == "ready" and sources(view) == {"term": {"regex"}, "safe": {"regex"}}
    notes = api("GET", sid, "").json()["notices"]
    assert any("term sheet was skipped, as you asked, so Round Check used pattern matching only" in n for n in notes)
    # the late answer changes nothing, and the stopped workers make no follow-up call
    ai.gate.set()
    time.sleep(0.2)
    assert sources(api("GET", sid, "/terms").json())["term"] == {"regex"} and "follow-up" not in ai.started


def test_a_finished_document_keeps_its_ai_answer_when_the_founder_stops_waiting(ai):
    sid = start()
    s = client.app.state.store.get(sid)
    api("POST", sid, "/guesses", json=GUESS)
    until(lambda: len(ai.started) == 3)
    slow = s.reads["safe"]
    ai.gate.set()
    until(lambda: s.reads["term"].done.is_set() and slow.done.is_set())
    slow.done.clear()  # as if only the SAFE were still being read
    api("POST", sid, "/read-without-ai", json={"what": "terms"})
    src = sources(api("GET", sid, "/terms").json())
    assert "llm" in src["term"] and src["safe"] == {"regex"}


def test_hard_limit_falls_back_by_itself(ai, monkeypatch):
    sid = start()
    api("POST", sid, "/guesses", json=GUESS)
    assert api("GET", sid, "/terms").json()["status"] == "reading"
    monkeypatch.setattr(flow, "READ_LIMIT", 0)
    view = api("GET", sid, "/terms").json()
    assert view["status"] == "ready" and sources(view)["term"] == {"regex"}
    s = api("GET", sid, "").json()
    assert any("took longer than" in n and "pattern matching only" in n for n in s["notices"])
    assert s["ai_usage"]["calls"] == 2 and s["ai_usage"]["providers"] == ["none"]


def test_start_over_and_mode_change_discard_a_running_read(ai):
    sid = start()
    s = client.app.state.store.get(sid)
    until(lambda: len(ai.started) == 3)
    old = dict(s.reads)
    assert api("PUT", sid, "/settings", json={"mode": "hosted"}).status_code == 200
    assert s.reads == old  # nothing changed: the read goes on
    assert api("PUT", sid, "/settings", json={"mode": "no_llm"}).status_code == 200
    assert s.reads == {} and all(r.calls.stopped for r in old.values())
    api("POST", sid, "/guesses", json=GUESS)
    ai.gate.set()
    until(lambda: all(r.done.is_set() for r in old.values()))
    assert sources(api("GET", sid, "/terms").json())["term"] == {"regex"}
    assert api("GET", sid, "").json()["ai_usage"]["calls"] == 0 and "follow-up" not in ai.started
    # back to AI: the deck, not taken over yet, is read again
    api("PUT", sid, "/settings", json={"mode": "hosted"})
    assert set(s.reads) == {"deck"}

    ai.gate.clear()
    sid2 = start()
    reads = list(client.app.state.store.get(sid2).reads.values())
    assert client.delete(f"/api/sessions/{sid2}").status_code == 204
    assert len(reads) == 3 and all(r.calls.stopped for r in reads)


def test_a_read_error_falls_back(ai):
    ai.error = RuntimeError("boom")
    ai.gate.set()
    sid = start()
    api("POST", sid, "/guesses", json=GUESS)
    assert sources(ready(sid, "/terms"))["term"] == {"regex"}
    assert any("failed (RuntimeError); Round Check switched to pattern matching" in n
               for n in api("GET", sid, "").json()["notices"])


def test_report_waits_for_the_deck_with_a_way_out(ai):
    sid = start()
    s = client.app.state.store.get(sid)
    api("POST", sid, "/guesses", json=GUESS)
    api("POST", sid, "/read-without-ai", json={"what": "terms"})
    to_report(sid)
    r = api("GET", sid, "/report").json()
    assert r["status"] == "reading" and r["what"] == ["deck"] and "report_reached" not in s.events
    err(api("GET", sid, "/report/log.json"), 409, "still_reading")
    err(api("GET", sid, "/conflicts"), 409, "still_reading")
    assert api("GET", sid, "/clauses").status_code == 200  # does not need the deck
    assert api("POST", sid, "/read-without-ai", json={"what": "deck"}).status_code == 204
    rep = api("GET", sid, "/report").json()
    assert rep["status"] == "ready" and rep["summary"]["conflicts"] == 5 and "report_reached" in s.events


def test_whatif_plan_waits_in_the_background_too(ai):
    sid = start()
    api("POST", sid, "/guesses", json=GUESS)
    api("POST", sid, "/read-without-ai", json={"what": "terms"})
    to_report(sid)
    ask = {"question": "What if participation is capped at 2x?"}
    assert api("POST", sid, "/whatif/plan", json=ask).json()["status"] == "reading"
    assert api("GET", sid, "/whatif").json()["reading"]["what"] == ["question"]
    err(api("POST", sid, "/whatif/run", json={"plan_id": 1, "confirmed": True}), 409, "stale_plan")
    api("POST", sid, "/read-without-ai", json={"what": "plan"})
    st = api("GET", sid, "/whatif").json()
    assert st["reading"] is None and st["plan"]["source"] == "regex" and len(st["plan"]["scenarios"]) == 1
    assert "read by pattern matching" in st["plan"]["problems"][0]
    ai.gate.set()
    api("POST", sid, "/whatif/plan", json=ask)
    st = until(lambda: (x := api("GET", sid, "/whatif").json())["plan"] and x)
    assert st["plan"]["source"] == "llm" and st["plan"]["plan_id"] == 2


def test_no_llm_mode_starts_no_read(ai):
    sid = client.post("/api/sessions").json()["session_id"]
    api("PUT", sid, "/settings", json={"mode": "no_llm"})
    api("POST", sid, "/sample")
    assert client.app.state.store.get(sid).reads == {} and ai.started == []
    api("POST", sid, "/guesses", json=GUESS)
    view = api("GET", sid, "/terms").json()
    assert view["status"] == "ready" and sources(view)["term"] == {"regex"}
    assert api("GET", sid, "").json()["notices"] == []


def test_call_list_stops_before_the_next_provider_call(monkeypatch):
    posts, calls = [], flow.CallList()

    def post(*a):
        posts.append(a)
        calls.stopped = True  # the founder stops waiting during the first call
        raise ValueError("HTTP 429: busy")
    monkeypatch.setattr(llm, "_post", post)
    with pytest.raises(flow.Stopped):
        llm.chat_json("s", "u", "{}", "p", api_keys={"groq": "a", "gemini": "b"}, call_log=calls)
    assert len(posts) == 1


def test_only_the_sample_reuses_ai_answers(ai, monkeypatch):
    seen = []
    monkeypatch.setattr(flow, "Read", lambda what, fn, **kw: seen.append((what, kw.get("use_cache"))) or REAL_READ(what, fn, **kw))
    start()
    assert seen and all(c is True for _, c in seen)
    seen.clear()
    files = {k: (n, (flow.SAMPLE / n).read_bytes()) for k, n in
             (("term", "term_sheet.pdf"), ("model", "model.xlsx"), ("cap", "cap_table.csv"), ("deck", "deck.pdf"))}
    sid = client.post("/api/sessions").json()["session_id"]
    r = api("POST", sid, "/files", files=files)
    assert r.status_code == 200, r.text
    assert seen and all(c is None for _, c in seen)  # a founder's own documents are never written to disk


REAL_READ = flow.Read
