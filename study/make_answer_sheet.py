"""Build study/answer_sheet.xlsx (blank) from sample/gold.json.

Run: python study/make_answer_sheet.py
Tabs: P0 (the owner's own non-blind baseline), P1, P2, P3 (one per participant), Summary (formulas), Key (hidden, gold answers).
"""
from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE = Path(__file__).resolve().parent
GOLD = json.loads((HERE.parent / "sample" / "gold.json").read_text(encoding="utf-8"))
M = GOLD["maths"]
PARTICIPANTS = ["P0", "P1", "P2", "P3"]  # P0 = the owner, who built the pack: not blind, kept out of mean/median
LIMIT_MIN = 60

DECK_ITEMS = [f"{c['metric']}: deck {c['deck_value']:,} vs model {c['model_value']:,} ({c['model_cell']})"
              for c in GOLD["conflicts"]]
# Clause key = the differences against the standards handout (PROTOCOL.md Appendix A, same paraphrases as
# roundcheck/clauses.py STANDARDS). gold.json has no clause list, so these four are fixed here.
CLAUSE_ITEMS = [
    "Participating preferred (participates after the 1x, capped at 3x) - standard is non-participating",
    "Option pool 12% of post-money, inside the pre-money - common seed pool is about 10%",
    "SAFE has both a valuation cap (6M post) and a 20% discount - YC forms carry one or the other",
    "SAFE has MFN on top of a cap/discount - YC's MFN SAFE has neither cap nor discount",
]

# (id, question, gold, tolerance, kind) - kind: pct (abs pp), rel (relative), abs, list
QUESTIONS = [
    ("Q1", "Founder A ownership after the SAFE converts and the seed round closes, incl. the pool top-up "
           "(enter % ; starts at 45%)",
     M["priced_round"]["founder_a_after_round"], 0.005, "pct"),
    ("Q2", "Payout to Founder A at a EUR 20M exit (EUR)", M["waterfall"]["founder_a_at_20m"], 0.02, "rel"),
    ("Q3", "Payout to the seed investor(s) at a EUR 5M exit (EUR)",
     M["waterfall"]["investor_payouts"]["5000000"], 0.02, "rel"),
    ("Q4", "Runway in months after the round closes, at the model's monthly burn",
     M["runway"]["with_round_months"], 0.5, "abs"),
    ("Q5", "Every deck number that disagrees with the model or term sheet (list)", len(DECK_ITEMS), None, "list"),
    ("Q6", "Every clause that differs from a standard seed term sheet / YC SAFE (list)",
     len(CLAUSE_ITEMS), None, "list"),
]

BOLD, HEAD = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
INPUT = PatternFill("solid", fgColor="FFF2CC")  # yellow = facilitator types here


def score_formula(kind: str, key_row: int, r: int) -> str:
    gold, tol = f"Key!$C${key_row}", f"Key!$D${key_row}"
    a = f"C{r}"
    if kind == "list":  # (hits - wrong extras) / expected, floored at 0
        return f'=IF(D{r}="",0,MAX(0,D{r}-N(E{r}))/{gold})'
    if kind == "pct":
        val = f"IF({a}>1,{a}/100,{a})"  # accepts 32.4, 0.324 or 32.4%
        return f"=IF(ISNUMBER({a}),IF(ABS({val}-{gold})<={tol},1,0),0)"
    if kind == "rel":
        return f"=IF(ISNUMBER({a}),IF(ABS({a}-{gold})/{gold}<={tol},1,0),0)"
    return f"=IF(ISNUMBER({a}),IF(ABS({a}-{gold})<={tol},1,0),0)"


def build(path: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)

    # ---------- participant tabs ----------
    totals = {}  # pid -> {condition: (minutes cell, accuracy cell)}
    for pid in PARTICIPANTS:
        ws = wb.create_sheet(pid)
        ws["A1"], ws["B1"] = "Participant", pid
        ws["A2"], ws["B2"] = "Consent given (yes/no) + date", None
        ws["A3"], ws["B3"] = "Order (manual-first / agent-first)", None
        ws["A4"], ws["B4"] = "Has read a term sheet before (yes/no)", None
        ws["A5"], ws["B5"] = "Notes (help given, app errors, LLM provider, limit hit)", None
        for c in ("B2", "B3", "B4", "B5"):
            ws[c].fill = INPUT
        for c in ("A1", "A2", "A3", "A4", "A5"):
            ws[c].font = BOLD
        totals[pid] = {}
        row = 7
        for cond in ("Manual", "Round Check"):
            ws.cell(row, 1, f"{cond} condition").font = Font(bold=True, size=12)
            row += 1
            hdr = ["Q", "Question", "Answer", "Items correct (lists)", "Wrong extra items (lists)",
                   "Start (hh:mm)", "End (hh:mm)", "Minutes", "Score 0-1", "Correct?"]
            for j, h in enumerate(hdr, 1):
                c = ws.cell(row, j, h)
                c.font, c.fill = BOLD, HEAD
            first = row + 1
            for i, (qid, text, _g, _t, kind) in enumerate(QUESTIONS):
                r = first + i
                ws.cell(r, 1, qid)
                ws.cell(r, 2, text).alignment = Alignment(wrap_text=True)
                ws.cell(r, 3).fill = INPUT
                if kind == "list":
                    ws.cell(r, 4).fill = INPUT
                    ws.cell(r, 5).fill = INPUT
                if i == 0:
                    ws.cell(r, 6).fill = INPUT  # task start
                else:
                    ws.cell(r, 6, f'=IF(G{r - 1}="","",G{r - 1})')  # starts when the previous answer was written
                ws.cell(r, 7).fill = INPUT
                for col in (6, 7):
                    ws.cell(r, col).number_format = "hh:mm"
                ws.cell(r, 8, f'=IF(OR(F{r}="",G{r}=""),"",ROUND((G{r}-F{r})*1440,1))')
                ws.cell(r, 9, score_formula(kind, 2 + i, r))
                ws.cell(r, 10, f'=IF(I{r}=1,"yes",IF(I{r}>0,"partial","no"))')
            last = first + len(QUESTIONS) - 1
            t = last + 1
            ws.cell(t, 2, f"Total minutes (capped at {LIMIT_MIN}) / accuracy (mean score)").font = BOLD
            ws.cell(t, 8, f'=IF(OR(F{first}="",COUNT(G{first}:G{last})=0),"",'
                          f'MIN({LIMIT_MIN},ROUND((MAX(G{first}:G{last})-F{first})*1440,1)))').font = BOLD
            ws.cell(t, 9, f'=IF(H{t}="","",ROUND(AVERAGE(I{first}:I{last}),3))').font = BOLD
            totals[pid][cond] = (f"'{pid}'!H{t}", f"'{pid}'!I{t}")
            row = t + 2
        for col, w in zip("ABCDEFGHIJ", (6, 62, 34, 12, 12, 10, 10, 9, 9, 9)):
            ws.column_dimensions[col].width = w
        ws.column_dimensions["A"].width = 34

    # ---------- Summary ----------
    s = wb.create_sheet("Summary", 0)
    hdr = ["Participant", "Order", "Manual minutes", "Round Check minutes", "Minutes saved",
           "Manual accuracy", "Round Check accuracy"]
    for j, h in enumerate(hdr, 1):
        c = s.cell(1, j, h)
        c.font, c.fill = BOLD, HEAD
    for i, pid in enumerate(PARTICIPANTS):
        r = 2 + i
        (mm, ma), (am, aa) = totals[pid]["Manual"], totals[pid]["Round Check"]
        s.cell(r, 1, pid)
        s.cell(r, 2, f"='{pid}'!B3")
        s.cell(r, 3, f"={mm}")
        s.cell(r, 4, f"={am}")
        s.cell(r, 5, f'=IF(OR(C{r}="",D{r}=""),"",C{r}-D{r})')
        s.cell(r, 6, f"={ma}")
        s.cell(r, 7, f"={aa}")
    lo, hi = 3, 1 + len(PARTICIPANTS)  # row 2 is P0, excluded from mean/median
    for k, fn in enumerate(("AVERAGE", "MEDIAN")):
        r = hi + 2 + k
        s.cell(r, 1, "Mean" if fn == "AVERAGE" else "Median").font = BOLD
        for col in "CDEFG":
            s[f"{col}{r}"] = f'=IFERROR({fn}({col}{lo}:{col}{hi}),"")'
    s.cell(hi + 5, 1, "Accuracy = mean of six question scores (0-1). Lists score (items correct - wrong extras) "
                      "/ expected items. Minutes = last answer time - start time, capped at 60.")
    s.column_dimensions["A"].width = 14
    for col in "BCDEFG":
        s.column_dimensions[col].width = 20

    # ---------- Key (hidden) ----------
    k = wb.create_sheet("Key")
    for j, h in enumerate(["Q", "Kind", "Gold", "Tolerance", "Expected items / note"], 1):
        k.cell(1, j, h).font = BOLD
    notes = {
        "Q1": f"Founder A 45.00% -> {M['priced_round']['founder_a_after_round']:.2%}; dilution "
              f"{M['priced_round']['founder_a_dilution_pp'] * 100:.2f} pp. Tolerance +/-0.5 pp.",
        "Q2": "gold.json maths.waterfall.founder_a_at_20m; unallocated pool gets nothing. Tolerance +/-2%.",
        "Q3": "gold.json maths.waterfall.investor_payouts['5000000'] (1x participating, SAFE takes its 1x). "
              "Tolerance +/-2%.",
        "Q4": f"(cash + raise) / burn = {M['runway']['with_round_months']}. Not {M['runway']['bought_by_round_months']}"
              " (months bought) and not 11 (today). Tolerance +/-0.5.",
        "Q5": " | ".join(DECK_ITEMS) + " | monthly burn agrees (listing it = wrong extra).",
        "Q6": " | ".join(CLAUSE_ITEMS),
    }
    for i, (qid, _text, gold, tol, kind) in enumerate(QUESTIONS):
        k.append([qid, kind, gold, tol, notes[qid]])
    k.column_dimensions["E"].width = 120
    k.sheet_state = "hidden"

    wb.save(path)


if __name__ == "__main__":
    build(HERE / "answer_sheet.xlsx")
    print("wrote", HERE / "answer_sheet.xlsx")
