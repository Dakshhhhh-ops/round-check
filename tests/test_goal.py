"""Goal agent: reading the goal, the guard rails around the model's experiments, the loop, and the fixed search."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from roundcheck import goal as G, whatif as W  # noqa: E402
from roundcheck.llm import LLMUnavailable  # noqa: E402
from tests.test_whatif import CUR, compute  # noqa: E402

PRICED = W.FOR_INSTRUMENT["priced"]
QUESTION = "I want at least 7.5M if we sell for 20M, and the investor won't move on the valuation"


def goal(q, **kw):
    return W.plan(q, "priced", CUR, use_llm=False, **kw).goal


def seek(g, answers=None, monkeypatch=None):
    seen = []
    if answers is not None:
        def fake(system, user, schema, purpose, **kw):
            seen.append((system, user))
            a = answers[len(seen) - 1]
            if isinstance(a, Exception):
                raise a
            return a, None
        monkeypatch.setattr(G, "chat_json", fake)
    return G.seek(g, compute, "priced", CUR, "Founder A", use_llm=answers is not None), seen


@pytest.mark.parametrize("q,metric,target,sale,keep", [
    (QUESTION, "payout", 7.5e6, 20e6, ["pre_money_valuation"]),
    ("How do I keep at least 37% of the company?", "ownership", 0.37, None, []),
    ("My goal is €9,000,000 at a €30M exit without changing the pool.", "payout", 9e6, 30e6, ["option_pool_post_pct"]),
    ("my goal: 7M at sale of 20M but keep participation", "payout", 7e6, 20e6, ["participating"]),
    ("walk away with at least $8M if acquired for $20M", "payout", 8e6, 20e6, []),
    ("If we sell for 30M I want at least 12M", "payout", 12e6, 30e6, []),
    ("For a 20M € sale, my goal is 8M", "payout", 8e6, 20e6, []),
    ("I need at least 8M for me", "payout", 8e6, 20e6, []),
])
def test_rules_read_a_goal(q, metric, target, sale, keep):
    g = goal(q)
    assert (g.metric, g.target, g.exit, g.keep) == (metric, pytest.approx(target), sale, keep)


@pytest.mark.parametrize("q", ["What if we keep the pool at 8%?", "pool 8%", "What if participation is capped at 2x, or 1x non-participating?"])
def test_a_change_is_not_read_as_a_goal(q):
    p = W.plan(q, "priced", CUR, use_llm=False)
    assert p.goal is None and p.scenarios


def test_a_number_the_founder_did_not_write_is_refused():
    raw = {"metric": "payout", "target": 8e6, "exit": 20e6, "from_question": "at least 7.5M"}
    with pytest.raises(ValueError, match="not one you wrote"):
        G.verify_goal(raw, QUESTION, PRICED)
    g = G.verify_goal({**raw, "target": 7.5e6, "exit": 99e6}, QUESTION, PRICED)
    assert g.exit == 20e6 and g.exit_assumed  # an invented sale price becomes the stated default


def test_the_loop_feeds_results_back_and_returns_only_what_code_confirms(monkeypatch):
    out, seen = seek(goal(QUESTION), [
        {"why": "Participation costs most, so I look there first.", "experiments": [
            {"tool": "try", "changes": [{"key": "participation_cap_multiple", "value": 2.5}]},
            {"tool": "try", "changes": [{"key": "option_pool_post_pct", "value": 0.11}]},
            {"tool": "try", "changes": [{"key": "pre_money_valuation", "value": 12e6}]}]},
        {"why": "That gives 9M, so stop.", "experiments": [{"tool": "find_smallest", "key": "investment_amount"}]},
        {"why": "", "experiments": [], "done": True}], monkeypatch)
    first, second = out["steps"]
    assert [t.reached for t in first.tries] == [True, False, False]
    assert "must not change" in first.tries[2].refused  # off limits, whatever the model thinks
    assert "GOAL REACHED" in seen[1][1] and "refused" in seen[1][1]
    assert first.why and second.why == ""  # a number code never gave it is not shown
    assert out["source"] == "agent" and len(seen) == 3
    assert {"participation_cap_multiple": 2.5} in out["packages"]
    bench = G.Bench(goal(QUESTION), compute, "priced", CUR, "Founder A")
    assert all(bench.reached(p) and "pre_money_valuation" not in p for p in out["packages"])


def test_an_ask_larger_than_needed_is_cut_down(monkeypatch):
    out, _ = seek(goal("at least 37% of the company is my goal, I want to own it"), [
        {"why": "x", "experiments": [{"tool": "try", "changes": [{"key": "pre_money_valuation", "value": 20e6},
                                                                  {"key": "participating", "value": False}]}]},
        {"done": True, "experiments": []}], monkeypatch)
    (pack,) = out["packages"]
    assert set(pack) == {"pre_money_valuation"}  # participation does not change ownership
    bench = G.Bench(goal("my goal is to own 37%"), compute, "priced", CUR, "Founder A")
    assert bench.reached(pack) and not bench.reached({"pre_money_valuation": pack["pre_money_valuation"] - 1e5})


def test_budget_repeats_and_nonsense(monkeypatch):
    same = {"why": "again", "experiments": [{"tool": "try", "changes": [{"key": "option_pool_post_pct", "value": 0.11}]}]}
    out, seen = seek(goal(QUESTION), [same] * 9, monkeypatch)
    assert len(seen) == 2 and out["source"] == "fixed" and out["packages"]  # a repeat ends the loop, rules take over
    odd = [{"experiments": [{"tool": "buy", "key": 3}, "x", {"tool": "try", "changes": [{"key": "board", "value": 1}]}]}] * 9
    out, seen = seek(goal(QUESTION), odd, monkeypatch)
    assert len(seen) == G.MAX_STEPS and all(t.refused for s in out["steps"] for t in s.tries)


def test_model_lost_half_way_keeps_its_steps(monkeypatch):
    out, _ = seek(goal(QUESTION), [{"why": "", "experiments": [{"tool": "find_smallest", "key": "participation_cap_multiple"}]},
                                   LLMUnavailable("429")], monkeypatch)
    assert out["source"] == "agent" and len(out["steps"]) == 1 and out["packages"]


def test_fixed_search_already_there_and_out_of_reach():
    out, _ = seek(goal(QUESTION))
    assert out["source"] == "fixed" and out["packages"] and all(len(p) <= 2 for p in out["packages"])
    assert seek(goal("at least 3M is my goal"))[0]["packages"] == []
    far, _ = seek(goal("my goal is 19M if we sell for 20M"))
    assert not far["packages"] and far["best"]["value"] < 19e6


def test_safe_round_uses_safe_terms():
    from roundcheck import maths
    from tests.test_whatif import CAP, EXITS
    cur = {"valuation_cap": 6e6, "discount": 0.2, "investment_amount": 5e5}

    def comp(over=None):
        t = {**cur, **(over or {})}
        res = maths.priced_round(CAP, t["valuation_cap"], t["investment_amount"], 0.0, 1.0, False, None)
        return {"res": res, "table": maths.waterfall_table(res.post, EXITS)}
    g = W.plan("My goal is to own at least 42%", "safe_post", cur, use_llm=False).goal
    out = G.seek(g, comp, "safe_post", cur, "Founder A", use_llm=False)
    assert out["packages"] and set(out["packages"][0]) == {"valuation_cap"}


def test_a_ruled_out_term_does_not_move_through_another_one(monkeypatch):
    """Removing participation removes its cap, and a 1x cap removes participation: neither may slip past the founder's rule."""
    cap, part = "participation_cap_multiple", "participating"
    for keep in ([cap], [part], [cap, "pre_money_valuation"], [part, "pre_money_valuation"]):
        for target in (6.8e6, 7.1e6, 7.4e6, 8e6, 19e6):
            out, _ = seek(G.Goal("payout", target, "q", 20e6, keep=keep))
            assert not any(set(p) & set(keep) for p in out["packages"]), (keep, target)
            assert not any((p.get(cap) or 9) <= 1 for p in out["packages"] if part in keep), (keep, target)
            assert not (out["best"] and cap in keep and "No participation" in out["best"]["changes"])
    for keep, change, why in ((cap, {"key": part, "value": False}, "the cap must stay"),
                              (part, {"key": cap, "value": 1}, "participation must stay")):
        out, seen = seek(G.Goal("payout", 7.3e6, "q", 20e6, keep=[keep]), [  # the model asks for it anyway
            {"why": "", "experiments": [{"tool": "try", "changes": [change]}, {"tool": "find_smallest", "key": part}]},
            {"done": True, "experiments": []}], monkeypatch)
        assert why in out["steps"][0].tries[0].refused and out["steps"][0].tries[1].refused
