import json
from pathlib import Path

from roundcheck.clauses import STANDARDS, compare
from roundcheck.types import Term

GOLD = json.loads((Path(__file__).parent.parent / "sample" / "gold.json").read_text(encoding="utf-8"))


def terms(kind):
    return [Term(**t) for t in GOLD["terms"][kind]]


def test_flags_capped_participation_with_neutral_text():
    diffs = {d.clause: d for d in compare(terms("term_sheet"))}
    p = diffs["Participation"]
    assert p.differs and p.page == 2
    assert "2.0M back" in p.what_changes and "6.0M" in p.what_changes
    assert not diffs["Liquidation preference"].differs
    assert not diffs["Anti-dilution"].differs
    assert not diffs["Founder vesting"].differs
    assert not diffs["Board composition"].differs


def test_standard_terms_are_not_flagged():
    std = [Term("investment_amount", 1_000_000), Term("liq_pref_multiple", 1.0), Term("participating", False),
           Term("anti_dilution", "broad_weighted"), Term("option_pool_post_pct", 0.10), Term("pro_rata", True),
           Term("board_seats_investor", 1), Term("founder_vesting_months", 48),
           Term("valuation_cap", 6_000_000), Term("mfn", False)]
    diffs = compare(std)
    assert len(diffs) == 9
    assert [d.clause for d in diffs if d.differs] == []


def test_safe_with_cap_discount_and_mfn_differs_from_yc_forms():
    diffs = {d.clause: d for d in compare(terms("safe"))}
    assert diffs["Valuation cap / discount"].differs
    assert diffs["MFN"].differs
    assert not diffs["Pro rata"].differs


def test_not_found_terms_are_skipped():
    assert compare([Term("participating", None, status="not_found")]) == []


def test_no_advice_and_every_standard_has_a_source():
    for s in STANDARDS.values():
        assert s["source"].startswith("https://") and len(s["standard"]) < 300
    for d in compare(terms("term_sheet") + terms("safe")):
        assert "should" not in d.what_changes.lower()


def test_cost_line_states_delta_at_each_exit_without_advice():
    from roundcheck.clauses import cost_line, standard_swap
    _, label = standard_swap("Participation")
    line = cost_line(label, "Founder A", [(2e6, 0.0), (5e6, 600_000), (20e6, -1_000)], 1.25)
    assert line.startswith("With the standard 1x non-participating preference, Founder A would receive the same at "
                           "a EUR 2M exit, EUR 600,000 more at a EUR 5M exit and EUR 1,000 less at a EUR 20M exit")
    assert "+1.25 pts" in line and "should" not in line.lower()


def test_rights_only_clauses_have_no_cost_model():
    from roundcheck.clauses import standard_swap
    for c in ("Pro rata", "MFN", "Board composition", "Founder vesting"):
        assert standard_swap(c) is None
    assert standard_swap("Valuation cap / discount (existing SAFE)") == standard_swap("Valuation cap / discount")
