"""Build the synthetic sample company "Nordlys Robotics SAS" (EUR).

Everything here is invented: no real company, person or document text.
Run: python sample/make_sample.py  -> writes term_sheet.pdf, safe.pdf, model.xlsx,
deck.pdf, cap_table.csv and gold.json next to this file.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from fpdf import FPDF
from openpyxl import Workbook

OUT = Path(__file__).resolve().parent
SYNTHETIC = "Synthetic sample data for a software demo. Not a real company, person, offer or document."

# ---------- the numbers everything else is built from ----------
CASH, BURN, MRR, HEADCOUNT = 1_100_000, 100_000, 38_000, 11
PRE_MONEY, RAISE, POOL_POST = 8_000_000, 2_000_000, 0.12
SAFE_AMOUNT, SAFE_CAP, SAFE_DISCOUNT = 250_000, 6_000_000, 0.20
FOUNDER_SHARES, ESOP_SHARES = 4_500_000, 1_000_000
LIQ_MULT, PART_CAP = 1.0, 3.0
EXITS = [5_000_000, 10_000_000, 20_000_000, 50_000_000, 100_000_000]

# Model cells (Summary sheet): label in A, value in B, live formula in C.
SUMMARY_ROWS = [
    ("Cash at bank", CASH, None, "cash", "EUR"),
    ("Monthly net burn", BURN, None, "monthly_burn", "EUR"),
    ("MRR", MRR, None, "mrr", "EUR"),
    ("ARR", MRR * 12, "=B4*12", "arr", "EUR"),
    ("Headcount", HEADCOUNT, None, "headcount", "people"),
    ("Runway (months)", CASH / BURN, "=B2/B3", "runway_months", "months"),
]

# ---------- documents: list of pages, each a list of (style, text) ----------
TERM_SHEET = [
    [
        ("h1", "NORDLYS ROBOTICS SAS"),
        ("h2", "Summary of Proposed Terms - Series Seed Preferred Shares"),
        ("small", SYNTHETIC),
        ("p", "Date: 2 December 2026"),
        ("p", "This term sheet summarises the principal terms of a proposed financing of Nordlys Robotics SAS, "
              "a French societe par actions simplifiee (the \"Company\"). Except for the sections titled "
              "Confidentiality and Governing Law, it is not legally binding."),
        ("h3", "Offering Terms"),
        ("p", "Security: Series Seed Preferred Shares of the Company (the \"Preferred\")."),
        ("p", "Investors: Investor 1 and other investors approved by the Company (the \"Investors\")."),
        ("p", "Amount Raised: The Investors will invest EUR 2,000,000 in aggregate."),
        ("p", "Pre-Money Valuation: The pre-money valuation is EUR 8,000,000."),
        ("p", "The pre-money valuation is calculated on a fully diluted basis and implies a post-money "
              "valuation of EUR 10,000,000."),
        ("p", "Option Pool: The option pool will equal 12% of the post-money capitalization."),
        ("p", "Any increase of the option pool needed to reach that size is included in the pre-money "
              "valuation and is made before the Closing."),
        ("p", "Closing: The closing is expected on or before 31 January 2027 (the \"Closing\")."),
    ],
    [
        ("h3", "Liquidation Preference"),
        ("p", "The Preferred carries a 1x liquidation preference."),
        ("p", "On a liquidation, sale or merger of the Company, the holders of Preferred are first paid an "
              "amount equal to the Original Purchase Price plus declared but unpaid dividends."),
        ("p", "After that, the Preferred participates with the Ordinary Shares on an as-converted basis."),
        ("p", "Participation ends once each share has received in total 3x the Original Purchase Price."),
        ("h3", "Conversion"),
        ("p", "Each Preferred share converts into one Ordinary Share at any time at the holder's option, "
              "and automatically on a qualified public offering."),
        ("h3", "Anti-Dilution"),
        ("p", "Conversion price adjusts on a broad-based weighted average basis."),
        ("p", "The usual exceptions apply, including shares issued from the option pool."),
        ("h3", "Dividends"),
        ("p", "Non-cumulative dividends are paid only when declared by the Board, and pari passu with the "
              "Ordinary Shares on an as-converted basis."),
    ],
    [
        ("h3", "Board of Directors"),
        ("p", "The Board will have 3 members: 1 appointed by the Investors and 2 appointed by the founders."),
        ("h3", "Pro Rata Right"),
        ("p", "Each Investor has a pro rata right to participate in future equity financings."),
        ("h3", "Founder Vesting"),
        ("p", "Founder shares vest monthly over 48 months, with a 12-month cliff."),
        ("p", "Vesting starts on the Closing date. Unvested shares may be repurchased at nominal value if a "
              "founder leaves the Company."),
        ("h3", "Information Rights"),
        ("p", "The Company will send quarterly management accounts and an annual budget to each Investor."),
        ("h3", "Confidentiality and Governing Law"),
        ("p", "The terms of this document are confidential. This term sheet is governed by French law."),
        ("p", "Signed for the Company: Founder A          Signed for the Investors: Investor 1"),
    ],
]

SAFE_DOC = [
    [
        ("h1", "NORDLYS ROBOTICS SAS"),
        ("h2", "SAFE (Simple Agreement for Future Equity) - Summary of Terms"),
        ("small", SYNTHETIC),
        ("p", "Investor: Angel 1"),
        ("p", "Instrument: SAFE with a post-money valuation cap."),
        ("p", "Purchase Amount: EUR 250,000"),
        ("p", "Post-Money Valuation Cap: EUR 6,000,000"),
        ("p", "Discount: 20% off the price per share paid in the next priced round."),
        ("p", "Conversion: at the next priced equity round the SAFE converts at the lower of the cap price "
              "and the discounted round price."),
        ("p", "MFN: Yes. If the Company issues later SAFEs on better terms, Angel 1 may adopt those terms."),
        ("p", "Pro Rata: granted in a separate side letter."),
        ("p", "Interest and Maturity: no interest accrues and there is no maturity date."),
        ("p", "This summary paraphrases the SAFE structure published by Y Combinator "
              "(ycombinator.com/documents). It is not the SAFE form itself."),
    ],
]

DECK = [
    [("title", "Nordlys Robotics"), ("p", "Autonomous inspection robots for cold-storage warehouses"),
     ("p", "Seed round 2026"), ("small", SYNTHETIC)],
    [("title", "Problem"), ("p", "Temperature faults in cold storage are found late, by hand, on night shifts."),
     ("p", "Spoiled stock and failed audits cost operators money every month.")],
    [("title", "Solution"), ("p", "A small robot patrols aisles, reads temperatures and flags faults in minutes."),
     ("p", "Fleet software sends alerts and keeps an audit trail for inspectors.")],
    [("title", "Traction"), ("p", "ARR of €600k"), ("p", "9 paying sites in France and Norway"),
     ("p", "Net revenue retention 118%")],
    [("title", "Market"), ("p", "TAM €4.2B"), ("p", "SAM €610M across EU cold-storage operators")],
    [("title", "Team"), ("p", "14 people across Paris and Oslo"), ("p", "Founder A (CEO) and Founder B (CTO)")],
    [("title", "Financials"), ("p", "€1.2M in the bank"), ("p", "€100k monthly burn"),
     ("p", "Gross margin 61%")],
    [("title", "The ask"), ("p", "Raising €2.5M for 18 months of runway"),
     ("p", "Use of funds: 50% product, 30% sales, 20% operations")],
]

# What the deck claims (page numbers are 1-based) and the term values the extractor should find.
CLAIMS = [
    dict(metric="arr", value=600_000, unit="EUR", quote="ARR of €600k", page=4),
    dict(metric="headcount", value=14, unit="people", quote="14 people", page=6),
    dict(metric="cash", value=1_200_000, unit="EUR", quote="€1.2M in the bank", page=7),
    dict(metric="monthly_burn", value=100_000, unit="EUR", quote="€100k monthly burn", page=7),
    dict(metric="raise_amount", value=2_500_000, unit="EUR", quote="Raising €2.5M", page=8),
    dict(metric="runway_months", value=18, unit="months", quote="18 months of runway", page=8),
]

TERMS = {
    "term_sheet": [
        dict(key="instrument", value="priced", quote="Series Seed Preferred Shares", page=1),
        dict(key="investment_amount", value=RAISE, quote="The Investors will invest EUR 2,000,000 in aggregate.", page=1),
        dict(key="pre_money_valuation", value=PRE_MONEY, quote="The pre-money valuation is EUR 8,000,000.", page=1),
        dict(key="option_pool_post_pct", value=POOL_POST, quote="The option pool will equal 12% of the post-money capitalization.", page=1),
        dict(key="liq_pref_multiple", value=LIQ_MULT, quote="The Preferred carries a 1x liquidation preference.", page=2),
        dict(key="participating", value=True, quote="After that, the Preferred participates with the Ordinary Shares on an as-converted basis.", page=2),
        dict(key="participation_cap_multiple", value=PART_CAP, quote="Participation ends once each share has received in total 3x the Original Purchase Price.", page=2),
        dict(key="anti_dilution", value="broad_weighted", quote="Conversion price adjusts on a broad-based weighted average basis.", page=2),
        dict(key="board_seats_investor", value=1, quote="The Board will have 3 members: 1 appointed by the Investors and 2 appointed by the founders.", page=3),
        dict(key="pro_rata", value=True, quote="Each Investor has a pro rata right to participate in future equity financings.", page=3),
        dict(key="founder_vesting_months", value=48, quote="Founder shares vest monthly over 48 months, with a 12-month cliff.", page=3),
    ],
    "safe": [
        dict(key="instrument", value="safe_post", quote="Instrument: SAFE with a post-money valuation cap.", page=1),
        dict(key="investment_amount", value=SAFE_AMOUNT, quote="Purchase Amount: EUR 250,000", page=1),
        dict(key="valuation_cap", value=SAFE_CAP, quote="Post-Money Valuation Cap: EUR 6,000,000", page=1),
        dict(key="discount", value=SAFE_DISCOUNT, quote="Discount: 20% off the price per share paid in the next priced round.", page=1),
        dict(key="mfn", value=True, quote="MFN: Yes.", page=1),
        dict(key="pro_rata", value=True, quote="Pro Rata: granted in a separate side letter.", page=1),
    ],
}


# ---------- writers ----------
def write_pdf(path: Path, pages: list, landscape: bool = False) -> None:
    pdf = FPDF(orientation="L" if landscape else "P", format="A4")
    pdf.core_fonts_encoding = "cp1252"  # lets the core Helvetica font print the euro sign
    pdf.set_auto_page_break(True, margin=15)
    pdf.set_margins(18, 18, 18)
    styles = {"h1": ("B", 18, 10), "h2": ("B", 13, 8), "h3": ("B", 11, 8), "p": ("", 10, 5.5),
              "small": ("I", 8, 5), "title": ("B", 32, 20)}
    for page in pages:
        pdf.add_page()
        if landscape:
            pdf.set_y(40)
        for style, text in page:
            font, size, h = styles[style]
            if landscape and style == "p":
                size, h = 20, 14
            pdf.set_font("Helvetica", font, size)
            pdf.multi_cell(0, h, text, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
    pdf.output(str(path))


def write_model(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.append(["Metric", "Value", "Formula (live)"])
    for label, value, formula, *_ in SUMMARY_ROWS:
        ws.append([label, value, formula])
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 16
    m = wb.create_sheet("Monthly")
    m.append(["Month", "Revenue", "Costs", "Net burn", "Net burn (formula)"])
    for i in range(12):  # revenue ramps to MRR, burn ramps to BURN in the last month
        revenue, burn = MRR - (11 - i) * 1_000, BURN - (11 - i) * 1_000
        r = i + 2
        m.append([f"2026-{i + 1:02d}", revenue, revenue + burn, burn, f"=C{r}-B{r}"])
    wb.save(path)


def write_cap_table(path: Path) -> None:
    rows = [
        ["holder", "class", "shares", "invested", "valuation_cap", "discount", "note"],
        ["Founder A", "common", FOUNDER_SHARES, 0, "", "", ""],
        ["Founder B", "common", FOUNDER_SHARES, 0, "", "", ""],
        ["ESOP", "pool", ESOP_SHARES, 0, "", "", "unallocated"],
        ["Angel 1", "safe", 0, SAFE_AMOUNT, SAFE_CAP, SAFE_DISCOUNT, "post-money SAFE, converts at next priced round"],
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def investor_payout(exit_value: float) -> float:
    """Capped participating preferred: max(min(P + f*(E-P), cap*P), f*E).

    f = investor share of issued shares; the unallocated pool gets no proceeds.
    """
    f, pref = RAISE / (PRE_MONEY + RAISE) / (1 - POOL_POST), LIQ_MULT * RAISE
    participate = min(pref + f * max(exit_value - pref, 0), PART_CAP * RAISE)
    inv = max(participate, f * exit_value)
    # The SAFE converts into preferred with a 1x non-participating preference (YC post-money SAFE).
    # If its as-converted share of what is left is below its purchase amount, it takes the 250k instead,
    # and the investor then participates alongside the founders only.
    own = SAFE_AMOUNT / SAFE_CAP
    safe_sh = (2 * FOUNDER_SHARES + ESOP_SHARES) * own / (1 - own)
    total = (2 * FOUNDER_SHARES + safe_sh) / (1 - POOL_POST - RAISE / (PRE_MONEY + RAISE))
    fs = safe_sh / (total * (1 - POOL_POST))  # SAFE share of issued shares
    if fs / (1 - f) * (exit_value - inv) < SAFE_AMOUNT:
        rest, f2 = exit_value - SAFE_AMOUNT, f / (1 - fs)
        inv = max(min(pref + f2 * max(rest - pref, 0), PART_CAP * RAISE), f2 * rest)
    return round(inv, 2)


def expected_maths() -> dict:
    pre_shares = 2 * FOUNDER_SHARES + ESOP_SHARES
    safe_own = SAFE_AMOUNT / SAFE_CAP
    safe_shares = pre_shares * safe_own / (1 - safe_own)
    cap_price = SAFE_CAP / (pre_shares + safe_shares)
    investor_pct = RAISE / (PRE_MONEY + RAISE)
    total = (2 * FOUNDER_SHARES + safe_shares) / (1 - POOL_POST - investor_pct)
    round_price = (PRE_MONEY + RAISE) / total
    founder_after = FOUNDER_SHARES / total
    payouts = {str(e): investor_payout(e) for e in EXITS}
    f_issued = investor_pct / (1 - POOL_POST)
    founder_20m = (20_000_000 - payouts["20000000"]) * FOUNDER_SHARES / (2 * FOUNDER_SHARES + safe_shares)
    return {
        "safe_conversion": {
            "formula": "safe_ownership = amount / post_money_cap; safe_shares = pre_shares * own / (1 - own); "
                       "cap_price = cap / (pre_shares + safe_shares)",
            "pre_round_shares": pre_shares,
            "safe_ownership": round(safe_own, 6),
            "safe_shares": round(safe_shares, 2),
            "cap_price": round(cap_price, 6),
            "discount_price": round(round_price * (1 - SAFE_DISCOUNT), 6),
            "note": "cap price is below the discounted round price, so the cap applies (only just)",
        },
        "priced_round": {
            "formula": "investor_pct = raise / (pre + raise); total_post_shares = (founder_shares + safe_shares) "
                       "/ (1 - pool_post_pct - investor_pct); price = post_money / total_post_shares; "
                       "new_pool_shares = pool_post_pct * total - existing_pool",
            "post_money": PRE_MONEY + RAISE,
            "investor_pct": round(investor_pct, 6),
            "total_post_shares": round(total, 2),
            "price_per_share": round(round_price, 6),
            "investor_shares": round(investor_pct * total, 2),
            "new_pool_shares": round(POOL_POST * total - ESOP_SHARES, 2),
            "founder_a_before_safe": round(FOUNDER_SHARES / pre_shares, 6),
            "founder_a_after_safe": round(FOUNDER_SHARES / (pre_shares + safe_shares), 6),
            "founder_a_after_round": round(founder_after, 6),
            "founder_a_dilution_pp": round(FOUNDER_SHARES / pre_shares - founder_after, 6),
        },
        "waterfall": {
            "formula": "investor = max(min(pref + f*(E - pref), cap_multiple*raise), f*E), "
                       "f = investor_shares / issued_shares (unallocated pool excluded)",
            "assumption": "unallocated pool gets nothing; the converted SAFE holds a 1x non-participating preference and takes it when that pays more than converting",
            "investor_fraction_of_issued": round(f_issued, 6),
            "investor_payouts": payouts,
            "founder_a_at_20m": round(founder_20m, 2),
            "participation_cap_reached_at_exit": round((PART_CAP - LIQ_MULT) * RAISE / f_issued + LIQ_MULT * RAISE, 2),
            "investor_converts_above_exit": round(PART_CAP * RAISE / f_issued, 2),
        },
        "runway": {
            "formula": "(cash + net_raise) / monthly_burn",
            "with_round_months": (CASH + RAISE) / BURN,
            "bought_by_round_months": RAISE / BURN,
            "today_months": CASH / BURN,
        },
    }


def expected_conflicts() -> list[dict]:
    arr, runway = MRR * 12, (CASH + RAISE) / BURN
    rows = [
        ("arr", 600_000, arr, "Summary!B5", "MRR 38,000 x 12 = 456,000"),
        ("headcount", 14, HEADCOUNT, "Summary!B6", "Summary!B6 = 11"),
        ("cash", 1_200_000, CASH, "Summary!B2", "Summary!B2 = 1,100,000"),
        ("raise_amount", 2_500_000, RAISE, "term sheet p.1", "term sheet investment_amount = 2,000,000"),
        ("runway_months", 18, runway, "Summary!B2,Summary!B3",
         "(cash 1,100,000 + raise 2,000,000) / burn 100,000 = 31.0"),
    ]
    claims = {c["metric"]: c for c in CLAIMS}
    out = []
    for metric, deck, model, cell, formula in rows:
        off = abs(deck - model) / model
        out.append(dict(metric=metric, deck_value=deck, model_value=model, deck_quote=claims[metric]["quote"],
                        deck_page=claims[metric]["page"], model_cell=cell, formula=formula,
                        pct_off=round(off, 4), severity="high" if off > 0.20 else "medium"))
    return out


def main() -> None:
    write_pdf(OUT / "term_sheet.pdf", TERM_SHEET)
    write_pdf(OUT / "safe.pdf", SAFE_DOC)
    write_pdf(OUT / "deck.pdf", DECK, landscape=True)
    write_model(OUT / "model.xlsx")
    write_cap_table(OUT / "cap_table.csv")
    gold = {
        "company": "Nordlys Robotics SAS",
        "currency": "EUR",
        "synthetic": True,
        "facts": [dict(metric=m, value=v, unit=u, cell=f"Summary!B{i + 2}", label=label)
                  for i, (label, v, _, m, u) in enumerate(SUMMARY_ROWS)],
        "claims": CLAIMS,
        "terms": TERMS,
        "conflicts": expected_conflicts(),
        "no_conflict": ["monthly_burn"],
        "maths": expected_maths(),
    }
    (OUT / "gold.json").write_text(json.dumps(gold, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote", ", ".join(p.name for p in sorted(OUT.iterdir()) if p.is_file() and p.suffix != ".py"))


if __name__ == "__main__":
    main()
