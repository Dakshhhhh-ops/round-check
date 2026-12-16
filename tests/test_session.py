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
    ("conflict", "deck_right", "deck uses newer numbers", None),
    ("conflict", "deck_right", "deck uses newer numbers", {"model_cell_to_fix": "C7"}),
    ("nope", "accept", "long enough reason", None),
])
def test_add_decision_rejects(kind, choice, reason, extra):
    with pytest.raises(ValueError):
        s.add_decision(s.new_log(), kind, "x", choice, reason, extra)


def test_deck_right_with_cell_ok():
    log = s.add_decision(s.new_log(), "conflict", "runway_months", "deck_right", "deck uses newer numbers",
                         {"model_cell_to_fix": "Summary!C9"})
    assert log["decisions"][0]["model_cell_to_fix"] == "Summary!C9"


def test_lock_guesses():
    g = s.lock_guesses("Founder A", 8, 5_000_000, 18, at="t")
    assert g == {"holder": "Founder A", "dilution_pts": 8.0, "payout_20m": 5e6, "runway_months": 18.0, "locked_at": "t"}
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
    assert s.validate_reason("A different reason here", log) is None


def test_acknowledge_matching_is_logged_once_with_time():
    log = s.acknowledge_matching(s.new_log(), ["Pro rata", "Founder vesting"], at="t1")
    assert s.acknowledged(log) and s.decided(log, "clause") == set()
    md = s.negotiate_markdown(log)
    assert "Matches the public standard (acknowledged t1)" in md and "- Founder vesting" in md


def test_negotiate_markdown_has_calibration_and_cost():
    log = {**s.new_log(), "guesses": {"dilution_pts": 8, "payout_20m": 7.5e6, "runway_months": 18},
           "maths": {"dilution_pts": 12.5, "payout_20m": 6.5e6, "runway_months": 31}}
    log = s.add_decision(log, "clause", "Participation", "negotiate", "Cap is above our plan",
                         {"cost": "With the standard 1x non-participating preference, Founder A would receive more"})
    md = s.negotiate_markdown(log)
    assert "## Calibration" in md and "gap -4.5" in md and "gap -13.0" in md
    assert "Against the standard: With the standard 1x" in md
