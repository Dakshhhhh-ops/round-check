"""Summarise a filled study/answer_sheet.xlsx into a results table.

Run: python study/summarise.py [answer_sheet.xlsx] [--out results.md]
Defaults: study/answer_sheet.xlsx -> study/results.md.
Scores are recomputed here from the typed inputs and the Key tab (openpyxl cannot read formula
results from a file no spreadsheet app has saved), using the same rules as the sheet's formulas.
"""
from __future__ import annotations

import argparse
import datetime as dt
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


def _self_check() -> None:
    assert score("pct", 0.324332, 0.005, 32.4, None, None) == 1.0
    assert score("pct", 0.324332, 0.005, 0.30, None, None) == 0.0
    assert score("rel", 100.0, 0.02, 101.9, None, None) == 1.0
    assert score("list", 5, None, "x", 4, 1) == 0.6
    assert score("list", 4, None, "x", 1, 3) == 0.0
    assert minutes_of_day("14:05") == 845 and minutes_of_day(dt.time(14, 5)) == 845


if __name__ == "__main__":
    _self_check()
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet", nargs="?", default=str(HERE / "answer_sheet.xlsx"))
    ap.add_argument("--out", default=str(HERE / "results.md"))
    a = ap.parse_args()
    _, md = summarise(Path(a.sheet))
    print(md)
    Path(a.out).write_text(md, encoding="utf-8")
    print("wrote", a.out)
