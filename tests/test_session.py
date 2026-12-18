import json

import pytest

from roundcheck import session as s


def test_validate_reason():
    assert s.validate_reason("too short") is not None  # 9 chars
    assert s.validate_reason("   padded   ") is not None
    assert s.validate_reason(None) is not None
    assert s.validate_reason("ten chars!") is None


def test_validate_cell_ref():
    assert s.validate_cell_ref("Summary!C7") is None
    assert s.validate_cell_ref("P&L 2026!$AB12") is None
    assert s.validate_cell_ref("C7") is not None
    assert s.validate_cell_ref("") is not None


def test_add_decision_is_pure_and_timestamped():
    log = s.new_log()
    log2 = s.add_decision(log, "clause", "Liquidation preference", "negotiate", "2x is above our plan",
                          at="2026-12-09T10:00:00+00:00")
    assert log["decisions"] == []
    d = log2["decisions"][0]
    assert d["choice_label"] == "Negotiate" and d["at"] == "2026-12-09T10:00:00+00:00"
    assert s.decided(log2, "clause") == {"Liquidation preference"}


@pytest.mark.parametrize("kind,choice,reason,extra", [
    ("clause", "approve_all", "long enough reason", None),
    ("clause", "accept", "short", None),
    ("clause", "accept", "", None),
    ("conflict", "deck_right", "", {"model_cell_to_fix": "Summary!C7"}),
    ("conflict", "deck_right", "deck uses newer numbers", None),
    ("conflict", "deck_right", "deck uses newer numbers", {"model_cell_to_fix": "C7"}),
    ("nope", "accept", "long enough reason", None),
])
def test_add_decision_rejects(kind, choice, reason, extra):
    with pytest.raises(ValueError):
        s.add_decision(s.new_log(), kind, "x", choice, reason, extra)


@pytest.mark.parametrize("kind,choice", [("clause", "negotiate"), ("clause", "ask_lawyer"), ("conflict", "model_right"),
                                         ("conflict", "fix_both"), ("whatif", "propose"), ("whatif", "keep_in_mind")])
def test_safe_choices_take_one_click_and_an_empty_reason_stays_empty(kind, choice):
    d = s.add_decision(s.new_log(), kind, "x", choice, None)["decisions"][0]
    assert d["reason"] == ""


def test_changed_decision_keeps_the_earlier_one_in_the_log():
    log = s.add_decision(s.new_log(), "clause", "Participation", "accept", "We need to close this month", at="t1")
    log = s.add_decision(log, "clause", "Participation", "negotiate", "", at="t2")
    assert [(d["choice"], d.get("superseded_at")) for d in log["decisions"]] == [("accept", "t2"), ("negotiate", None)]
    assert [r["Your choice"] for r in s.decisions_table(log)] == ["Negotiate"]
    md = s.negotiate_markdown(log)
    assert "close this month" not in md and "- **Participation** (Negotiate)\n" in md
    # back to the first choice: its own earlier reason is not "a copy of another item's reason"
    log = s.add_decision(log, "clause", "Participation", "accept", "We need to close this month", at="t3")
    assert [d.get("superseded_at") for d in log["decisions"]] == ["t2", "t3", None]


def test_negotiate_markdown_lists_open_points_and_unchecked_terms():
    log = {**s.new_log(), "open_points": [
        {"kind": "clause", "subject": "Participation", "impact_20m": 693758.0, "status": "not decided yet"},
        {"kind": "conflict", "subject": "ARR", "impact_20m": None, "status": "decided"}],
        "terms": [{"key": "mfn", "label": "MFN", "document": "safe.pdf", "value": True, "checked_by": s.NOT_CHECKED},
                  {"key": "instrument", "document": "safe.pdf", "value": "priced", "checked_by": "own tick"}]}
    md = s.negotiate_markdown(log)
    part = md.split("## Not decided yet")[1].split("\n## ")[0]
    assert "Participation" in part and "693,758 more" in part and "ARR" not in part
    assert "- MFN (safe.pdf): yes" in md.split("## Terms not checked by the founder")[1].split("\n## ")[0]
    assert md.split("## Accepted as written")[1].strip().startswith("- None")


def test_deck_right_with_cell_ok():
    log = s.add_decision(s.new_log(), "conflict", "runway_months", "deck_right", "deck uses newer numbers",
                         {"model_cell_to_fix": "Summary!C9"})
    assert log["decisions"][0]["model_cell_to_fix"] == "Summary!C9"


def test_lock_guesses():
    g = s.lock_guesses("Founder A", 8, 5_000_000, 18, at="t")
    assert g == {"holder": "Founder A", "dilution_pts": 8.0, "payout_20m": 5e6, "runway_months": 18.0, "locked_at": "t",
                 "example_values": False, "would_sign": None}
    assert s.lock_guesses("Founder A", 10, 5e6, 12, at="t", example_values=True)["example_values"] is True
    with pytest.raises(ValueError):
        s.lock_guesses("Founder A", 120, 1, 1)
    with pytest.raises(ValueError):
        s.lock_guesses("Founder A", 5, -1, 1)


def test_guess_gaps():
    rows = s.guess_gaps({"dilution_pts": 10, "payout_20m": 4e6, "runway_months": 20},
                        {"dilution_pts": 12.5, "payout_20m": 5e6, "runway_months": None})
    assert rows[0]["gap"] == -2.5 and rows[0]["gap_rel"] == pytest.approx(-0.2)
    assert rows[1]["gap"] == -1e6
    assert rows[2]["gap"] is None


def test_to_json_handles_dataclasses():
    from roundcheck.types import Holder
    log = {**s.new_log(), "cap": [Holder("Founder A", "common", 100)]}
    data = json.loads(s.to_json(log))
    assert data["cap"][0]["name"] == "Founder A"


def test_negotiate_markdown_sections():
    log = s.new_log()
    log = s.add_decision(log, "clause", "Liquidation preference", "negotiate", "2x is above our plan",
                         {"what_changes": "Investor is paid 2x before common", "quote": "2x the Original Purchase Price"})
    log = s.add_decision(log, "clause", "Pro rata", "accept", "matches the YC standard")
    log = s.add_decision(log, "conflict", "runway_months", "fix_both", "both use old burn figures")
    md = s.negotiate_markdown(log)
    neg = md.split("## To negotiate")[1].split("## To ask a lawyer")[0]
    assert "Liquidation preference" in neg and "2x the Original Purchase Price" in neg
    assert "Pro rata" in md.split("## Accepted as written")[1]
    assert "runway_months" in md.split("## Deck / model numbers to fix")[1]
    assert "Not legal or financial advice" in md
    assert "you should" not in md.lower()


def test_parse_cap_table():
    cap, safes = s.parse_cap_table("﻿name,cls,shares,invested\nFounder A,common,\"4,000,000\",0\nESOP,pool,500000,\n")
    assert cap[0].shares == 4_000_000 and cap[1].invested == 0 and safes == {}
    for bad in ("a,b\n1,2\n", "name,cls,shares,invested\nX,boss,1,0\n", "name,cls,shares,invested\nX,common,abc,0\n",
                "name,cls,shares,invested\n,common,1,0\n", ""):
        with pytest.raises(ValueError):
            s.parse_cap_table(bad)


def test_parse_cap_table_sample_layout():
    text = ("holder,class,shares,invested,valuation_cap,discount,note\nFounder A,common,4500000,0,,,\n"
            "Angel 1,safe,0,250000,6000000,0.2,\"post-money SAFE, converts later\"\n")
    cap, safes = s.parse_cap_table(text)
    assert cap[1].cls == "safe" and cap[1].invested == 250_000
    assert safes == {"Angel 1": {"valuation_cap": 6e6, "discount": 0.2}}


def test_parse_cap_table_preference_defaults():
    cap, _ = s.parse_cap_table("name,cls,shares,invested\nFounder A,common,100,0\nSeed,preferred,50,1000\n")
    assert cap[0].liq_pref_multiple == 0 and cap[1].liq_pref_multiple == 1.0
    cap, _ = s.parse_cap_table("name,cls,shares,invested,liq_pref_multiple,participating\nSeed,preferred,50,1000,2,yes\n")
    assert cap[0].liq_pref_multiple == 2.0 and cap[0].participating
    with pytest.raises(ValueError, match="invested"):
        s.parse_cap_table("name,cls,shares\nFounder A,common,100\n")


def test_duplicate_reason_refused_case_and_space_insensitive():
    log = s.add_decision(s.new_log(), "clause", "Participation", "negotiate", "Cap is above our plan")
    with pytest.raises(ValueError, match="already gave this exact reason for Participation"):
        s.add_decision(log, "clause", "Option pool", "accept", "  cap IS above   our plan ")
    assert s.add_decision(log, "clause", "Option pool", "negotiate", "Cap is above our plan")  # optional: not policed
    assert s.validate_reason("A different reason here", log) is None


def test_negotiate_markdown_has_calibration_and_cost():
    log = {**s.new_log(), "guesses": {"dilution_pts": 8, "payout_20m": 7.5e6, "runway_months": 18},
           "maths": {"dilution_pts": 12.5, "payout_20m": 6.5e6, "runway_months": 31}}
    log = s.add_decision(log, "clause", "Participation", "negotiate", "Cap is above our plan",
                         {"cost": "With the standard 1x non-participating preference, Founder A would receive more"})
    md = s.negotiate_markdown(log)
    assert "## Calibration" in md and "gap -4.5" in md and "gap -13.0" in md
    assert "Against the standard: With the standard 1x" in md


def test_gap_driver_names_the_term_between_guess_and_maths():
    # runway: raise gives 20 months, cash 11 more; a guess of 18 misses mostly the cash
    out = s.gap_driver(18.0, 0.0, [("the raise", 20.0), ("the cash", 31.0)])
    assert out["driver"] == "the cash" and out["share"] == pytest.approx(11.0)
    assert [p["share_of_gap"] for p in out["parts"]] == pytest.approx([2.0, 11.0])
    # payout path goes down from the no-round value; guess above the start: every step is inside the gap
    out = s.gap_driver(10.0, 9.0, [("stake", 7.5), ("pool", 7.0), ("pref", 6.0)])
    assert out["driver"] == "stake" and out["share"] == pytest.approx(1.5)
    # guess beyond the maths on the far side: no term explains it
    assert s.gap_driver(20.0, 0.0, [("stake", 9.0), ("pool", 12.0)])["driver"] is None
    assert s.gap_driver(5.0, 5.0, [])["driver"] is None


def test_decisions_table_lists_conflicts_and_clauses_only():
    log = s.add_decision(s.new_log(), "conflict", "ARR", "model_right", "Model has the audited ARR",
                         at="2026-12-09T10:00:00+00:00")
    log = s.add_decision(log, "clause", "Participation", "negotiate", "Uncapped is above our plan")
    log = s.add_decision(log, "whatif", "No participation", "propose", "Lead with this one in the call")
    rows = s.decisions_table(log)
    assert [r["Item"] for r in rows] == ["ARR", "Participation"]
    assert rows[0]["Your choice"] == "Model is right" and rows[0]["At (UTC)"] == "2026-12-09T10:00:00+00:00"
