"""Summarise the timed study into a results table.

Two inputs:
- a folder of Round Check decision logs (the log.json each participant downloads at the end):
    python study/summarise.py --logs study/logs [--out study/results_app.md]
  Reads the server-measured "measured" block, the "feedback" answers, and checks the confirmed terms and the maths
  against sample/gold.json (sample company runs only).
- the filled answer sheet (manual vs app, timed by the facilitator):
    python study/summarise.py [answer_sheet.xlsx] [--out results.md]
  Defaults: study/answer_sheet.xlsx -> study/results.md.
Scores are recomputed here from the typed inputs and the Key tab (openpyxl cannot read formula
results from a file no spreadsheet app has saved), using the same rules as the sheet's formulas.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
LIMIT_MIN = 60
OWNER = "P0"  # the owner's own run: he wrote the pack, so it is shown but kept out of mean/median
BLOCKS = {"Manual": 9, "Round Check": 19}  # first question row of each condition block


def minutes_of_day(v) -> float | None:
    """Typed time -> minutes since midnight. Accepts time, datetime, day fraction or 'hh:mm' text."""
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        v = v.time()
    if isinstance(v, dt.time):
        return v.hour * 60 + v.minute + v.second / 60
    if isinstance(v, (int, float)):
        return float(v) * 1440
    h, m = str(v).strip().split(":")[:2]
    return int(h) * 60 + int(m)


def score(kind: str, gold: float, tol: float | None, answer, hits, extras) -> float:
    if kind == "list":
        return 0.0 if hits in (None, "") else max(0.0, float(hits) - float(extras or 0)) / gold
    if not isinstance(answer, (int, float)):
        return 0.0
    if kind == "pct":
        answer = answer / 100 if answer > 1 else answer
        return float(abs(answer - gold) <= tol)
    if kind == "rel":
        return float(abs(answer - gold) / gold <= tol)
    return float(abs(answer - gold) <= tol)


def block(ws, first: int, key: list) -> tuple[float | None, float | None]:
    """(minutes, accuracy) for one condition; (None, None) if not run yet."""
    start = minutes_of_day(ws.cell(first, 6).value)
    ends = [minutes_of_day(ws.cell(first + i, 7).value) for i in range(len(key))]
    ends = [e for e in ends if e is not None]
    if start is None or not ends:
        return None, None
    mins = min(LIMIT_MIN, round(max(ends) - start, 1))
    scores = [score(kind, gold, tol, *(ws.cell(first + i, c).value for c in (3, 4, 5)))
              for i, (kind, gold, tol) in enumerate(key)]
    return mins, round(sum(scores) / len(scores), 3)


def summarise(path: Path) -> tuple[list[dict], str]:
    wb = load_workbook(path)
    key = [(r[1], float(r[2]), None if r[3] is None else float(r[3]))
           for r in wb["Key"].iter_rows(min_row=2, max_col=4, values_only=True) if r[0]]
    rows = []
    for name in wb.sheetnames:
        if not name.startswith("P"):
            continue
        ws = wb[name]
        rec = {"participant": name + (" (owner, not blind)" if name == OWNER else ""), "order": ws["B3"].value or ""}
        for cond, first in BLOCKS.items():
            rec[f"{cond} minutes"], rec[f"{cond} accuracy"] = block(ws, first, key)
        rows.append(rec)

    cols = ["Manual minutes", "Round Check minutes", "Manual accuracy", "Round Check accuracy"]
    fmt = lambda v, c: "-" if v is None else (f"{v:.0%}" if "accuracy" in c else f"{v:.1f}")
    lines = ["# Time-saved study results", "",
             f"Source: `{path.name}`. Minutes are capped at {LIMIT_MIN}. Accuracy = mean score over 6 questions. "
             f"Mean and median leave out {OWNER} (the owner, who wrote the pack).", "",
             "| Participant | Order | " + " | ".join(cols) + " |",
             "|---|---|" + "---:|" * len(cols)]
    for r in rows:
        lines.append(f"| {r['participant']} | {r['order']} | " + " | ".join(fmt(r[c], c) for c in cols) + " |")
    blind = [r for r in rows if not r["participant"].startswith(OWNER)]
    for label, fn in (("Mean", statistics.mean), ("Median", statistics.median)):
        vals = []
        for c in cols:
            xs = [r[c] for r in blind if r[c] is not None]
            vals.append(fmt(fn(xs) if xs else None, c))
        lines.append(f"| **{label}** | | " + " | ".join(vals) + " |")
    paired = [r["Manual minutes"] - r["Round Check minutes"] for r in blind
              if r["Manual minutes"] is not None and r["Round Check minutes"] is not None]
    if paired:
        lines += ["", f"Minutes saved per participant (manual - Round Check): "
                      f"{', '.join(f'{p:.1f}' for p in paired)}; mean {statistics.mean(paired):.1f}, "
                      f"median {statistics.median(paired):.1f} (n = {len(paired)}, owner excluded)."]
    return rows, "\n".join(lines) + "\n"


# ---------------------------------------------------------------- log.json folder (the app's own measurement)
GOLD = HERE.parent / "sample" / "gold.json"
GOLD_DOCS = {"term_sheet": "term_sheet.pdf", "safe": "safe.pdf"}
REFUSED = ("decisions_rejected", "term_confirm_rejected", "uploads_rejected", "guesses_rejected")


def _same(a, b) -> bool:
    if isinstance(a, (bool, str)) or isinstance(b, (bool, str)):
        return type(a) is type(b) and a == b
    return a is not None and b is not None and abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))


def gold_errors(log: dict, gold: dict) -> dict | None:
    """Confirmed terms and maths that differ from the answer key. None when the run was not on the sample company."""
    if (log.get("measured") or {}).get("source") != "sample company":
        return None
    got = {(t["document"], t["key"]): t["value"] for t in log.get("terms") or []}
    wrong = [f"{doc}:{t['key']}" for kind, doc in GOLD_DOCS.items() for t in gold["terms"].get(kind, [])
             if (doc, t["key"]) in got and not _same(got[doc, t["key"]], t["value"])]
    m, g = log.get("maths") or {}, gold["maths"]
    checks = []
    if (log.get("guesses") or {}).get("holder") == "Founder A" and m:
        checks = [("dilution_pts", g["priced_round"]["founder_a_dilution_pp"] * 100, 0.01),
                  ("payout_20m", g["waterfall"]["founder_a_at_20m"], 1.0),
                  ("runway_months", g["runway"]["with_round_months"], 0.01)]
    maths = [k for k, want, tol in checks if m.get(k) is None or abs(m[k] - want) > tol]
    return {"terms_wrong": wrong, "maths_wrong": maths}


def summarise_logs(folder: Path) -> tuple[list[dict], str]:
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    rows = []
    for f in sorted(folder.glob("*.json")):
        log = json.loads(f.read_text(encoding="utf-8"))
        m, fb = log.get("measured") or {}, log.get("feedback") or {}
        acts = m.get("actions") or {}
        rows.append({"file": f.name, "role": fb.get("role") or "unknown", "resumed": bool(m.get("resumed")),
                     "minutes": None if m.get("resumed") else m.get("founder_minutes"),
                     "actions": None if m.get("resumed") else m.get("founder_actions"), "refused": sum(acts.get(k, 0) for k in REFUSED),
                     "mode": m.get("mode"), "sign": ((log.get("guesses") or {}).get("would_sign"), (log.get("sign_after") or {}).get("answer")),
                     "errors": gold_errors(log, gold), "feedback": fb})
    n = len(rows)
    lines = ["# Round Check runs: what the app measured", "",
             f"Source: {n} decision log(s) in `{folder}`. Minutes and actions are measured by the server (files read "
             "to report opened), not self-reported. Errors are checked against `sample/gold.json` for sample-company "
             "runs only.", ""]
    if not rows:
        return rows, "\n".join(lines + ["No log.json files found: n = 0. No result to report.", ""])
    err = lambda e: "-" if e is None else f"{len(e['terms_wrong'])} terms, {len(e['maths_wrong'])} maths"  # noqa: E731
    lines += ["| Log | Role | Mode | Founder minutes | Founder actions | Refused inputs | Errors vs gold | Manual estimate (min) "
              "| Changed a decision | Would pay (EUR/round) |", "|---|---|---|---:|---:|---:|---|---:|---|---:|"]
    for r in rows:
        fb = r["feedback"]
        cells = [r["file"], r["role"], r["mode"] or "-", "resumed, not timed" if r["resumed"] else "-" if r["minutes"] is None else f"{r['minutes']:.1f}",
                 "-" if r["actions"] is None else str(r["actions"]), str(r["refused"]), err(r["errors"]),
                 "-" if fb.get("manual_minutes_estimate") is None else f"{fb['manual_minutes_estimate']:g}",
                 fb.get("changed_a_decision") or "-",
                 "-" if fb.get("would_pay_eur_per_round") is None else f"{fb['would_pay_eur_per_round']:g}"]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    for role in sorted({r["role"] for r in rows}) + ["all"]:
        group = [r for r in rows if role == "all" or r["role"] == role]
        mins = [r["minutes"] for r in group if r["minutes"] is not None]
        acts = [r["actions"] for r in group if r["actions"] is not None]
        est = [r["feedback"]["manual_minutes_estimate"] for r in group
               if r["feedback"].get("manual_minutes_estimate") is not None]
        part = [f"**{role}** (n = {len(group)}):"]
        if mins:
            part.append(f"founder minutes median {statistics.median(mins):.1f}, range {min(mins):.1f}-{max(mins):.1f}")
        if acts:
            part.append(f"founder actions median {statistics.median(acts):g}")
        if est:
            part.append(f"their own manual estimate median {statistics.median(est):g} min (an estimate, not timed)")
        changed = [r["feedback"].get("changed_a_decision") for r in group if r["feedback"].get("changed_a_decision")]
        if changed:
            part.append("changed a decision: " + ", ".join(f"{k} {changed.count(k)}" for k in ("yes", "no", "not_sure")))
        both = [r["sign"] for r in group if all(r["sign"])]
        if both:
            part.append(f"asked 'would you sign this as it is?' before and after the numbers: {sum(a != b for a, b in both)} "
                        f"of {len(both)} changed their answer ({', '.join(f'{a} to {b}' for a, b in both if a != b) or 'none'})")
        lines.append("- " + "; ".join(part) + ".")
    if any(r["resumed"] for r in rows):
        lines += ["", "Runs marked resumed were continued from a saved file. Their minutes and actions are left out of "
                  "the medians."]
    comments = [(r["file"], r["feedback"]["comment"]) for r in rows if r["feedback"].get("comment")]
    if comments:
        lines += ["", "Comments, as written:", ""] + [f"- {f}: {c}" for f, c in comments]
    lines += ["", f"n = {n}. A pilot of this size shows what happened in these runs; it is not a statistical result.", ""]
    return rows, "\n".join(lines)


def _self_check() -> None:
    assert score("pct", 0.324332, 0.005, 32.4, None, None) == 1.0
    assert score("pct", 0.324332, 0.005, 0.30, None, None) == 0.0
    assert score("rel", 100.0, 0.02, 101.9, None, None) == 1.0
    assert score("list", 5, None, "x", 4, 1) == 0.6
    assert score("list", 4, None, "x", 1, 3) == 0.0
    assert minutes_of_day("14:05") == 845 and minutes_of_day(dt.time(14, 5)) == 845
    assert _same(0.12, 0.12000000001) and not _same(True, 1) and not _same(None, 1.0)


if __name__ == "__main__":
    _self_check()
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet", nargs="?", default=str(HERE / "answer_sheet.xlsx"))
    ap.add_argument("--logs", help="folder of log.json files downloaded from the app")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.logs:
        a.out = a.out or str(HERE / "results_app.md")
        _, md = summarise_logs(Path(a.logs))
    else:
        a.out = a.out or str(HERE / "results.md")
        _, md = summarise(Path(a.sheet))
    print(md)
    Path(a.out).write_text(md, encoding="utf-8")
    print("wrote", a.out)
