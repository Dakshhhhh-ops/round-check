"""Run the goal agent on the sample company with a fixed list of goals, next to the fixed search without AI.

python scripts/eval_goals.py            # fixed search only, no network
python scripts/eval_goals.py --hosted   # the agent on the hosted free chain; each goal is asked once (about 3 to 5 calls)

A goal counts as reached only when code recalculates the package and it meets the target without touching a term the
founder ruled out. "size" is how many terms a package changes: fewer is an easier ask.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from roundcheck import goal as G  # noqa: E402
from roundcheck import whatif as W  # noqa: E402

GOALS = [
    "I want at least €7.3M if we sell for €20M, and the investor won't move on the valuation.",
    "How do I keep at least 36% of the company after this round?",
    "My goal is to walk away with at least 4M if we sell for 15M, without changing the amount we raise.",
    "We may only sell for 10M. I want at least 3M then, and the liquidation preference must stay.",
    "I need to own at least 35%, but the valuation won't move.",
    "I want at least 18M if we sell for 20M.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hosted", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    from roundcheck import llm
    from test_api import api, through_terms
    from web.backend.main import store
    keys = {p: llm._key(p, env, {}) for p, _, _, env in llm.PROVIDERS if env} if a.hosted else {}
    for *_, env in llm.PROVIDERS:
        os.environ.pop(env or "", None)  # the sample company itself is read without AI: only the goals use a model
    sid = through_terms()
    assert api("POST", sid, "/reveal").status_code == 200
    s = store.get(sid)
    cur, inst, holder = s._current()
    rows = []
    for q in GOALS:
        calls, t0 = [], time.time()
        kw = {"api_keys": {k: v for k, v in keys.items() if v}, "local_only": False}
        plan = W.plan(q, inst, cur, use_llm=a.hosted, call_log=calls, **(kw if a.hosted else {}))
        row = {"goal": q, "read_by": plan.source, "problems": plan.problems}
        if plan.goal:
            found = G.seek(plan.goal, s.compute, inst, cur, holder, use_llm=a.hosted, call_log=calls, **(kw if a.hosted else {}))
            bench = G.Bench(plan.goal, s.compute, inst, cur, holder)
            row |= {"read_as": G.describe_goal(plan.goal, holder), "keep": plan.goal.keep, "start": found["start"],
                    "found_by": found["source"], "steps": [asdict(x) for x in found["steps"]],
                    "packages": [{"changes": bench.text(o), "value": bench.value(o), "reached": bench.reached(o),
                                  "rule_broken": bool(set(o) & set(plan.goal.keep))} for o in found["packages"]],
                    "best": found["best"]}
        row |= {"calls": len(calls), "calls_ok": sum(c.ok for c in calls), "tokens": sum(c.prompt_tokens + c.completion_tokens for c in calls),
                "seconds": round(time.time() - t0, 1)}
        rows.append(row)
        print(f"- {q}\n  {row.get('read_as')} | keep {row.get('keep')} | {row.get('found_by')} | calls {row['calls_ok']}/{row['calls']} | {row['seconds']}s")
        for x in row.get("steps", []):
            print("   why:", x["why"])
            for t in x["tries"]:
                print("     ", t["changes"], t["value"] and round(t["value"], 3), "REACHED" if t["reached"] else t["refused"] or "no")
        for p in row.get("packages", []):
            print("   =>", p["changes"], round(p["value"], 3))
        if row.get("best"):
            print("   best:", row["best"])
    out = Path(a.out or ROOT / "eval" / f"results_goals_{'hosted' if a.hosted else 'fixed'}_{datetime.date.today()}.json")
    out.write_text(json.dumps({"date": str(datetime.date.today()), "mode": "hosted" if a.hosted else "fixed", "rows": rows}, indent=1,
                              ensure_ascii=False), encoding="utf-8")
    print("saved", out)


if __name__ == "__main__":
    main()
