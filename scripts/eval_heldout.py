"""Score extraction on the HELD-OUT set (eval/heldout_gold.json), which the extractor was never tuned on.

python eval/make_heldout.py               # build the PDFs + gold once
python scripts/eval_heldout.py            # regex-only mode, then LLM mode on local Ollama (qwen3:8b, slow)
python scripts/eval_heldout.py --regex    # regex-only mode only (no network)
python scripts/eval_heldout.py --llm --ollama-timeout=900   # LLM mode only, longer per-call timeout than the app's

Writes eval/results.json (each mode run replaces only its own entry).
Per key: precision = correct / extracted, recall = correct / in gold, value accuracy = correct / (extracted and in gold).
"""
from __future__ import annotations

import datetime
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from roundcheck import extract, llm  # noqa: E402
from roundcheck.parse import pdf_pages, to_number  # noqa: E402
from roundcheck.types import TERM_KEYS  # noqa: E402

EVAL = ROOT / "eval"
CLAIM_METRICS = tuple(extract.CLAIM_PATTERNS)


def same(a, b) -> bool:
    if isinstance(a, (bool, str)) or isinstance(b, (bool, str)):
        return a == b
    return a is not None and abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))


def audit_llm(kind: str, data: dict, pages: list[str]) -> dict:
    """Replay extract.py's checks on the raw LLM reply to count what the quote rule threw away."""
    out = {"items": 0, "quote_not_verbatim": [], "value_not_in_quote": []}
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
        quote = it.get("quote") or ""
        if not extract._locate(quote, it.get("page"), pages):
            out["quote_not_verbatim"].append({"key": key, "value": value, "quote": quote[:160]})
            continue
        q = extract.norm(quote)
        checked = extract._check_term(key, value, q) if kind == "terms" else extract._check_claim(key, value, q)
        if checked is None or not same(checked, value):
            out["value_not_in_quote"].append({"key": key, "llm_value": value, "kept": checked, "quote": q[:160]})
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
    use_llm = mode == "llm"
    kw = {"use_llm": True, "local_only": True} if use_llm else {"use_llm": False}
    raw = {}
    real_chat = extract.chat_json

    def spy(*a, **k):  # record the raw reply so quote rejections can be counted
        try:
            data, log = real_chat(*a, **k)
        except llm.LLMUnavailable as e:
            raw["error"] = str(e)[:300]
            raise
        raw["data"] = data
        return data, log

    extract.chat_json = spy
    docs, term_rows, claim_rows = [], [], []
    try:
        for doc_id, d in gold.items():
            pages = pdf_pages(EVAL / d["file"])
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
                entry["calls"] = [{"provider": c.provider, "model": c.model, "ok": c.ok, "prompt_tokens": c.prompt_tokens,
                                   "completion_tokens": c.completion_tokens, "error": c.error[:200]} for c in calls]
                entry["llm_error"] = raw.get("error", "")
                entry["quote_audit"] = audit_llm(d["kind"], raw["data"], pages) if "data" in raw else None
            docs.append(entry)
            print(f"[{mode}] {doc_id}: {entry['correct']}/{entry['gold']} correct, {entry['seconds']}s"
                  + (f", {len(calls)} call(s), llm_error={entry['llm_error'][:80]!r}" if use_llm else ""), flush=True)
    finally:
        extract.chat_json = real_chat
    out = {"mode": "regex only (use_llm=False)" if not use_llm else f"LLM on local Ollama {llm.OLLAMA_MODEL} + regex fill",
           "terms": per_key(term_rows), "claims": per_key(claim_rows), "docs": docs,
           "seconds_total": round(sum(x["seconds"] for x in docs), 1),
           # extract.py changes while the team works: pin which version these numbers belong to
           "measured_at": datetime.datetime.now().isoformat(timespec="seconds"),
           "extract_py_sha256": hashlib.sha256((ROOT / "roundcheck" / "extract.py").read_bytes()).hexdigest()[:12]}
    if use_llm:
        out["ollama_timeout_s"] = llm.TIMEOUT.get("ollama", llm.DEFAULT_TIMEOUT)
        calls = [c for x in docs for c in x["calls"]]
        audits = [x["quote_audit"] for x in docs if x["quote_audit"]]
        out["llm"] = {"calls": len(calls), "calls_ok": sum(c["ok"] for c in calls),
                      "prompt_tokens": sum(c["prompt_tokens"] for c in calls),
                      "completion_tokens": sum(c["completion_tokens"] for c in calls),
                      "docs_where_llm_failed": [x["doc"] for x in docs if x["llm_error"]],
                      "llm_items_with_value": sum(a["items"] for a in audits),
                      "rejected_quote_not_verbatim": sum(len(a["quote_not_verbatim"]) for a in audits),
                      "rejected_value_not_in_quote": sum(len(a["value_not_in_quote"]) for a in audits)}
    return out


def main(argv: list[str]) -> int:
    gold_path = EVAL / "heldout_gold.json"
    if not gold_path.exists():
        print("eval/heldout_gold.json missing: run python eval/make_heldout.py first")
        return 1
    gold = json.loads(gold_path.read_text(encoding="utf-8"))
    res_path = EVAL / "results.json"
    results = json.loads(res_path.read_text(encoding="utf-8")) if res_path.exists() else {}
    for a in argv:  # the app uses llm.TIMEOUT; a slow laptop GPU can need more for one whole document
        if a.startswith("--ollama-timeout="):
            llm.TIMEOUT["ollama"] = int(a.split("=", 1)[1])
    modes = ["regex"] if "--regex" in argv else ["llm"] if "--llm" in argv else ["regex", "llm"]
    for mode in modes:
        r = run(mode, gold)
        results[mode] = r
        res_path.write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        for part in ("terms", "claims"):
            t = r[part]["total"]
            print(f"[{mode}] {part}: precision {t['precision']}, recall {t['recall']}, value accuracy "
                  f"{t['value_accuracy']} ({t['correct']} correct / {t['gold']} gold / {t['extracted']} extracted)")
        if "llm" in r:
            print(f"[{mode}] llm: {r['llm']}")
    print(f"saved {res_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
