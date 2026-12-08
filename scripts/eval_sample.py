"""Score the pipeline on the synthetic sample against sample/gold.json and time it.

python scripts/eval_sample.py            # regex only, no network, no key
python scripts/eval_sample.py --local    # LLM extraction on local Ollama (qwen3:8b); prints the call/token log
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from roundcheck import llm, maths  # noqa: E402
from roundcheck.extract import extract_claims, extract_terms  # noqa: E402
from roundcheck.parse import pdf_pages, read_model  # noqa: E402
from roundcheck.reconcile import reconcile  # noqa: E402
from roundcheck.clauses import compare  # noqa: E402
from roundcheck.types import Holder  # noqa: E402

SAMPLE = ROOT / "sample"
GOLD = json.loads((SAMPLE / "gold.json").read_text(encoding="utf-8"))
EXITS = [5e6, 10e6, 20e6, 50e6, 100e6]


def same(a, b) -> bool:
    if isinstance(b, bool) or isinstance(a, bool) or isinstance(b, str):
        return a == b
    return a is not None and abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))


def score_terms(found, gold):
    """(correct, wrong, missed, spurious): spurious = a value for a key gold lists as absent."""
    want = {t["key"]: t["value"] for t in gold}
    got = {t.key: t.value for t in found if t.value is not None and t.status != "not_found"}
    correct = [k for k in want if k in got and same(got[k], want[k])]
    wrong = [f"{k}: got {got[k]!r}, gold {want[k]!r}" for k in want if k in got and not same(got[k], want[k])]
    missed = [k for k in want if k not in got]
    spurious = [f"{k}={got[k]!r}" for k in got if k not in want]
    return correct, wrong, missed, spurious


def values(terms) -> dict:
    return {t.key: t.value for t in terms if t.value is not None and t.status != "not_found"}


def run_maths(sv: dict, tv: dict, facts):
    """SAFE converts at the cap price (as in gold), then the priced round, waterfall and runway."""
    rows = list(csv.DictReader(open(SAMPLE / "cap_table.csv", encoding="utf-8")))
    cap = [Holder(r["holder"], r["class"], float(r["shares"])) for r in rows if r["class"] != "safe"]
    safe = maths.convert_post_money_safe(cap, sv["investment_amount"], sv["valuation_cap"], investor_name="Angel 1")
    rnd = maths.priced_round(safe.post, tv["pre_money_valuation"], tv["investment_amount"], tv["option_pool_post_pct"],
                             tv.get("liq_pref_multiple", 1.0), bool(tv.get("participating")),
                             tv.get("participation_cap_multiple"))
    table = maths.waterfall_table(rnd.post, EXITS)
    f = {x.metric: x.value for x in facts}
    runway = maths.runway_months(f["cash"], tv["investment_amount"], f["monthly_burn"])
    return rnd, table, runway


def main(local: bool) -> int:
    kw = {"use_llm": local, "local_only": True} if local else {"use_llm": False}
    t0 = time.perf_counter()
    ts_pages, safe_pages, deck_pages = (pdf_pages(SAMPLE / n) for n in ("term_sheet.pdf", "safe.pdf", "deck.pdf"))
    facts = read_model(SAMPLE / "model.xlsx")
    t1 = time.perf_counter()
    ts_terms, safe_terms = extract_terms(ts_pages, **kw), extract_terms(safe_pages, **kw)
    claims = extract_claims(deck_pages, **kw)
    t2 = time.perf_counter()
    try:  # maths straight on unconfirmed extraction, as if the founder skipped gate 1
        raw = run_maths(values(safe_terms), values(ts_terms), facts)
    except (ValueError, KeyError, TypeError) as e:
        raw = f"refused: {type(e).__name__}: {e}"
    # maths on the values a founder would confirm at gate 1 (= gold terms)
    rnd, table, runway = run_maths(*({t["key"]: t["value"] for t in GOLD["terms"][k]} for k in ("safe", "term_sheet")),
                                   facts)
    conflicts = reconcile(claims, facts, ts_terms)
    diffs = compare(ts_terms) + compare(safe_terms)
    t3 = time.perf_counter()

    print(f"mode: {'LLM on local Ollama ' + llm.OLLAMA_MODEL if local else 'regex only (use_llm=False)'}")
    print(f"time: parse {t1 - t0:.3f}s, extract {t2 - t1:.3f}s, maths+reconcile+clauses {t3 - t2:.3f}s, "
          f"total {t3 - t0:.3f}s")

    total_ok = total = 0
    for name, found in (("term_sheet", ts_terms), ("safe", safe_terms)):
        c, w, m, s = score_terms(found, GOLD["terms"][name])
        total_ok, total = total_ok + len(c), total + len(GOLD["terms"][name])
        print(f"terms {name}: {len(c)}/{len(GOLD['terms'][name])} correct; wrong {w}; missed {m}; extra {s}")
    print(f"terms overall: {total_ok}/{total} correct")

    gold_claims = {(c["metric"], c["value"]) for c in GOLD["claims"]}
    got_claims = {(c.metric, c.value) for c in claims}
    print(f"deck claims: {len(gold_claims & got_claims)}/{len(gold_claims)} correct; "
          f"extra {sorted(got_claims - gold_claims)}")

    planted = {c["metric"]: c for c in GOLD["conflicts"]}
    hits = [c for c in conflicts if c.metric in planted and same(c.model_value, planted[c.metric]["model_value"])
            and c.severity == planted[c.metric]["severity"]]
    false_pos = [c.metric for c in conflicts if c.metric not in planted]
    print(f"conflicts: {len(hits)}/{len(planted)} planted found (value and severity match); "
          f"false positives {false_pos}")

    g = GOLD["maths"]
    checks = {
        "price per share": same(round(rnd.price_per_share, 6), g["priced_round"]["price_per_share"]),
        "new pool shares": abs(rnd.new_pool_shares - g["priced_round"]["new_pool_shares"]) < 0.01,
        "Founder A after round": abs(rnd.ownership_after["Founder A"] - g["priced_round"]["founder_a_after_round"]) < 1e-6,
        "investor payouts x5": all(abs(r["Investor 1"] - g["waterfall"]["investor_payouts"][str(int(r["exit"]))]) < 0.01
                                   for r in table),
        "runway with round": same(runway, g["runway"]["with_round_months"]),
    }
    print(f"maths on unconfirmed extracted terms: {raw if isinstance(raw, str) else 'ran'}")
    print(f"maths on confirmed terms vs gold: {sum(checks.values())}/{len(checks)} match " +
          ", ".join(f"{k}={'ok' if ok else 'FAIL'}" for k, ok in checks.items()))
    print(f"clause diffs: {len(diffs)} shown, {sum(d.differs for d in diffs)} differ from the standard: "
          + ", ".join(d.clause for d in diffs if d.differs))

    if local:
        print("call log:")
        for c in llm.CALL_LOG:
            print(f"  {c.provider} {c.model} {c.purpose}: prompt {c.prompt_tokens}, completion {c.completion_tokens}, "
                  f"ok={c.ok} {c.error[:120]}")
        ok = [c for c in llm.CALL_LOG if c.ok]
        print(f"  total: {len(llm.CALL_LOG)} calls ({len(ok)} ok), "
              f"{sum(c.prompt_tokens for c in llm.CALL_LOG)} prompt + "
              f"{sum(c.completion_tokens for c in llm.CALL_LOG)} completion tokens")
    return 0


if __name__ == "__main__":
    sys.exit(main("--local" in sys.argv))
