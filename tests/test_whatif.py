"""What-if agent: planning (regex and a stubbed model), the grounding check, the repair round, and the tool runs."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from roundcheck import maths, whatif as W  # noqa: E402
from roundcheck.llm import LLMUnavailable  # noqa: E402
from roundcheck.types import Holder  # noqa: E402

CUR = {"pre_money_valuation": 8e6, "investment_amount": 2e6, "option_pool_post_pct": 0.12,
       "liq_pref_multiple": 1.0, "participating": True, "participation_cap_multiple": 3.0}
CAP = [Holder("Founder A", "common", 4.5e6), Holder("Founder B", "common", 4.5e6), Holder("Option pool", "pool", 1e6)]
EXITS = [5e6, 20e6]


def compute(over=None):
    t = {**CUR, **(over or {})}
    res = maths.priced_round(CAP, t["pre_money_valuation"], t["investment_amount"], t["option_pool_post_pct"],
                             t["liq_pref_multiple"], t["participating"], t["participation_cap_multiple"])
    return {"res": res, "table": maths.waterfall_table(res.post, EXITS)}


def changes(plan):
    return [{c.key: c.value for c in s.changes} for s in plan.scenarios]


def test_regex_reads_two_options_as_two_scenarios():
    p = W.plan("What if participation is capped at 2x, or we go 1x non-participating?", "priced", CUR, use_llm=False)
    assert changes(p) == [{"participation_cap_multiple": 2.0},
                          {"participating": False, "participation_cap_multiple": None, "liq_pref_multiple": 1.0}]


def test_regex_reads_pool_and_pre_money_in_one_scenario():
    p = W.plan("pool 8% and pre-money EUR 10M", "priced", CUR, use_llm=False)
    assert changes(p) == [{"option_pool_post_pct": 0.08, "pre_money_valuation": 10e6}]


def test_regex_safe_levers_and_unknown_question():
    p = W.plan("cap at 12M with no discount", "safe_post", {"valuation_cap": 10e6, "discount": 0.2}, use_llm=False)
    assert changes(p) == [{"discount": 0.0, "valuation_cap": 12e6}]
    empty = W.plan("is this a good deal?", "priced", CUR, use_llm=False)
    assert not empty.scenarios and "No term change found" in empty.problems[-1]


def test_verify_drops_ungrounded_unknown_and_out_of_range_changes():
    raw = {"scenarios": [{"name": "A", "changes": [
        {"key": "option_pool_post_pct", "value": 0.08, "from_question": "pool 8%"},
        {"key": "pre_money_valuation", "value": 20e6, "from_question": "a much higher valuation"},  # not in question
        {"key": "board_seats_investor", "value": 0, "from_question": "pool 8%"},                 # not a lever
        {"key": "liq_pref_multiple", "value": 9, "from_question": "pool 8%"},                    # out of range
    ]}, {"name": "B", "changes": [{"key": "valuation_cap", "value": 1e7, "from_question": "pool 8%"}]}],  # SAFE-only
        "cannot_model": ["drag-along"]}
    p = W.verify(raw, "What about a pool 8%?", "priced", CUR)
    assert changes(p) == [{"option_pool_post_pct": 0.08}]
    joined = " | ".join(p.problems)
    for bit in ("Not modelled: drag-along", "not in your question's words", "not a term Round Check can change",
                "outside the range", "does not apply"):
        assert bit in joined


def test_percent_written_as_whole_number_and_cap_turns_participation_on():
    p = W.verify({"scenarios": [{"name": "x", "changes": [
        {"key": "option_pool_post_pct", "value": 10, "from_question": "10% pool"},
        {"key": "participation_cap_multiple", "value": 2, "from_question": "capped at 2x"}]}]},
        "10% pool, capped at 2x", "priced", {**CUR, "participating": False})
    assert changes(p) == [{"option_pool_post_pct": 0.10, "participation_cap_multiple": 2.0, "participating": True}]


def test_model_plan_gets_one_repair_round(monkeypatch):
    answers = [
        {"scenarios": [{"name": "cap", "changes": [{"key": "participation_cap_multiple", "value": 2,
                                                    "from_question": "cap it at two times"}]}]},  # paraphrase: rejected
        {"scenarios": [{"name": "cap", "changes": [{"key": "participation_cap_multiple", "value": 2,
                                                    "from_question": "capped at 2x"}]}]},
    ]
    seen = []

    def fake(system, user, schema, purpose, **kw):
        seen.append(purpose)
        return answers[len(seen) - 1], None

    monkeypatch.setattr(W, "chat_json", fake)
    p = W.plan("What if participation is capped at 2x?", "priced", CUR)
    assert seen == ["whatif_plan", "whatif_repair"]
    assert p.source == "llm+repair" and changes(p) == [{"participation_cap_multiple": 2.0}]


def test_no_model_falls_back_to_rules(monkeypatch):
    def down(*a, **k):
        raise LLMUnavailable("none")

    monkeypatch.setattr(W, "chat_json", down)
    p = W.plan("pool 8%", "priced", CUR)
    assert p.source == "regex" and changes(p) == [{"option_pool_post_pct": 0.08}]
    assert "No AI model answered" in p.problems[0]


def test_run_uses_the_maths_and_reports_deltas():
    base = compute()
    sc = [W.Scenario("non-part", [W.Change("participating", False, ""), W.Change("participation_cap_multiple", None, "")]),
          W.Scenario("bad", [W.Change("pre_money_valuation", -1.0, "")])]
    rows = W.run(sc, compute, base, "Founder A", EXITS)
    good, bad = rows
    direct = compute({"participating": False, "participation_cap_multiple": None})
    assert good["payouts"][20e6] == pytest.approx(next(r for r in direct["table"] if r["exit"] == 20e6)["Founder A"])
    assert good["payout_deltas"][20e6] > 0  # dropping participation leaves more for common
    assert good["ownership_delta_pts"] == pytest.approx(0.0)
    assert "error" in bad and "positive" in bad["error"]
    assert "EUR +" in W.effect_line(good, "Founder A") and "Could not be calculated" in W.effect_line(bad, "Founder A")


def test_sensitivity_is_sorted_by_effect_and_skips_moves_that_do_not_apply():
    rows = W.sensitivity(compute, compute(), "priced", CUR, "Founder A", 20e6)
    names = [r["name"] for r in rows]
    assert "1x preference" not in names  # already 1x
    assert set(names) == {"Pre-money 20% higher", "Option pool 5 points smaller", "Non-participating",
                          "Participation capped at 2x"}
    effects = [abs(r["payout_deltas"][20e6]) for r in rows]
    assert effects == sorted(effects, reverse=True)
