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


def confirm_body(view, own=True, document_tick=True):
    """The minimum a founder sends: one tick per document, one per uncertain term that moves a number."""
    docs = {}
    for d in view["documents"]:
        values, ticks = {}, []
        for g in d["groups"]:
            for t in g["terms"]:
                values[t["key"]] = {"value": t["value"], "not_in_document": t["value"] is None}
                if own and t["moves_numbers"] and not t["document_tick_ok"]:
                    ticks.append(t["key"])
        docs[d["doc"]] = {"values": values, "document_tick": document_tick, "own_ticks": ticks}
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
    assert cards["pre_money_valuation"]["document_tick_ok"] and cards["pre_money_valuation"]["page"] == 1
    assert cards["participating"]["moves_numbers"] and not cards["participating"]["document_tick_ok"]  # own tick
    assert not cards["pro_rata"]["moves_numbers"]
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
    assert [x["step"] for x in m["steps"]] == ["Files", "Your guesses", "Confirm terms", "Reveal", "Open points",
                                                "Report"]
    assert all(x["minutes"] is not None for x in m["steps"][:5])  # every step before the report has a duration
    acts = m["actions"]
    assert acts["decisions_conflict"] == 5 and acts["decisions_clause"] == 4 and acts["decisions_whatif"] == 1
    assert acts["guesses_locked"] == 1 and acts["whatif_runs"] == 1
    assert acts["term_document_ticks"] == 2 and acts["term_own_ticks"] == 3
    assert m["founder_actions"] == sum(v for k, v in acts.items() if k in (
        "guesses_locked", "term_document_ticks", "term_own_ticks", "term_values_edited", "term_marked_not_in_document",
        "decisions_conflict", "decisions_clause", "decisions_whatif", "whatif_questions",
        "whatif_runs"))
    fb = {"manual_minutes_estimate": 90, "changed_a_decision": "not_sure", "would_pay_eur_per_round": None,
          "role": "student", "comment": ""}
    err(api("POST", sid, "/feedback", json={**fb, "comment": "x" * 501}), 422, "validation")
    err(api("POST", sid, "/feedback", json={**fb, "role": "investor"}), 422, "validation")
    assert api("POST", sid, "/feedback", json=fb).status_code == 201
    full = json.loads(api("GET", sid, "/report/log.json").content)
    assert full["guesses"]["holder"] == "Founder A" and len(full["decisions"]) == 10  # 9 + what-if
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
    assert by["term_sheet.pdf", "pre_money_valuation"] == "document tick"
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
    assert api("POST", sid, "/reveal").json()["error"]["message"] == "Confirm the terms first."


def test_document_tick_does_not_cover_uncertain_money_terms():
    sid = new_session()
    api("POST", sid, "/sample")
    api("POST", sid, "/guesses", json={"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7e6, "runway_months": 18})
    view = api("GET", sid, "/terms").json()
    # both documents ticked, no card ticked: only the uncertain terms that move a number still block
    e = err(api("POST", sid, "/terms/confirm", json=confirm_body(view, own=False)), 422, "validation")
    assert e["details"]["unchecked"] == [f"{x} (term_sheet.pdf)" for x in
                                         ("Instrument", "Participating preferred", "Anti-dilution")]
    # there is no tick across documents: the term sheet's tick leaves the SAFE's clean values open
    body = confirm_body(view)
    body["documents"]["safe"]["document_tick"] = False
    e = err(api("POST", sid, "/terms/confirm", json=body), 422, "validation")
    assert e["details"]["unchecked"] and all(x.endswith("(safe.pdf)") for x in e["details"]["unchecked"])
    # a changed value is no longer covered by its document tick
    body = confirm_body(view)
    body["documents"]["term"]["values"]["pre_money_valuation"] = {"value": 9_000_000}
    e = err(api("POST", sid, "/terms/confirm", json=body), 422, "validation")
    assert e["details"]["unchecked"] == ["Pre-money valuation (EUR) (term_sheet.pdf)"]
    body["documents"]["term"]["own_ticks"].append("pre_money_valuation")
    assert api("POST", sid, "/terms/confirm", json=body).status_code == 200
    rows = api("GET", sid, "/terms").json()["confirmed_terms"]
    pre = next(r for r in rows if r["key"] == "pre_money_valuation" and r["document"] == "term_sheet.pdf")
    assert pre["status"] == "edited" and pre["value"] == 9_000_000


def test_report_opens_with_zero_decisions_and_says_so():
    sid = through_terms()
    assert api("POST", sid, "/reveal").status_code == 200
    log = api("GET", sid, "/report/log.json").json()  # before anything else has read the deck
    assert [p["status"] for p in log["open_points"]] == ["not decided yet"] * 9 and log["decisions"] == []
    assert "not_checked" in log
    rep = api("GET", sid, "/report").json()
    assert api("GET", sid, "").json()["unlocked_step"] == 6 and rep["decisions"] == []
    points = rep["open_points"]
    assert len(points) == 9 and {p["status"] for p in points} == {"not decided yet"}
    impact = [p["impact_20m"] for p in points]
    n = sum(x is not None for x in impact)
    assert n == 3 and None not in impact[:n]  # costed clauses first, biggest first
    assert impact[:n] == sorted(impact[:n], key=abs, reverse=True)
    assert all((p["conflict"] is None) != (p["clause"] is None) for p in points)
    md = api("GET", sid, "/report/negotiate.md").text
    part = md.split("## Not decided yet")[1].split("\n## ")[0]
    assert all(f"**{p['subject']}**" in part for p in points)
    assert md.split("## Accepted as written")[1].strip().startswith("- None")
    m = rep["measured"]
    assert m["founder_minutes"] is not None and m["founder_actions"] == 6  # guesses, 2 document ticks, 3 own ticks
    assert next(x for x in m["steps"] if x["step"] == "Open points")["completed_at"] is None
    # an uncertain term that moves no number did not block, and is labelled
    assert {"Pro-rata rights", "Most-favoured-nation (MFN) clause"} <= {t["label"] for t in rep["unchecked_terms"]}
    assert "Pro-rata rights" in md.split("## Terms not checked by the founder")[1].split("\n## ")[0]
    t = next(t for t in log["terms"] if t["key"] == "pro_rata" and t["document"] == "term_sheet.pdf")
    assert t["checked_by"] == "not checked by the founder" and t["confirmed_at"] is None and t["status"] != "confirmed"
    assert api("POST", sid, "/whatif/plan", json={"question": "What if participation is capped at 2x?"}).status_code == 200


def test_only_terms_marked_moves_numbers_move_a_number():
    """Change every term the API calls harmless: no maths result and no clause cost may change."""
    from web.backend import flow
    other = {"pro_rata": lambda v: not v, "mfn": lambda v: not v, "board_seats_investor": lambda v: (v or 0) + 2,
             "founder_vesting_months": lambda v: (v or 0) + 12, "valuation_cap": lambda v: 3e6,
             "discount": lambda v: 0.3, "investment_amount": lambda v: (v or 0) + 1e5,
             "instrument": lambda v: "safe_pre"}

    def numbers(change):
        s = flow.Session()
        s.load_sample()
        s.lock_guesses("Founder A", 8.0, 7.5e6, 18.0)
        view = s.terms_view()
        body, harmless = confirm_body(view)["documents"], 0
        for d in view["documents"]:
            for t in (t for g in d["groups"] for t in g["terms"] if not t["moves_numbers"]):
                harmless += 1
                if change and t["key"] in other:
                    body[d["doc"]]["values"][t["key"]] = {"value": other[t["key"]](t["value"])}
                    body[d["doc"]]["own_ticks"].append(t["key"])
        s.confirm_terms(body)
        s.reveal({}, None, None)
        costs = {p["subject"]: p["impact_20m"] for p in s.open_points() if p["impact_20m"]}
        return s.result["table"], s.result["res"].ownership_after, s.result["runway_months"], costs, harmless
    before, after = numbers(False), numbers(True)
    assert before == after and before[-1] >= 8


def test_money_terms_follow_the_instrument():
    from web.backend import flow
    s = flow.Session()
    s.load_sample()
    assert "pre_money_valuation" in s.money_keys("term", {"instrument": "priced"})
    assert "participation_cap_multiple" not in s.money_keys("term", {"instrument": "priced", "participating": False})
    assert "participation_cap_multiple" in s.money_keys("term", {"instrument": "priced", "participating": True})
    assert s.money_keys("term", {"instrument": "safe_post"}) == {"instrument", "investment_amount", "valuation_cap",
                                                                  "discount"}
    assert s.money_keys("safe", {}) == {"valuation_cap", "discount"}  # the cap table states Angel 1's SAFE terms
    s.docs["safe_terms"] = {}
    assert "instrument" in s.money_keys("safe", {})


def test_risky_choices_need_a_reason_the_rest_take_one_click():
    sid = through_terms()
    api("POST", sid, "/reveal")
    items = api("GET", sid, "/conflicts").json()["items"]
    s0 = items[0]["subject"]
    e = err(api("POST", sid, "/conflicts/decide", json={"subject": s0, "choice": "deck_right", "reason": "",
                                                        "model_cell_to_fix": "Summary!B5"}), 422, "validation")
    assert "at least 10 characters" in e["message"]
    e = err(api("POST", sid, "/clauses/decide", json={"subject": "Participation", "choice": "accept"}), 422, "validation")
    assert "at least 10 characters" in e["message"]
    need = {c["value"]: c["reason_required"] for c in api("GET", sid, "/clauses").json()["choices"]}
    assert need == {"accept": True, "negotiate": False, "ask_lawyer": False}
    e = err(api("POST", sid, "/conflicts/decide", json={"subject": s0, "choice": "deck_right",
                                                        "reason": "The deck is the newer number."}), 422, "validation")
    assert "Summary!C7" in e["message"]
    ok = {"subject": s0, "choice": "deck_right", "reason": "The deck is the newer number.",
          "model_cell_to_fix": "Summary!B5"}
    assert api("POST", sid, "/conflicts/decide", json=ok).status_code == 201
    e = err(api("POST", sid, "/conflicts/decide", json={**ok, "subject": items[1]["subject"]}), 422, "validation")
    assert "already gave this exact reason" in e["message"]
    # changed mind: one click, no reason; the earlier decision stays in the log only
    r = api("POST", sid, "/conflicts/decide", json={"subject": s0, "choice": "model_right"})
    assert r.status_code == 201 and r.json()["reason"] == ""
    rep = api("GET", sid, "/report").json()
    assert [(d["item"], d["choice"]) for d in rep["decisions"]] == [(s0, "Model is right")] and rep["decision_count"] == 1
    log = api("GET", sid, "/report/log.json").json()["decisions"]
    assert [d["choice"] for d in log] == ["deck_right", "model_right"] and log[0]["superseded_at"]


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
    for d in body["documents"].values():  # no document tick: every term ticked on its own card
        d["own_ticks"] = sorted(set(d["own_ticks"]) | set(d["values"]))
        d["document_tick"] = False
    assert api("POST", sid, "/terms/confirm", json=body).status_code == 200
    assert api("GET", sid, "/terms").json()["confirmed"] is True


def test_counter_offers_cover_every_sale_price_and_can_be_listed_and_removed():
    sid = through_terms()
    assert api("POST", sid, "/reveal").status_code == 200
    api("GET", sid, "/report")
    v = api("GET", sid, "/whatif/sensitivity").json()
    at = {int(x / 1e6): i for i, x in enumerate(v["exits"])}
    assert (v["exits"][0], v["exits"][-1]) == (0, 50e6)
    assert v["base"][at[20]] == pytest.approx(G["waterfall"]["founder_a_at_20m"], abs=0.01)
    rows = {r["name"]: r for r in v["rows"]}

    def gain(name, price):
        return rows[name]["payouts"][at[price]] - v["base"][at[price]]
    for r in v["rows"]:
        assert gain(r["name"], 20) == pytest.approx(r["payout_delta"], abs=0.01)
    # the same at 20M, very different at 10M: the reason the app shows more than one sale price
    assert gain("Participation capped at 2x", 20) == pytest.approx(gain("Non-participating", 20), abs=0.01)
    assert gain("Participation capped at 2x", 10) == 0 and gain("Non-participating", 10) == pytest.approx(737_118, abs=1)
    assert gain("Non-participating", 30) == 0

    sub = rows["Participation capped at 2x"]["subject"]
    assert "capped at 2x" not in api("GET", sid, "/report/negotiate.md").text  # nothing is listed unasked
    for choice, listed in (("propose", True), ("drop", False)):
        assert api("POST", sid, "/whatif/decide", json={"subject": sub, "choice": choice}).status_code == 201
        assert (sub in api("GET", sid, "/report/negotiate.md").text) is listed
        row = next(r for r in api("GET", sid, "/whatif/sensitivity").json()["rows"] if r["subject"] == sub)
        assert row["decision"]["choice"] == choice
    err(api("POST", sid, "/whatif/decide", json={"subject": "Counter-offer: free money", "choice": "propose"}), 422, "validation")


def test_every_quote_can_be_opened_on_its_page():
    sid = new_session()
    err(api("GET", sid, "/documents/term/pages/1"), 409, "step_locked")
    api("POST", sid, "/sample")
    err(api("GET", sid, "/documents/term/pages/1"), 409, "step_locked")  # guesses first
    sid = through_terms()
    api("POST", sid, "/reveal")
    api("GET", sid, "/report")
    quotes = [(d["doc"], t["page"], t["quote"]) for d in api("GET", sid, "/terms").json()["documents"]
              for g in d["groups"] for t in g["terms"] if t["quote"]]
    quotes += [("deck", c["deck_page"], c["deck_quote"]) for c in api("GET", sid, "/conflicts").json()["items"]]
    assert len(quotes) > 15 and {q[0] for q in quotes} == {"term", "safe", "deck"}
    for doc, page, quote in quotes:
        p = api("GET", sid, f"/documents/{doc}/pages/{page}").json()
        assert " ".join(quote.split()) in " ".join(p["text"].split()), (doc, page, quote)
    err(api("GET", sid, "/documents/term/pages/99"), 404, "page_not_found")
    assert api("GET", sid, "/documents/model/pages/1").status_code == 422


def own_model(*rows) -> str:
    """The sample's documents with another model, up to the reveal."""
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.title = "Summary"
    for row in rows:
        wb.active.append(row)
    out = io.BytesIO()
    wb.save(out)
    files = {k: (n, (SAMPLE / n).read_bytes()) for k, n in (("term", "term_sheet.pdf"), ("safe", "safe.pdf"),
                                                            ("deck", "deck.pdf"), ("cap", "cap_table.csv"))}
    sid = new_session()
    assert api("POST", sid, "/files", files={**files, "model": ("m.xlsx", out.getvalue())}).status_code == 200
    api("POST", sid, "/guesses", json={"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7.5e6, "runway_months": 18})
    assert api("POST", sid, "/terms/confirm", json=confirm_body(api("GET", sid, "/terms").json())).status_code == 200
    return sid


def test_founder_picks_the_cell_when_the_model_has_several():
    sid = own_model(["", "Jan", "Feb", "Mar", "Total"], ["Cash", 1.1e6, 1.0e6, 0.9e6, 3.0e6],
                    ["Monthly burn", 1e5, 1e5, 1e5, 3e5], ["ARR", 3e5, 3.2e5, 3.5e5, 9.7e5])
    rv = api("POST", sid, "/reveal").json()
    run = rv["runway"]
    assert run["months"] is None and run["missing"] == [] and run["monthly_burn"] == 1e5
    assert [(c["metric"], c["chosen_cell"], len(c["candidates"])) for c in run["choices"]] == [("cash", None, 3)]
    assert rv["gaps"][1]["maths"] and api("GET", sid, "").json()["unlocked_step"] == 6  # nothing else waits
    c = api("GET", sid, "/conflicts").json()
    assert {"Cash", "Runway"} <= set(c["not_checked"]) and not {"Cash", "Runway"} & {i["subject"] for i in c["items"]}
    arr = next(i for i in c["items"] if i["subject"] == "ARR")  # not asked, but said
    assert arr["model_cell"] == "Summary!D4" and 'column "Mar"; the model also says 300,000 in Summary!B4 (Jan)' in arr["explanation"]

    err(api("POST", sid, "/reveal", json={"cash_cell": "Summary!E2"}), 422, "validation")  # the Total
    run = api("POST", sid, "/reveal", json={"cash_cell": "Summary!B2"}).json()["runway"]
    assert run["months"] == pytest.approx(31) and run["choices"][0]["chosen_cell"] == "Summary!B2"
    assert run["cells"] == ["Cash: Summary!B2 (Jan)", "Monthly burn: Summary!D3"]
    assert api("POST", sid, "/reveal").json()["runway"]["months"] == pytest.approx(31)  # kept on the next visit
    rw = next(i for i in api("GET", sid, "/conflicts").json()["items"] if i["subject"] == "Runway")
    assert rw["model_value"] == pytest.approx(31) and rw["model_cell"].startswith("Summary!B2,")
    assert api("POST", sid, "/conflicts/decide", json={"subject": "Runway", "choice": "model_right"}).status_code == 201
    log = json.loads(api("GET", sid, "/report/log.json").content)
    assert log["maths"]["runway_months"] == pytest.approx(31)
    assert [(v["metric"], v["cell"], v["value"], v["column"]) for v in log["model_values"]] == [("cash", "Summary!B2", 1.1e6, "Jan")]

    # a typed number works too, and a decision made on the old one no longer stands
    run = api("POST", sid, "/reveal", json={"cash": 500_000}).json()["runway"]
    assert run["months"] == pytest.approx(25) and run["choices"][0]["chosen_cell"] == "typed by you"
    rw = next(i for i in api("GET", sid, "/conflicts").json()["items"] if i["subject"] == "Runway")
    assert rw["decision"] is None and "typed by you" in rw["explanation"]


def test_sample_model_is_not_asked_about():
    rv = api("POST", through_terms(), "/reveal").json()
    assert rv["runway"]["choices"] == [] and rv["runway"]["months"] == pytest.approx(31)


def test_a_large_upload_is_never_written_to_a_temporary_file(monkeypatch):
    from tempfile import SpooledTemporaryFile
    rolled = []
    monkeypatch.setattr(SpooledTemporaryFile, "rollover", lambda self: rolled.append(1))
    sid = new_session()
    api("POST", sid, "/files", files={"term": ("big.pdf", b"x" * 3_000_000)})
    assert not rolled


GOAL = "I want at least €7.5M if we sell for €20M, and the investor won't move on the valuation."


def test_a_goal_is_confirmed_then_searched_and_its_packages_can_be_proposed():
    sid = through_terms()
    api("POST", sid, "/reveal")
    plan = api("POST", sid, "/whatif/plan", json={"question": GOAL}).json()
    assert plan["goal"]["target"] == 7.5e6 and plan["goal"]["keep"] == ["Pre-money valuation"]
    assert plan["goal"]["search"] is None and not plan["scenarios"]  # nothing runs before the founder says yes
    res = api("POST", sid, "/whatif/run", json={"plan_id": plan["plan_id"], "confirmed": True}).json()
    g = api("GET", sid, "/whatif").json()["plan"]["goal"]["search"]
    assert g["found_by"] == "fixed" and g["reached"] and g["start"] == pytest.approx(6677418.81, abs=1)
    assert len(g["values"]) == len(res["rows"]) and all(v >= 7.5e6 for v in g["values"])
    assert not any("Pre-money" in c for r in res["rows"] for c in r["changes"])
    assert api("POST", sid, "/whatif/decide", json={"subject": res["rows"][0]["name"], "choice": "propose"}).status_code == 201
    assert res["rows"][0]["changes"][0] in api("GET", sid, "/report/negotiate.md").text
    again = api("POST", sid, "/whatif/run", json={"plan_id": plan["plan_id"], "confirmed": True})
    assert again.json()["rows"][0]["decision"]["choice"] == "propose"  # pressed twice: same answer, no second search


def test_would_you_sign_is_asked_before_and_after_and_never_required():
    sid = new_session()
    api("POST", sid, "/sample")
    err(api("POST", sid, "/sign", json={"answer": "no"}), 409, "step_locked")
    api("POST", sid, "/guesses", json={"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7e6, "runway_months": 18, "would_sign": "yes"})
    assert api("POST", sid, "/terms/confirm", json=confirm_body(api("GET", sid, "/terms").json())).status_code == 200
    api("POST", sid, "/reveal")
    r = api("GET", sid, "/report").json()
    assert r["sign_before"] == "yes" and r["sign_after"] is None
    actions = r["measured"]["founder_actions"]
    assert api("POST", sid, "/sign", json={"answer": "no"}).status_code == 201
    log = api("GET", sid, "/report/log.json").json()
    assert log["guesses"]["would_sign"] == "yes" and log["sign_after"]["answer"] == "no"
    assert log["measured"]["founder_actions"] == actions  # optional, so not counted as work
