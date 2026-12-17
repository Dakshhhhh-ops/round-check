"""End to end: the Streamlit app on the sample company in No-LLM mode, driven by streamlit.testing AppTest."""
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("streamlit.testing.v1")
from time_app_run import Flow, drive  # noqa: E402  (same flow as the timing script)

EXAMPLE = "Your guesses were the example values, not your own"

T = 300  # generous AppTest timeout: the full suite runs PDF parsing many times and can be slow under load
AI_KEYS = ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY")


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    """Each test starts keyless with empty Streamlit caches and an empty module call log."""
    import streamlit as st
    from roundcheck import llm
    for k in AI_KEYS:
        monkeypatch.delenv(k, raising=False)
    st.cache_data.clear()
    llm.CALL_LOG.clear()
    yield
    st.cache_data.clear()


def progress(at) -> str:
    return at.get("progress")[0].proto.text


GOLD = json.loads((ROOT / "sample" / "gold.json").read_text(encoding="utf-8"))
G = GOLD["maths"]


def checks(f, step):
    at, ss = f.at, f.at.session_state
    if step == "terms":
        assert any(i.startswith("N/A for a priced round") for i in f.infos)
        assert not any(c.key in ("rv_valuation_cap", "rv_discount", "rv_mfn") for c in at.checkbox)
        assert progress(at).startswith("**Step 4 of 7: reveal**")  # confirming moves straight on
        groups = ss["log"]["term_group_ticks"]
        assert {(g["document"], g["group"]) for g in groups} == {
            ("term_sheet.pdf", "Price and amount"), ("term_sheet.pdf", "Preference"),
            ("term_sheet.pdf", "Governance and rights"), ("safe.pdf", "Price and amount")}
        by = {(t["document"], t["key"]): t["checked_by"] for t in ss["log"]["terms"]}
        assert by["term_sheet.pdf", "pre_money_valuation"] == "group tick: Price and amount"
        assert by["term_sheet.pdf", "participating"] == "own tick"  # keyword-read yes/no keeps its own tick
        assert by["term_sheet.pdf", "mfn"] == "n/a for a priced round"
    if step == "reveal":
        r = ss["result"]
        assert r["dilution_pts"] == pytest.approx(G["priced_round"]["founder_a_dilution_pp"] * 100, abs=1e-3)
        assert r["payout_20m"] == pytest.approx(G["waterfall"]["founder_a_at_20m"], abs=0.01)
        assert r["runway_months"] == pytest.approx(G["runway"]["with_round_months"])
        assert not at.error
        gaps = {g["metric"]: g for g in ss["log"]["guess_gaps"]}
        assert gaps["dilution_pts"]["gap"] == pytest.approx(8.0 - r["dilution_pts"])
        assert gaps["dilution_pts"]["main_driver"] == "the option-pool top-up"
        assert gaps["payout_20m"]["main_driver"] == "the liquidation preference and participation"
        assert gaps["runway_months"]["main_driver"] == "the cash already in the bank"
        for g in gaps.values():  # the terms' moves add up to the maths: attribution comes from compute()
            start = r["before"]["Founder A"] * 20e6 if g["metric"] == "payout_20m" else 0.0
            assert start + sum(p["moves"] for p in g["terms"]) == pytest.approx(g["maths"])
        assert len([m for m in at.markdown if m.value.startswith("Most of the gap:")]) == 3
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
        assert progress(at).startswith("**Step 7 of 7: report**")
        assert not any(EXAMPLE in m.value for m in at.markdown)  # the founder typed their own guesses
        summary = next(m.value for m in at.markdown if m.value.startswith("Deck vs model conflicts"))
        assert "conflicts: **5**" in summary and "standard: **4**" in summary
        assert "3 costed clauses" in summary and "Not costed" in summary and "MFN" in summary
        costs = ss["clause_cost20"]
        assert f"€{abs(sum(costs.values())):,.0f}" in summary
        assert [m.value for m in at.metric][-3:] == ["12.6 pts", "€6,677,419", "31.0 months"]
        decisions = next(d.value for d in at.dataframe if "Your choice" in d.value.columns)
        logged = [d for d in ss["log"]["decisions"] if d["kind"] in ("conflict", "clause")]
        assert len(decisions) == len(logged) == 9
        assert list(decisions["Reason"]) == [d["reason"] for d in logged]
        assert list(decisions["At (UTC)"]) == [d["at"] for d in logged]
        assert any(c.value.startswith("This session: 0 AI calls · 0 tokens · provider: none · €0")
                   for c in at.sidebar.caption)


@pytest.fixture(scope="module")
def flow():
    return drive(ROOT / "app.py", checks=checks, timeout=T)


def test_full_flow_matches_gold_and_renders_report(flow):
    assert flow.actions["choices"] == 9 and flow.actions["reasons"] == 9
    # 4 group ticks + 7 own ticks (keyword-read yes/no and category values) + 1 matching-clauses acknowledgement
    assert flow.actions["ticks"] == 12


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
        drive(ROOT / "app.py", checks=on_conflicts, timeout=T)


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


def _to_terms_step(f, step):
    """checks() hook: stop after the guesses are locked and open the Confirm terms step."""
    if step != "guesses":
        return False
    f.goto(2)
    return True


def test_group_tick_and_edited_value_needs_its_own_tick():
    def on_terms(f, step):
        if not _to_terms_step(f, step):
            return
        at = f.at
        captions = [c.value for c in at.caption]
        for word in ("Liquidation preference:", "Participation:", "Pool top-up:", "MFN (most favoured nation):",
                     "Pro rata:"):  # one plain-English line, once, under the first card that shows the term
            assert len([c for c in captions if c.startswith(word)]) == 1, word
        assert "rv_investment_amount" not in [c.key for c in at.checkbox]  # clean value: covered by the group
        at.number_input(key="t_investment_amount").set_value(2_100_000.0)
        f.run()
        assert "rv_investment_amount" in [c.key for c in at.checkbox]  # edited: own tick now
        group = at.checkbox(key="grp_0")
        assert group.label.startswith("I checked these 2 values")  # pre-money and pool left in the group
        for c in list(at.checkbox):
            if c.key != "rv_investment_amount":
                at.checkbox(key=c.key).check()
        f.run()
        confirm = next(b for b in at.button if b.label.startswith("Confirm all reviewed terms"))
        assert confirm.disabled  # no approve-all: the edited value's own tick is still missing
        at.checkbox(key="rv_investment_amount").check()
        f.run().click("Confirm all reviewed terms")
        terms = {(t["document"], t["key"]): t for t in at.session_state["log"]["terms"]}
        edited = terms["term_sheet.pdf", "investment_amount"]
        assert edited["status"] == "edited" and edited["checked_by"] == "own tick"
        groups = at.session_state["log"]["term_group_ticks"]
        price = next(g for g in groups if g["document"] == "term_sheet.pdf" and g["group"] == "Price and amount")
        assert price["terms"] == ["pre_money_valuation", "option_pool_post_pct"]
        raise _Stop

    with pytest.raises(_Stop):
        drive(ROOT / "app.py", checks=on_terms, timeout=T)


def test_missing_terms_warning_on_confirm_step():
    from roundcheck.types import Term

    def on_terms(f, step):
        if not _to_terms_step(f, step):
            return
        assert not any("seems to state" in w.value for w in f.at.warning)
        ss = f.at.session_state
        ss["terms"] = [Term(t.key, None, status="not_found", source="regex")
                       if t.key == "pre_money_valuation" else t for t in ss["terms"]]
        f.run()
        warning = next(w.value for w in f.at.warning if "seems to state" in w.value)
        assert "not found, please check" in warning and "Pre-money valuation" in warning
        raise _Stop

    with pytest.raises(_Stop):
        drive(ROOT / "app.py", checks=on_terms, timeout=T)


def test_cold_start_with_no_key_at_all(monkeypatch):
    """First load with no API key and the default settings: no error, the meter reads 0 calls and EUR 0."""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=T).run()
    assert not at.exception and not at.error
    assert progress(at).startswith("**Step 1 of 7: files**")
    assert any(c.value == "This session: 0 AI calls · 0 tokens · provider: none · €0" for c in at.sidebar.caption)


# ---------------------------------------------------------------- upload error paths
SAMPLE = ROOT / "sample"
GOOD = {"term": ("term_sheet.pdf", (SAMPLE / "term_sheet.pdf").read_bytes()),
        "model": ("model.xlsx", (SAMPLE / "model.xlsx").read_bytes()),
        "cap": ("cap_table.csv", (SAMPLE / "cap_table.csv").read_bytes())}
UPLOADER = {"term": "Term sheet or SAFE", "model": "Financial model", "cap": "Cap table", "deck": "Pitch deck"}


def _upload(**files):
    """Upload own files (sample files unless overridden; None leaves one out) and click Read my files."""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=T).run()
    for kind, f in {**GOOD, **files}.items():
        if f is not None:
            up = next(u for u in at.file_uploader if u.label.startswith(UPLOADER[kind]))
            up.set_value((f[0], f[1], "application/octet-stream"))
    at.run()
    read = next(b for b in at.button if b.label == "Read my files")
    if not read.disabled:
        read.click().run()
    assert not at.exception, [e.value for e in at.exception]  # never a traceback
    return at


def _blank_pdf() -> bytes:
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()  # a page with no text: what a scan without OCR looks like to a text reader
    return bytes(pdf.output())


@pytest.mark.parametrize("files, expect", [
    # a wrong extension is refused by the uploader itself (type=); a wrong file behind a right extension is not
    ({"model": ("model.xlsx", b"name,cls,shares,invested\nFounder A,common,1,0\n")}, "save a fresh copy as XLSX"),
    ({"term": ("term.docx", (SAMPLE / "term_sheet.pdf").read_bytes())}, "save a fresh copy as DOCX"),
    ({"term": ("term.pdf", b"")}, "is empty (0 bytes)"),
    ({"term": ("term.pdf", b"%PDF-1.4 this is not really a pdf")}, "may be damaged or password-protected"),
    ({"term": ("scan.pdf", _blank_pdf())}, "no text layer"),
    ({"cap": ("cap.csv", b"who,what\nA,1\n")}, "missing the column(s) name, cls, shares, invested"),
    ({"cap": ("cap.csv", b"name,cls,shares,invested\nFounder A,boss,100,0\n")}, "Row 2: cls must be one of"),
    ({"cap": ("cap.csv", b"name,cls,shares,invested\nFounder A,common,lots,0\n")}, "must be numbers"),
    ({"cap": ("cap.csv", b"name,cls,shares,invested\nFounder A,common,0,0\n")}, "The cap table has no shares"),
    ({"model": ("model.xlsx", b"PK\x03\x04 not a workbook")}, "may be damaged"),
    ({"deck": ("deck.pdf", b"%PDF-1.4" + b"0" * (21 * 1024 * 1024))}, "the limit is 20 MB"),
])
def test_bad_upload_gives_a_plain_message_and_a_way_forward(files, expect):
    at = _upload(**files)
    errors = [e.value for e in at.error]
    assert len(errors) == 1 and expect in errors[0], errors
    assert at.session_state["docs"] is None
    assert any(w in errors[0] for w in ("upload it again", "sample company", "template")), errors[0]


def test_missing_file_keeps_read_disabled_and_names_it():
    at = _upload(cap=None)
    assert next(b for b in at.button if b.label == "Read my files").disabled
    assert any("Still needed" in i.value and "Cap table" in i.value for i in at.info)
    assert not at.error


def test_model_with_no_labelled_cells_still_loads_and_says_what_to_do():
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.append([1, 2, 3])  # numbers only, no labels
    buf = io.BytesIO()
    wb.save(buf)
    at = _upload(model=("numbers.xlsx", buf.getvalue()))
    assert not at.error and at.session_state["docs"] is not None
    assert any("No cash, burn or other metrics" in w.value and "Reveal" in w.value for w in at.warning)


def test_no_key_starts_in_no_llm_mode_and_says_so():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=T).run()
    assert at.session_state["no_llm"] is True
    assert any(c.value.startswith("No-LLM mode:") for c in at.sidebar.caption)
    assert any("Reading mode: No-LLM mode" in c.value for c in at.caption)


# ---------------------------------------------------------------- cold-judge path
def test_opening_screen_one_click_sample_and_progress_on_every_step():
    f = Flow(ROOT / "app.py", T).run()
    first = f.at.button[0]
    assert first.label == "Try the sample company" and first.proto.type == "primary"
    assert progress(f.at).startswith("**Step 1 of 7: files**") and "Report" in progress(f.at)
    assert not any(m.value.startswith("**Step ") for m in f.at.markdown)  # one indicator, not two
    f.click("Try the sample company")  # one click: loaded and on the first checkpoint
    assert f.at.session_state["docs"] is not None and f.at.session_state["step"] == 1
    assert progress(f.at).startswith("**Step 2 of 7: your guesses**")


def test_example_guesses_are_prefilled_editable_and_flagged_when_kept():
    def on_guess(f, step):
        if step != "files":
            return
        boxes = [n.value for n in f.at.number_input]
        assert boxes == [10.0, 5_000_000.0, 12.0]  # pre-filled, editable
        assert any("Example values are filled in: change them to your own guess" in m.value for m in f.at.markdown)
        f.click("Lock my guesses")  # still a required click before any maths
        g = f.at.session_state["log"]["guesses"]
        assert g["example_values"] is True and g["dilution_pts"] == 10.0
        assert f.at.session_state["result"] is None  # nothing computed before the lock
        raise _Stop

    with pytest.raises(_Stop):
        drive(ROOT / "app.py", checks=on_guess, timeout=T)


def test_kept_examples_are_named_on_reveal_and_report():
    """Lock the examples unchanged, finish the flow: the reveal, the report and the negotiate list say so."""
    def on_step(f, step):
        if step == "reveal":
            assert any(EXAMPLE in w.value for w in f.at.warning)
        if step == "report":
            assert any(EXAMPLE in m.value for m in f.at.markdown)
            assert "Guesses were the example values, not your own." in S.negotiate_markdown(f.at.session_state["log"])

    from roundcheck import session as S
    f = drive(ROOT / "app.py", guesses=None, checks=on_step, timeout=T)
    assert f.at.session_state["log"]["guesses"]["example_values"] is True
