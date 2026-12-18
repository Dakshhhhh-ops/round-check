"""Save and finish later: the file brings a founder back to the same place, and a bad file changes nothing."""
import json
import time
from dataclasses import replace

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from test_api import ROOT, SAMPLE, _keyless, api, client, confirm_body, err, new_session, reasons, through_terms  # noqa: E402,F401
from test_background_read import GUESS, ai, start, until  # noqa: E402,F401
from web.backend import saved, schemas  # noqa: E402

OLD = "2026-01-02T03:04:05+00:00"


def save(sid) -> dict:
    r = api("GET", sid, "/save")
    assert r.status_code == 200, r.text
    assert "attachment" in r.headers["content-disposition"] and sid not in r.text
    return r.json()


def send(data, sid=None):
    data = data if isinstance(data, bytes) else json.dumps(data).encode()
    return api("POST", sid or new_session(), "/resume", files={"file": ("round-check-saved.json", data)})


def resume(data) -> str:
    r = send(data)
    assert r.status_code == 200, r.text
    return r.json()["session_id"]


def aged(f: dict) -> dict:
    """The same file with old times, so a time taken during the replay would show."""
    f["guesses"]["locked_at"] = f["confirmed"]["confirmed_at"] = OLD
    for n, d in enumerate(f["decisions"]):
        d["at"] = f"2026-01-02T04:00:{n:02d}+00:00"
    return f


def full_session() -> str:
    """Every kind of decision, one changed later, two what-if questions and a counter-offer."""
    sid, why = through_terms(), reasons()
    assert api("POST", sid, "/reveal").status_code == 200

    def post(path, **body):
        r = api("POST", sid, path, json=body)
        assert r.status_code in (200, 201), r.text
        return r.json()

    def ask(question):
        plan = post("/whatif/plan", question=question)
        return post("/whatif/run", plan_id=plan["plan_id"], confirmed=True)["rows"][0]["name"]

    post("/conflicts/decide", subject="Cash", choice="deck_right", reason=next(why), model_cell_to_fix="Summary!C7")
    post("/clauses/decide", subject="Participation", choice="accept", reason=next(why))
    first = ask("participation capped at 2x")
    post("/whatif/decide", subject=first, choice="propose", reason=next(why))
    post("/clauses/decide", subject="Participation", choice="negotiate", reason="")
    offer = api("GET", sid, "/whatif/sensitivity").json()["rows"][0]["subject"]
    post("/whatif/decide", subject=offer, choice="keep_in_mind", reason="")
    plan = post("/whatif/plan", question="My goal is at least 7.5M at a 20M sale, without changing the pool")
    goal = post("/whatif/run", plan_id=plan["plan_id"], confirmed=True)
    post("/whatif/decide", subject=goal["rows"][0]["name"], choice="propose", reason=next(why))
    ask("pool 8%")
    post("/sign", answer="no")
    post("/feedback", manual_minutes_estimate=90, changed_a_decision="yes", would_pay_eur_per_round=None, role="founder",
         comment="")
    return sid


def comparable(sid):
    rep, log = api("GET", sid, "/report").json(), api("GET", sid, "/report/log.json").json()
    rep.pop("measured"), log.pop("measured"), log.pop("exported_at")
    rep["negotiate_markdown"] = [x for x in rep["negotiate_markdown"].splitlines() if not x.startswith("Generated ")]
    whatif = api("GET", sid, "/whatif").json()
    for p in filter(None, [whatif["plan"]]):
        p.pop("plan_id")  # counts every question asked; only the ones that still matter are in the file
    return {"report": rep, "log": log, "whatif": whatif, "offers": api("GET", sid, "/whatif/sensitivity").json()}


def test_files_only_and_locked_guesses_come_back():
    sid = new_session()
    err(api("GET", sid, "/save"), 409, "step_locked")
    api("POST", sid, "/sample")
    back = resume(save(sid))
    a, b = api("GET", sid, "").json(), api("GET", back, "").json()
    assert b["unlocked_step"] == 1 and {**a, "session_id": 0} == {**b, "session_id": 0}

    api("POST", sid, "/guesses", json=GUESS)
    f = save(sid)
    f["guesses"]["locked_at"] = OLD
    back = resume(f)
    assert api("GET", back, "/guesses").json()["locked"]["locked_at"] == OLD
    err(api("POST", back, "/guesses", json=GUESS), 409, "already_locked")
    err(api("POST", back, "/reveal"), 409, "step_locked")
    assert api("GET", back, "/terms").json() == api("GET", sid, "/terms").json()


def test_confirmed_terms_come_back_and_can_be_reopened():
    sid = through_terms()
    f = save(sid)
    f["confirmed"]["confirmed_at"] = OLD
    back = resume(f)
    assert api("GET", back, "").json()["unlocked_step"] == 3
    assert api("GET", back, "/terms").json() == api("GET", sid, "/terms").json()
    log = client.app.state.store.get(back).log
    assert {t["confirmed_at"] for t in log["terms"]} == {OLD, None} and log["document_ticks"][0]["at"] == OLD
    assert api("POST", back, "/reveal").json() == api("POST", sid, "/reveal").json()
    assert api("POST", back, "/terms/reopen").json()["confirmed"] is False


def test_report_is_the_same_after_resuming_and_is_not_a_timed_run(tmp_path, monkeypatch):
    sid = full_session()
    f = save(sid)
    assert len(f["decisions"]) == 6 and len(f["whatif"]) == 3
    back = resume(f)
    assert comparable(back) == comparable(sid)
    assert save(resume(save(back)))["decisions"] == f["decisions"]  # saving again loses nothing

    old = api("GET", resume(aged(f)), "/report/log.json").json()
    assert old["guesses"]["locked_at"] == OLD
    assert [d["at"] for d in old["decisions"]] == [d["at"] for d in f["decisions"]]
    assert old["decisions"][1]["superseded_at"] == f["decisions"][3]["at"]

    assert api("GET", sid, "/report").json()["measured"]["resumed"] is False
    m = api("GET", back, "/report").json()["measured"]
    assert m["resumed"] is True and m["founder_minutes"] is None and m["started_at"] is None
    assert all(x["minutes"] is None for x in m["steps"]) and "not a timed run" in m["note"]
    monkeypatch.syspath_prepend(str(ROOT / "study"))
    import summarise
    for name, s in (("a", sid), ("b", back)):
        (tmp_path / f"{name}.json").write_bytes(api("GET", s, "/report/log.json").content)
    rows, md = summarise.summarise_logs(tmp_path)
    assert rows[0]["minutes"] is not None and rows[1]["minutes"] is None and rows[1]["actions"] is None
    assert "resumed, not timed" in md


def test_typed_cash_burn_and_safe_cap_are_saved():
    sid = new_session()
    files = {k: (n, (SAMPLE / n).read_bytes()) for k, n in (("term", "term_sheet.pdf"), ("model", "model.xlsx"))}
    files["cap"] = ("cap.csv", b"name,cls,shares,invested\nFounder A,common,900,0\nAngel 1,safe,0,250000\n")
    assert api("POST", sid, "/files", files=files).status_code == 200
    s = client.app.state.store.get(sid)
    s.docs["facts"] = [x for x in s.docs["facts"] if x.metric not in ("cash", "monthly_burn")]
    api("POST", sid, "/guesses", json=GUESS)
    api("POST", sid, "/terms/confirm", json=confirm_body(api("GET", sid, "/terms").json()))
    typed = {"safe_caps": {"Angel 1": 6e6}, "cash": 1e6, "monthly_burn": 1e5}
    assert api("POST", sid, "/reveal", json=typed).status_code == 200
    f = save(sid)
    sent = {k: v for k, v in f["reveals"][0].items() if k not in ("after", "at")}
    assert sent == {**typed, "cash_cell": None, "monthly_burn_cell": None}
    assert set(sent) == set(schemas.RevealRequest.model_fields)  # a new reveal input must be saved and replayed
    assert comparable(resume(f)) == comparable(sid)


@pytest.mark.parametrize("reopen", [False, True])
def test_a_model_value_picked_after_a_decision_is_replayed_in_order(reopen):
    sid = through_terms()
    s = client.app.state.store.get(sid)
    s.docs["facts"] = [replace(x, candidates=[
        {"value": v, "cell": c, "sheet": "Summary", "label": "Cash", "column": col, "currency": "EUR"}
        for v, c, col in ((x.value, x.cell, "Jan"), (9e5, "Summary!C2", "Feb"))]) if x.metric == "cash" else x
        for x in s.docs["facts"]]
    cell = next(x.cell for x in s.docs["facts"] if x.metric == "cash")
    assert api("POST", sid, "/reveal", json={"cash_cell": cell}).status_code == 200
    assert api("POST", sid, "/conflicts/decide", json={"subject": "Cash", "choice": "model_right"}).status_code == 201
    assert api("POST", sid, "/reveal", json={"cash_cell": "Summary!C2"}).status_code == 200  # replaces that decision
    if reopen:
        api("POST", sid, "/terms/reopen")
        api("POST", sid, "/terms/confirm", json=confirm_body(api("GET", sid, "/terms").json()))
        api("POST", sid, "/reveal")
    other = resume(save(sid))
    assert comparable(other) == comparable(sid)
    log = api("GET", other, "/report/log.json").json()
    assert [v["cell"] for v in log["model_values"]] == ["Summary!C2"]
    assert reopen or "superseded_at" in log["decisions"][0]
    assert save(other)["reveals"] == save(sid)["reveals"]


def test_no_key_in_the_file(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "env-secret-key")
    sid = client.post("/api/sessions").json()["session_id"]
    api("PUT", sid, "/settings", json={"mode": "no_llm", "keys": {"groq": "typed-secret-key"}})
    api("POST", sid, "/sample")
    text = api("GET", sid, "/save").text
    assert "secret-key" not in text and sid not in text
    other = client.post("/api/sessions").json()["session_id"]
    assert send(text.encode(), other).json()["settings"]["mode"] == "no_llm"  # AI was off: resuming never turns it on


def test_resume_asks_ai_for_nothing_it_already_answered(ai):  # noqa: F811
    sid = start()
    ai.gate.set()
    until(lambda: all(r.done.is_set() for r in client.app.state.store.get(sid).reads.values()))
    f, asked = save(sid), len(ai.started)
    assert any(t["source"] == "llm" for t in f["terms"]) and f["claims"] is not None and len(f["ai_calls"]) == asked
    api("POST", sid, "/guesses", json=GUESS)
    r = send(f, client.post("/api/sessions").json()["session_id"])
    back = r.json()["session_id"]
    assert r.json()["settings"]["mode"] == "hosted" and r.json()["ai_usage"]["calls"] == asked
    api("POST", back, "/guesses", json=GUESS)
    assert api("GET", back, "/terms").json() == api("GET", sid, "/terms").json()
    time.sleep(0.2)
    assert len(ai.started) == asked


@pytest.fixture
def good(_keyless):  # noqa: F811
    return save(full_session())


def edit(path, value):
    def change(f):
        *head, last = path
        for k in head:
            f = f[k]
        f[last] = value
    return change


@pytest.mark.parametrize("change,needle", [
    (edit(["version"], 2), "different version"),
    (edit(["format"], "other"), "was not made by"),
    (edit(["docs", "term_pages"], []), "damaged"),
    (edit(["extra"], 1), "damaged"),
    (edit(["guesses", "holder"], "Founder Z"), "Founder Z is not a common holder"),
    (edit(["guesses", "dilution_pts"], 400), "damaged"),
    (edit(["guesses"], None), "Lock your guesses first"),
    (edit(["confirmed", "documents", "term", "own_ticks"], []), "terms reviewed"),
    (edit(["reveals"], []), "The maths has to run first"),
    (edit(["decisions", 0, "subject"], "Moon landing"), "There is no item called 'Moon landing'"),
    (edit(["decisions", 2, "subject"], "Counter-offer: free money"), "There is no item called"),
    (edit(["decisions", 1, "reason"], ""), "Write a reason"),
    (edit(["decisions", 0, "at"], "yesterday"), "damaged"),
    (edit(["whatif", 0, "plan", "scenarios", 0, "changes", 0, "value"], 99), "what-if"),
    (edit(["whatif", 0, "after"], 400), "what-if"),
    (edit(["docs", "cap", 0, "shares"], -5), "cap table"),
    (edit(["docs", "cap", 0, "shares"], float("nan")), "damaged"),
    (edit(["terms", 0, "value"], {"a": 1}), "cannot read"),
    (edit(["docs", "files"], {"term": "x"}), "does not match"),
])
def test_a_tampered_file_is_refused_and_the_session_stays_usable(good, change, needle):
    f = json.loads(json.dumps(good))
    change(f)
    sid = new_session()
    assert needle in err(send(f, sid), 400, "bad_file")["message"]
    s = api("GET", sid, "").json()
    assert s["files"] is None and s["unlocked_step"] == 0 and s["notices"] == []
    assert api("POST", sid, "/sample").status_code == 200


@pytest.mark.parametrize("data", [b"", b"{", b"[]", b"\xff\xfe\x00", b"[" * 200_000, b'{"format": 1e999}'],
                         ids=["empty", "cut off", "a list", "not text", "deep", "too big a number"])
def test_broken_json_is_refused(data):
    err(send(data), 400, "bad_file")


def test_oversized_file_and_a_session_with_files(good, monkeypatch):
    err(send(b" " * (saved.MAX_BYTES + 1)), 400, "file_too_large")
    sid = new_session()
    api("POST", sid, "/sample")
    err(send(good, sid), 409, "already_locked")
    monkeypatch.setattr(saved, "MAX_BYTES", 100)
    err(api("GET", sid, "/save"), 422, "validation")


def test_a_field_missing_from_an_older_file_gets_its_default(good):
    f = json.loads(json.dumps(good))
    for h in f["docs"]["cap"]:
        del h["participation_cap_multiple"]
    resume(f)
