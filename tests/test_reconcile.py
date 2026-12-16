import json
from pathlib import Path

import pytest

from roundcheck.reconcile import reconcile, unchecked
from roundcheck.types import Claim, Fact, Term

GOLD = json.loads((Path(__file__).parent.parent / "sample" / "gold.json").read_text(encoding="utf-8"))
CLAIMS = [Claim(**c) for c in GOLD["claims"]]
FACTS = [Fact(**f) for f in GOLD["facts"]]
TERMS = [Term(**t) for t in GOLD["terms"]["term_sheet"]]


def test_finds_every_planted_conflict():
    found = {c.metric: c for c in reconcile(CLAIMS, FACTS, TERMS)}
    assert set(found) == {g["metric"] for g in GOLD["conflicts"]}
    for g in GOLD["conflicts"]:
        c = found[g["metric"]]
        assert c.deck_value == g["deck_value"]
        assert c.model_value == pytest.approx(g["model_value"])
        assert c.severity == g["severity"]
        assert c.deck_quote == g["deck_quote"] and c.deck_page == g["deck_page"]
        assert c.model_cell == g["model_cell"]
    for metric in GOLD["no_conflict"]:
        assert metric not in found


def test_runway_explanation_shows_arithmetic_with_cells():
    runway = next(c for c in reconcile(CLAIMS, FACTS, TERMS) if c.metric == "runway_months")
    for part in ("1,100,000", "Summary!B2", "2,000,000", "Summary!B3", "31.0 months"):
        assert part in runway.explanation


def test_arr_falls_back_to_mrr_times_12():
    facts = [f for f in FACTS if f.metric != "arr"]
    arr = next(c for c in reconcile(CLAIMS, facts, TERMS) if c.metric == "arr")
    assert arr.model_value == 456_000 and "x 12" in arr.explanation


def test_tolerance_and_severity():
    facts = [Fact("cash", 1_000_000, "EUR", "Summary!B2")]
    claim = lambda v: [Claim("cash", v, "EUR", "q", 1)]
    assert reconcile(claim(1_040_000), facts, []) == []
    assert reconcile(claim(1_100_000), facts, [])[0].severity == "medium"
    assert reconcile(claim(1_300_000), facts, [])[0].severity == "high"


def test_missing_data_is_unchecked_not_a_conflict():
    facts = [f for f in FACTS if f.metric != "monthly_burn"]
    conflicts = {c.metric for c in reconcile(CLAIMS, facts, [])}
    assert "runway_months" not in conflicts and "raise_amount" not in conflicts
    assert {"runway_months", "raise_amount", "monthly_burn"} <= set(unchecked(CLAIMS, facts, []))
    assert unchecked(CLAIMS, FACTS, TERMS) == []


def test_deck_mrr_claim_checked_against_model_arr():
    from roundcheck.reconcile import reconcile
    from roundcheck.types import Claim, Fact
    out = reconcile([Claim("mrr", 50_000, "EUR", "MRR of €50k", 3)], [Fact("arr", 456_000, "EUR", "Summary!B5")], [])
    assert len(out) == 1 and abs(out[0].model_value - 38_000) < 1e-6


def test_runway_conflict_shows_deck_implied_burn_and_basis():
    # deck: (cash 1.2M + raise 2.5M) / 18 months = 205,556 a month vs model burn 100,000; raise 2.5M vs 2.0M.
    runway = next(c for c in reconcile(CLAIMS, FACTS, TERMS) if c.metric == "runway_months")
    assert runway.basis_differs
    assert "205,556" in runway.context and "100,000 (Summary!B3)" in runway.context
    assert "2,500,000" in runway.context and "Basis differs" in runway.context
    assert all(not c.context for c in reconcile(CLAIMS, FACTS, TERMS) if c.metric != "runway_months")
