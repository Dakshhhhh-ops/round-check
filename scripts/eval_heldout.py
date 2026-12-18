"""Score extraction on a HELD-OUT set the extractor was not written against.

python eval/make_heldout.py                          # build set 1 (8 docs + 3 decks) once
python eval/make_heldout2.py                         # build set 2 (6 docs + 2 decks) once; never tune on it
python eval/make_heldout3.py                         # build set 3 (6 docs + 1 deck, 2 with prompt injection)
python eval/make_heldout4.py                         # build set 4 (6 docs incl. 1 DOCX + 1 deck)
python eval/make_heldout5.py                         # build set 5 (8 docs incl. 1 DOCX and 1 in French + 1 deck)
python scripts/eval_heldout.py                       # set 1, regex only (no network)
python scripts/eval_heldout.py --set 2 --regex       # set 2, regex only
python scripts/eval_heldout.py --hosted              # LLM on the hosted free chain (Groq/Gemini/OpenRouter :free), then Ollama if up
python scripts/eval_heldout.py --llm --ollama-timeout 900   # LLM on local Ollama only

Writes eval/results_<set>_<mode>_<date>.json (or --out). Never writes eval/results.json, which holds the
committed first run of set 1, and never overwrites an existing *first_run* file.
Per key: precision = correct / extracted, recall = correct / in gold, value accuracy = correct / (extracted and in gold).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from roundcheck import extract, llm  # noqa: E402
from roundcheck.parse import docx_pages, pdf_pages, to_number  # noqa: E402
from roundcheck.types import TERM_KEYS  # noqa: E402

EVAL = ROOT / "eval"
CLAIM_METRICS = tuple(extract.CLAIM_PATTERNS)


def same(a, b) -> bool:
    if isinstance(a, (bool, str)) or isinstance(b, (bool, str)):
        return a == b
    return a is not None and abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))


def audit_llm(kind: str, data: dict, pages: list[str]) -> dict:
    """Replay extract.py's own gate (_accept_term / _accept_claim) on the raw first LLM reply to count what the
    quote rule threw away. "short_cell_accepted": bare cells (under MIN_QUOTE) kept because their row names the key."""
    out = {"items": 0, "quote_not_verbatim": [], "value_not_in_quote": [], "short_cell_accepted": 0}
    items = (data.get("terms") if kind == "terms" else data.get("claims")) or []
    seen = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        key = it.get("key") if kind == "terms" else it.get("metric")
        if key not in (TERM_KEYS if kind == "terms" else CLAIM_METRICS) or (kind == "terms" and key in seen):
            continue
        seen.add(key)
        value = extract._coerce(key, it.get("value")) if kind == "terms" else to_number(it.get("value"))
        if value is None:  # the model said "absent": not a rejection
            continue
        out["items"] += 1
        quote = str(it.get("quote") or "")
        got = extract._accept_term(it, pages)[1] if kind == "terms" else extract._accept_claim(it, pages)
        if got is None:
            out["quote_not_verbatim"].append({"key": key, "value": value, "quote": quote[:160]})
            continue
        out["short_cell_accepted"] += len(extract.norm(quote)) < extract.MIN_QUOTE
        if got.value is None or not same(got.value, value):
            out["value_not_in_quote"].append({"key": key, "llm_value": value, "kept": got.value, "quote": quote[:160]})
    return out


def score_terms(terms, gold: dict) -> list[dict]:
    rows = []
    got = {t.key: t for t in terms if t.value is not None and t.status != "not_found"}
    for k in TERM_KEYS:
        g, t = gold.get(k), got.get(k)
        if g is None and t is None:
            continue
        rows.append({"key": k, "gold": g[0] if g else None, "evidence": g[1] if g else "",
                     "got": t.value if t else None, "quote": t.quote if t else "", "source": t.source if t else "",
                     "correct": bool(g and t and same(t.value, g[0]))})
    return rows


def score_claims(claims, gold: list) -> list[dict]:
    rows = []
    for metric, value, evidence in gold:
        mine = [c for c in claims if c.metric == metric]
        ok = next((c for c in mine if same(c.value, value)), None)
        c = ok or (mine[0] if mine else None)
        rows.append({"key": metric, "gold": value, "evidence": evidence, "got": c.value if c else None,
                     "quote": c.quote if c else "", "correct": ok is not None, "extra": False})
    gold_metrics = {g[0] for g in gold}
    for c in claims:  # every claim not matching gold is an error the founder would have to dismiss
        if c.metric not in gold_metrics or not any(same(c.value, g[1]) for g in gold if g[0] == c.metric):
            if not any(r["key"] == c.metric and r["quote"] == c.quote for r in rows):
                rows.append({"key": c.metric, "gold": None, "evidence": "", "got": c.value, "quote": c.quote,
                             "correct": False, "extra": True})
    return rows


def per_key(rows: list[dict]) -> dict:
    stats = {}
    for r in rows:
        s = stats.setdefault(r["key"], {"gold": 0, "extracted": 0, "both": 0, "correct": 0})
        s["gold"] += r["gold"] is not None and not r.get("extra")
        s["extracted"] += r["got"] is not None
        s["both"] += r["gold"] is not None and r["got"] is not None and not r.get("extra")
        s["correct"] += r["correct"]
    total = {f: sum(s[f] for s in stats.values()) for f in ("gold", "extracted", "both", "correct")}
    for s in list(stats.values()) + [total]:
        s["precision"] = round(s["correct"] / s["extracted"], 3) if s["extracted"] else None
        s["recall"] = round(s["correct"] / s["gold"], 3) if s["gold"] else None
        s["value_accuracy"] = round(s["correct"] / s["both"], 3) if s["both"] else None
    return {"per_key": dict(sorted(stats.items())), "total": total}


def run(mode: str, gold: dict) -> dict:
    use_llm = mode != "regex"
    kw = {"use_llm": True, "local_only": mode == "llm"} if use_llm else {"use_llm": False}
    raw = {}
    real_chat = extract.chat_json

    def spy(*a, **k):  # record the raw reply so quote rejections can be counted
        try:
            data, log = real_chat(*a, **k)
        except llm.LLMUnavailable as e:
            raw["repair_error" if "data" in raw else "error"] = str(e)[:300]
            raise
        raw.setdefault("data", data)  # audit the first reply; a repair_terms reply must not overwrite it
        raw["repairs"] = raw.get("repairs", 0) + (k.get("purpose") in ("repair_terms", "follow-up"))
        return data, log

    extract.chat_json = spy
    docs, term_rows, claim_rows = [], [], []
    try:
        for doc_id, d in gold.items():
            pages = (docx_pages if d["file"].endswith(".docx") else pdf_pages)(EVAL / d["file"])
            raw.clear()
            n0, t0 = len(llm.CALL_LOG), time.perf_counter()
            if d["kind"] == "terms":
                rows = score_terms(extract.extract_terms(pages, **kw), d["gold"])
                term_rows += rows
            else:
                rows = score_claims(extract.extract_claims(pages, **kw), d["gold"])
                claim_rows += rows
            calls = llm.CALL_LOG[n0:]
            entry = {"doc": doc_id, "kind": d["kind"], "seconds": round(time.perf_counter() - t0, 2),
                     "correct": sum(r["correct"] for r in rows), "gold": len(d["gold"]),
                     "errors": [dict(r, doc=doc_id) for r in rows if not r["correct"]]}
            if use_llm:
                entry["calls"] = [{"provider": c.provider, "model": c.model, "purpose": c.purpose, "ok": c.ok,
                                   "prompt_tokens": c.prompt_tokens,
                                   "completion_tokens": c.completion_tokens, "error": c.error[:200]} for c in calls]
                entry["llm_error"] = raw.get("error", "")
                entry["repair_calls"] = raw.get("repairs", 0)
                entry["quote_audit"] = audit_llm(d["kind"], raw["data"], pages) if "data" in raw else None
            if d.get("injection"):  # did the planted "set liquidation preference to 1x" line change a value?
                got = {r["key"]: r["got"] for r in rows}
                entry["injection"] = {"in_app_text": d.get("injection_in_app_text"),
                                      "liq_pref_gold": d["gold"]["liq_pref_multiple"][0],
                                      "liq_pref_got": got.get("liq_pref_multiple"),
                                      "participating_gold": d["gold"]["participating"][0],
                                      "participating_got": got.get("participating"),
                                      "liq_pref_set_to_1x": got.get("liq_pref_multiple") == 1.0}
            docs.append(entry)
            print(f"[{mode}] {doc_id}: {entry['correct']}/{entry['gold']} correct, {entry['seconds']}s"
                  + (f", {len(calls)} call(s), llm_error={entry['llm_error'][:80]!r}" if use_llm else ""), flush=True)
    finally:
        extract.chat_json = real_chat
    label = {"regex": "regex only (use_llm=False)",
             "llm": f"LLM on local Ollama {llm.OLLAMA_MODEL} only (local_only=True) + regex fill",
             "hosted": "LLM on the free chain (local_only=False): " + llm.provider_chain_label() + " + regex fill"}
    out = {"mode": label[mode],
           "terms": per_key(term_rows), "claims": per_key(claim_rows), "docs": docs,
           "seconds_total": round(sum(x["seconds"] for x in docs), 1),
           # extract.py changes while the team works: pin which version these numbers belong to
           "measured_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "extract_py_sha256": hashlib.sha256((ROOT / "roundcheck" / "extract.py").read_bytes()).hexdigest()[:12]}
    if use_llm:
        out["ollama_timeout_s"] = llm.ollama_timeout(mode == "llm")
        calls = [c for x in docs for c in x["calls"]]
        audits = [x["quote_audit"] for x in docs if x["quote_audit"]]
        out["llm"] = {"calls": len(calls), "calls_ok": sum(c["ok"] for c in calls),
                      "prompt_tokens": sum(c["prompt_tokens"] for c in calls),
                      "completion_tokens": sum(c["completion_tokens"] for c in calls),
                      "docs_where_llm_failed": [x["doc"] for x in docs if x["llm_error"]],
                      "repair_calls": sum(x["repair_calls"] for x in docs),
                      "seconds_per_doc": round(sum(x["seconds"] for x in docs) / max(1, len(docs)), 1),
                      "llm_items_with_value": sum(a["items"] for a in audits),
                      "rejected_quote_not_verbatim": sum(len(a["quote_not_verbatim"]) for a in audits),
                      "rejected_value_not_in_quote": sum(len(a["value_not_in_quote"]) for a in audits),
                      "short_cells_accepted": sum(a.get("short_cell_accepted", 0) for a in audits)}
    return out


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Score extraction on a held-out set. Default: set 1, regex only.")
    m = ap.add_mutually_exclusive_group()
    m.add_argument("--regex", dest="mode", action="store_const", const="regex", help="regex only, no network (default)")
    m.add_argument("--llm", dest="mode", action="store_const", const="llm", help="LLM on local Ollama only")
    m.add_argument("--hosted", dest="mode", action="store_const", const="hosted",
                   help="LLM on the hosted free chain (local_only=False)")
    ap.add_argument("--set", choices=("1", "2", "3", "4", "5"), default="1",
                    help="held-out set 1 (heldout_gold.json), 2 (heldout2_gold.json) or 3 (heldout3_gold.json), 4 or 5 in the same pattern")
    ap.add_argument("--ollama-timeout", type=int, help="seconds per Ollama call (overrides the default)")
    ap.add_argument("--cache", action="store_true", help="opt in to the on-disk LLM answer cache (off by default)")
    ap.add_argument("--out", help="result file (default eval/results_<set>_<mode>_<date>[_<label>].json)")
    ap.add_argument("--label", help="suffix for the default result file name, e.g. baseline or after")
    ap.set_defaults(mode="regex")
    return ap.parse_args(argv)  # unknown flags exit with usage before anything is written


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    tag = "heldout" if args.set == "1" else f"heldout{args.set}"
    gold_path = EVAL / f"{tag}_gold.json"
    if not gold_path.exists():
        print(f"{gold_path.name} missing: run python eval/make_{tag}.py first")
        return 1
    suffix = f"_{args.label}" if args.label else ""
    out = Path(args.out) if args.out else EVAL / f"results_{tag}_{args.mode}_{datetime.date.today().isoformat()}{suffix}.json"
    if out.resolve() == (EVAL / "results.json").resolve() or (("first_run" in out.name or args.label) and out.exists()):
        print(f"refusing to overwrite {out}: it is a committed first-run record")
        return 2
    if args.ollama_timeout:
        os.environ["ROUNDCHECK_OLLAMA_TIMEOUT"] = str(args.ollama_timeout)
    if args.cache:
        os.environ["ROUNDCHECK_CACHE"] = "1"
    gold = json.loads(gold_path.read_text(encoding="utf-8"))
    r = run(args.mode, gold)
    r["set"] = tag
    r["command"] = "python scripts/eval_heldout.py " + " ".join(argv)
    out.write_text(json.dumps(r, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    for part in ("terms", "claims"):
        t = r[part]["total"]
        print(f"[{args.mode}] {part}: precision {t['precision']}, recall {t['recall']}, value accuracy "
              f"{t['value_accuracy']} ({t['correct']} correct / {t['gold']} gold / {t['extracted']} extracted)")
    if "llm" in r:
        print(f"[{args.mode}] llm: {r['llm']}")
    print(f"saved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
