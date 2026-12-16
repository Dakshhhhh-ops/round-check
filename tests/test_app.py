"""End to end: the Streamlit app on the sample company in No-LLM mode, driven by streamlit.testing AppTest."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("streamlit.testing.v1")
from time_app_run import drive  # noqa: E402  (same flow as the timing script)

GOLD = json.loads((ROOT / "sample" / "gold.json").read_text(encoding="utf-8"))
G = GOLD["maths"]


def checks(f, step):
    at, ss = f.at, f.at.session_state
    if step == "terms":
        assert any(i.startswith("N/A for a priced round") for i in f.infos)
        assert not any(c.key in ("rv_valuation_cap", "rv_discount", "rv_mfn") for c in at.checkbox)
    if step == "reveal":
        r = ss["result"]
        assert r["dilution_pts"] == pytest.approx(G["priced_round"]["founder_a_dilution_pp"] * 100, abs=1e-3)
        assert r["payout_20m"] == pytest.approx(G["waterfall"]["founder_a_at_20m"], abs=0.01)
        assert r["runway_months"] == pytest.approx(G["runway"]["with_round_months"])
        assert not at.error
    if step == "conflicts":
        log = ss["log"]
        assert {d["subject"] for d in log["decisions"] if d["kind"] == "conflict"} == {
            "ARR", "Headcount", "Cash", "Raise amount", "Runway"}
        assert any("basis differs" in m.value and "205,556" in m.value for m in at.markdown) or any(
            "205,556" in (d.get("context") or "") for d in log["decisions"])
    if step == "clauses":
        log = ss["log"]
        clauses = ss["clauses"]
        differing = {c.clause for c in clauses if c.differs}
        assert differing == {"Participation", "Option pool", "MFN (existing SAFE)",
                             "Valuation cap / discount (existing SAFE)"}
        assert {d["subject"] for d in log["decisions"] if d["kind"] == "clause"} == differing
        ack = [d for d in log["decisions"] if d["kind"] == "ack"]
        assert len(ack) == 1 and ack[0]["at"] and len(ack[0]["clauses"]) == len(clauses) - len(differing)
        part = next(c for c in clauses if c.clause == "Participation")
        for e in ("2M", "5M", "10M", "20M", "50M"):
            assert f"at a EUR {e} exit" in part.cost
        assert "EUR " in part.cost and "more" in part.cost
        assert any(part.cost == i for i in f.infos)  # the card showed it
    if step == "report":
        assert not at.exception and not at.error
        downloads = at.get("download_button")
        assert len(downloads) == 2


@pytest.fixture(scope="module")
def flow():
    return drive(ROOT / "app.py", checks=checks)


def test_full_flow_matches_gold_and_renders_report(flow):
    assert flow.actions["choices"] == 9 and flow.actions["reasons"] == 9
    assert flow.actions["ticks"] == 18  # 17 term cards + 1 acknowledgement for the matching clauses


class _Stop(Exception):
    pass


def test_short_and_duplicate_reasons_are_refused():
    def on_conflicts(f, step):
        if step != "reveal":
            return
        f.next()  # Conflicts step, nothing decided yet

        def save(reason):
            radio = next(r for r in f.at.radio if r.key.startswith("conflict_c_"))
            idx = radio.key.rsplit("_", 1)[1]
            radio.set_value("model_right")
            f.at.text_area(key=f"conflict_r_{idx}").set_value(reason)
            f.click("Save this decision")

        save("too short")
        assert any("at least 10 characters" in e for e in f.errors)
        save("Model has the audited figure")
        save("  MODEL has the audited   figure ")
        assert any("already gave this exact reason for" in e for e in f.errors), f.errors
        assert len([d for d in f.at.session_state["log"]["decisions"] if d["kind"] == "conflict"]) == 1
        raise _Stop

    with pytest.raises(_Stop):
        drive(ROOT / "app.py", checks=on_conflicts)


def test_whatif_agent_on_the_report_step(flow):
    """No-LLM mode: the question is read by rules, the founder confirms, the maths runs, a scenario is logged."""
    at = flow.at
    at.text_input(key="wi_q").set_value("What if participation is capped at 2x, or 1x non-participating?")
    flow.click("Read my question")
    plan = at.session_state["wi_plan"]
    assert plan.source == "regex" and len(plan.scenarios) == 2
    run = next(b for b in at.button if b.label == "Run the maths")
    assert run.disabled  # nothing runs before the founder confirms the reading
    at.checkbox(key=f"wi_ok_{at.session_state['wi_n']}").check()
    flow.run().click("Run the maths")
    rows = at.session_state["wi_rows"]
    assert [r.get("error") for r in rows] == [None, None]
    capped, nonpart = rows
    assert nonpart["payout_deltas"][20e6] > 0 and nonpart["payout_deltas"][20e6] >= capped["payout_deltas"][20e6]
    flow.decide("whatif", "propose", "Lead with dropping participation, cap at 2x as the fallback.")
    log = at.session_state["log"]
    d = next(d for d in log["decisions"] if d["kind"] == "whatif")
    assert d["choice"] == "propose" and "Round Check maths" not in d["effect"] and "EUR" in d["effect"]
    md = next(m.value for m in at.markdown if "Counter-proposals to raise" in m.value)
    assert "Round Check maths:" in md
    assert not at.exception
