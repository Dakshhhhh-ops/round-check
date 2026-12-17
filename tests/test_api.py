"""FastAPI backend: the sample company end to end in No-LLM mode, plus the gates a founder cannot skip."""
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

pytest.importorskip("fastapi")
pytest.importorskip("httpx")  # fastapi.testclient needs it
from fastapi.testclient import TestClient  # noqa: E402

from web.backend.main import app  # noqa: E402

AI_KEYS = ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY")
G = json.loads((ROOT / "sample" / "gold.json").read_text(encoding="utf-8"))["maths"]
SAMPLE = ROOT / "sample"
client = TestClient(app)


@pytest.fixture(autouse=True)
def _keyless(monkeypatch):
    from roundcheck import llm
    for k in AI_KEYS:
        monkeypatch.delenv(k, raising=False)
    llm.CALL_LOG.clear()


def new_session() -> str:
    r = client.post("/api/sessions")
    assert r.status_code == 201
    assert r.json()["settings"]["mode"] == "no_llm"  # no key anywhere: No-LLM by default
    return r.json()["session_id"]


def api(method, sid, path, **kw):
    return client.request(method, f"/api/sessions/{sid}{path}", **kw)


def err(r, status, code):
    assert r.status_code == status, r.text
    body = r.json()["error"]
    assert body["code"] == code and body["message"]
    return body


def confirm_body(view, own_all=True):
    """What a founder ticking every group and every own-tick card sends."""
    docs = {}
    for d in view["documents"]:
        values, own = {}, []
        instrument = next(t["value"] for g in d["groups"] for t in g["terms"] if t["key"] == "instrument")
        for g in d["groups"]:
            for t in g["terms"]:
                if t["group_tick_ok"]:
                    values[t["key"]] = {"value": t["value"]}
                    continue
                na = t["safe_only"] and t["status"] == "not_found" and instrument == "priced"
                values[t["key"]] = {"value": t["value"], "not_in_document": t["value"] is None and not na}
                if own_all and not na:
                    own.append(t["key"])
        docs[d["doc"]] = {"values": values, "group_ticks": [g["name"] for g in d["groups"]], "own_ticks": own}
    return {"documents": docs}


def reasons():
    n = 0
    while True:
        n += 1
        yield f"Synthetic test reason number {n} for this item"


def through_terms(guesses=(8.0, 7.5e6, 18.0)) -> str:
    sid = new_session()
    assert api("POST", sid, "/sample").status_code == 200
    r = api("POST", sid, "/guesses", json=dict(zip(("dilution_pts", "payout_20m", "runway_months"), guesses),
                                                holder="Founder A"))
    assert r.status_code == 201, r.text
    view = api("GET", sid, "/terms").json()
    assert api("POST", sid, "/terms/confirm", json=confirm_body(view)).status_code == 200
    return sid


def test_full_sample_flow(tmp_path):
    sid = new_session()
    s = api("GET", sid, "").json()
    assert s["unlocked_step"] == 0 and s["blocked_reason"] == "Load the sample or read your files first."
    f = api("POST", sid, "/sample").json()
    assert f["term_pages"] == 3 and f["safe_pages"] == 1 and f["deck_pages"] == 8 and f["cap_holders"] == 4

    g = api("GET", sid, "/guesses").json()
    assert g["locked"] is None and g["default_holder"] == "Founder A"
    assert g["holders"][0]["ownership_pct"] == pytest.approx(45.0)
    locked = api("POST", sid, "/guesses", json={"holder": "Founder A", "dilution_pts": 8.0, "payout_20m": 7.5e6,
                                                 "runway_months": 18.0}).json()
    assert locked["example_values"] is False and locked["example_note"] is None

    view = api("GET", sid, "/terms").json()
    term = next(d for d in view["documents"] if d["doc"] == "term")
    cards = {t["key"]: t for gr in term["groups"] for t in gr["terms"]}
    assert cards["pre_money_valuation"]["group_tick_ok"] and cards["pre_money_valuation"]["page"] == 1
    assert not cards["participating"]["group_tick_ok"]  # keyword-read yes/no keeps its own tick
    r = api("POST", sid, "/terms/confirm", json=confirm_body(view))
    assert r.status_code == 200 and r.json()["confirmed"]
    err(api("GET", sid, "/report/log.json"), 409, "step_locked")

    rv = api("POST", sid, "/reveal").json()
    assert rv["instrument"] == "priced" and rv["holder"] == "Founder A"
    gaps = {x["metric"]: x for x in rv["gaps"]}
    assert gaps["dilution_pts"]["maths"] == pytest.approx(G["priced_round"]["founder_a_dilution_pp"] * 100, abs=1e-3)
    assert gaps["payout_20m"]["maths"] == pytest.approx(G["waterfall"]["founder_a_at_20m"], abs=0.01)
    assert gaps["runway_months"]["maths"] == pytest.approx(G["runway"]["with_round_months"])
    assert gaps["dilution_pts"]["main_driver"] == "the option-pool top-up"
    assert gaps["payout_20m"]["main_driver"] == "the liquidation preference and participation"
    assert gaps["runway_months"]["main_driver"] == "the cash already in the bank"
    assert len(rv["waterfall"]["rows"]) == 5 and rv["runway"]["missing"] == []

    c = api("GET", sid, "/conflicts").json()
    assert {i["subject"] for i in c["items"]} == {"ARR", "Headcount", "Cash", "Raise amount", "Runway"}
    assert any("205,556" in i["context"] for i in c["items"])
    why = reasons()
    for i in c["items"]:
        r = api("POST", sid, "/conflicts/decide", json={"subject": i["subject"], "choice": "model_right",
                                                       "reason": next(why)})
        assert r.status_code == 201, r.text

    cl = api("GET", sid, "/clauses").json()
    assert {x["clause"] for x in cl["differing"]} == {"Participation", "Option pool", "MFN (existing SAFE)",
                                                      "Valuation cap / discount (existing SAFE)"}
    part = next(x for x in cl["differing"] if x["clause"] == "Participation")
    assert "at a EUR 20M exit" in part["cost"] and part["cost_20m"] > 0
    assert api("GET", sid, "").json()["blocked_reason"].startswith("Decide every differing clause")
    assert api("POST", sid, "/clauses/acknowledge").status_code == 201
    err(api("POST", sid, "/clauses/acknowledge"), 409, "already_locked")
    for x in cl["differing"]:
        assert api("POST", sid, "/clauses/decide", json={"subject": x["subject"], "choice": "negotiate",
                                                        "reason": next(why)}).status_code == 201
    assert api("GET", sid, "").json()["unlocked_step"] == 6

    q = "What if participation is capped at 2x, or 1x non-participating?"
    plan = api("POST", sid, "/whatif/plan", json={"question": q}).json()
    assert plan["source"] == "regex" and len(plan["scenarios"]) == 2
    err(api("POST", sid, "/whatif/run", json={"plan_id": plan["plan_id"], "confirmed": False}), 422, "validation")
    err(api("POST", sid, "/whatif/run", json={"plan_id": plan["plan_id"] + 1, "confirmed": True}), 409, "stale_plan")
    res = api("POST", sid, "/whatif/run", json={"plan_id": plan["plan_id"], "confirmed": True}).json()
    non = next(x for x in res["rows"] if x["name"] == "1x non-participating?")
    assert next(d["delta"] for d in non["payout_deltas"] if d["exit"] == 20e6) > 0
    assert api("POST", sid, "/whatif/decide", json={"subject": non["name"], "choice": "propose",
                                                   "reason": next(why)}).status_code == 201
    assert api("GET", sid, "/whatif").json()["results"]["rows"][1]["decision"]["choice"] == "propose"
    assert api("GET", sid, "/whatif/sensitivity").json()["rows"]

    rep = api("GET", sid, "/report").json()
    assert rep["summary"]["conflicts"] == 5 and rep["summary"]["differing_clauses"] == 4
    assert rep["summary"]["costed_clauses"] == 3 and "MFN (existing SAFE)" in rep["summary"]["not_costed"]
    assert rep["summary"]["payout_20m"] == pytest.approx(G["waterfall"]["founder_a_at_20m"], abs=0.01)
    assert len(rep["decisions"]) == 9 and rep["ai_calls"] == []
    assert "Counter-proposals to raise" in rep["negotiate_markdown"]
    md = api("GET", sid, "/report/negotiate.md")
    assert md.status_code == 200 and md.text.startswith("# Round Check: negotiate list")
    m = rep["measured"]
    assert m["founder_minutes"] is not None and m["founder_minutes"] >= 0 and m["mode"] == "no_llm"
    assert [x["step"] for x in m["steps"]] == ["Files", "Your guesses", "Confirm terms", "Reveal", "Conflicts",
                                                "Clauses", "Report"]
    assert all(x["minutes"] is not None for x in m["steps"][:6])  # every step before the report has a duration
    acts = m["actions"]
    assert acts["decisions_conflict"] == 5 and acts["decisions_clause"] == 4 and acts["decisions_whatif"] == 1
    assert acts["acknowledgements"] == 1 and acts["guesses_locked"] == 1 and acts["whatif_runs"] == 1
    assert acts["term_group_ticks"] == 4 and acts["term_own_ticks"] > 0
    assert m["founder_actions"] == sum(v for k, v in acts.items() if k in (
        "guesses_locked", "term_group_ticks", "term_own_ticks", "term_values_edited", "term_marked_not_in_document",
        "decisions_conflict", "decisions_clause", "decisions_whatif", "acknowledgements", "whatif_questions",
        "whatif_runs"))
    fb = {"manual_minutes_estimate": 90, "changed_a_decision": "not_sure", "would_pay_eur_per_round": None,
          "role": "student", "comment": ""}
    err(api("POST", sid, "/feedback", json={**fb, "comment": "x" * 501}), 422, "validation")
    err(api("POST", sid, "/feedback", json={**fb, "role": "investor"}), 422, "validation")
    assert api("POST", sid, "/feedback", json=fb).status_code == 201
    full = json.loads(api("GET", sid, "/report/log.json").content)
    assert full["guesses"]["holder"] == "Founder A" and len(full["decisions"]) == 11  # 9 + ack + what-if
    assert full["feedback"]["role"] == "student" and full["feedback"]["manual_minutes_estimate"] == 90
    assert full["measured"]["steps"][-1]["completed_at"]  # feedback closes the report step
    assert full["measured"]["actions"]["decisions_clause"] == 4
    # the study script reads a folder of these logs and checks them against the answer key
    sys.path.insert(0, str(ROOT / "study"))
    import summarise
    (tmp_path / "p1.json").write_bytes(api("GET", sid, "/report/log.json").content)
    rows, md = summarise.summarise_logs(tmp_path)
    assert rows[0]["errors"] == {"terms_wrong": [], "maths_wrong": []} and rows[0]["role"] == "student"
    assert "n = 1" in md and "**student** (n = 1)" in md
    by = {(t["document"], t["key"]): t["checked_by"] for t in full["terms"]}
    assert by["term_sheet.pdf", "pre_money_valuation"] == "group tick: Price and amount"
    assert by["term_sheet.pdf", "participating"] == "own tick"
    assert by["term_sheet.pdf", "mfn"] == "n/a for a priced round"


def test_gates_cannot_be_skipped():
    sid = new_session()
    err(api("POST", sid, "/reveal"), 409, "step_locked")
    api("POST", sid, "/sample")
    e = err(api("POST", sid, "/reveal"), 409, "step_locked")
    assert e["message"] == "Lock your guesses first."
    err(api("GET", sid, "/terms"), 409, "step_locked")
    err(api("GET", sid, "/report"), 409, "step_locked")
    err(api("POST", sid, "/sample"), 409, "already_locked")
    err(api("POST", sid, "/feedback", json={"changed_a_decision": "no", "role": "other"}), 409, "step_locked")
    body = {"holder": "Founder A", "dilution_pts": 10.0, "payout_20m": 5e6, "runway_months": 12.0}
    assert api("POST", sid, "/guesses", json=body).json()["example_values"] is True  # examples kept: flagged
    err(api("POST", sid, "/guesses", json=body), 409, "already_locked")
    err(api("POST", sid, "/reveal"), 409, "step_locked")  # terms not confirmed yet
    assert api("POST", sid, "/reveal").json()["error"]["message"] == "Confirm every term first."


def test_no_approve_all_for_terms():
    sid = new_session()
    api("POST", sid, "/sample")
    api("POST", sid, "/guesses", json={"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7e6, "runway_months": 18})
    view = api("GET", sid, "/terms").json()
    # every group ticked, no card ticked: low-confidence and not-found values stay unchecked
    e = err(api("POST", sid, "/terms/confirm", json=confirm_body(view, own_all=False)), 422, "validation")
    assert "Participating preferred (term_sheet.pdf)" in e["details"]["unchecked"]
    # a changed value is no longer covered by its group tick
    body = confirm_body(view)
    body["documents"]["term"]["values"]["pre_money_valuation"] = {"value": 9_000_000}
    e = err(api("POST", sid, "/terms/confirm", json=body), 422, "validation")
    assert e["details"]["unchecked"] == ["Pre-money valuation (EUR) (term_sheet.pdf)"]
    body["documents"]["term"]["own_ticks"].append("pre_money_valuation")
    assert api("POST", sid, "/terms/confirm", json=body).status_code == 200
    rows = api("GET", sid, "/terms").json()["confirmed_terms"]
    pre = next(r for r in rows if r["key"] == "pre_money_valuation" and r["document"] == "term_sheet.pdf")
    assert pre["status"] == "edited" and pre["value"] == 9_000_000


def test_reasons_are_validated_and_one_decision_per_item():
    sid = through_terms()
    api("POST", sid, "/reveal")
    items = api("GET", sid, "/conflicts").json()["items"]
    s0 = items[0]["subject"]
    e = err(api("POST", sid, "/conflicts/decide", json={"subject": s0, "choice": "model_right", "reason": ""}),
            422, "validation")
    assert "at least 10 characters" in e["message"]
    e = err(api("POST", sid, "/conflicts/decide", json={"subject": s0, "choice": "deck_right",
                                                        "reason": "The deck is the newer number."}), 422, "validation")
    assert "Summary!C7" in e["message"]
    ok = {"subject": s0, "choice": "model_right", "reason": "The model is the audited source."}
    assert api("POST", sid, "/conflicts/decide", json=ok).status_code == 201
    err(api("POST", sid, "/conflicts/decide", json=ok), 409, "already_locked")
    e = err(api("POST", sid, "/conflicts/decide", json={**ok, "subject": items[1]["subject"]}), 422, "validation")
    assert "already gave this exact reason" in e["message"]
    err(api("GET", sid, "/clauses"), 409, "step_locked")  # conflicts not all decided


def test_settings_never_return_keys_and_local_needs_ollama(monkeypatch):
    from web.backend import flow
    monkeypatch.setattr(flow, "ollama_running", lambda: False)
    sid = new_session()
    r = api("PUT", sid, "/settings", json={"mode": "hosted", "keys": {"groq": "gsk_secret_value"}})
    assert r.status_code == 200 and r.json()["keys_present"]["groq"] is True
    assert "gsk_secret_value" not in r.text and "gsk_secret_value" not in api("GET", sid, "").text
    err(api("PUT", sid, "/settings", json={"mode": "local"}), 422, "mode_unavailable")


@pytest.mark.parametrize("name,data,code,needle", [
    ("term.pdf", b"", "bad_file", "empty (0 bytes)"),
    ("term.txt", b"hello", "bad_file", "is not a PDF or DOCX"),
    ("term.pdf", b"%PDF-1.4 not really a pdf", "bad_file", "Could not read term.pdf"),
    ("term.pdf", "21MB", "file_too_large", "the limit is 20 MB"),
], ids=["empty", "wrong-type", "corrupt-pdf", "too-large"])
def test_bad_uploads_get_plain_messages(name, data, code, needle):
    sid = new_session()
    data = b"0" * (20 * 1024 * 1024 + 1) if data == "21MB" else data  # built here: a 20 MB test id breaks pytest
    files = {"term": (name, io.BytesIO(data)),
             "model": ("model.xlsx", (SAMPLE / "model.xlsx").read_bytes()),
             "cap": ("cap_table.csv", (SAMPLE / "cap_table.csv").read_bytes())}
    e = err(api("POST", sid, "/files", files=files), 400, code)
    assert needle in e["message"] and e["next_step"]


def test_upload_missing_file_and_good_upload():
    sid = new_session()
    e = err(api("POST", sid, "/files", files={"term": ("t.pdf", (SAMPLE / "term_sheet.pdf").read_bytes())}),
            400, "missing_file")
    assert "Financial model" in e["message"]
    files = {k: (n, (SAMPLE / n).read_bytes()) for k, n in
             (("term", "term_sheet.pdf"), ("model", "model.xlsx"), ("cap", "cap_table.csv"))}
    r = api("POST", sid, "/files", files=files)
    assert r.status_code == 200 and r.json()["source"] == "your files" and r.json()["deck_pages"] == 0


def test_health_unknown_session_and_template():
    assert client.get("/api/health").json()["status"] == "ok"
    err(client.get("/api/sessions/nope"), 404, "session_not_found")
    assert client.get("/api/cap-template.csv").text.startswith("name,cls,shares,invested")


def test_own_ticks_alone_cover_clean_terms():
    sid = new_session()
    api("POST", sid, "/sample")
    api("POST", sid, "/guesses", json={"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7e6, "runway_months": 18})
    body = confirm_body(api("GET", sid, "/terms").json())
    for d in body["documents"].values():  # no group ticks: every term ticked on its own card
        d["own_ticks"] = sorted(set(d["own_ticks"]) | set(d["values"]))
        d["group_ticks"] = []
    assert api("POST", sid, "/terms/confirm", json=body).status_code == 200
    assert api("GET", sid, "/terms").json()["confirmed"] is True
