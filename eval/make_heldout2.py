"""Build HELD-OUT SET 2: 6 financing documents + 2 decks, all synthetic, written on 15 Dec 2026.

Why a second set: held-out set 1 (make_heldout.py) was scored once (39/57 terms) and the regex rules were then
fixed on its misses, so its later 57/57 is a fitted number. This set was written BEFORE reading extract.py's
patterns, with phrasings unlike set 1 (NVCA/Series Seed wording, YC post-money SAFE wording, a UK letter with
negations, a French BSA AIR with a post-money cap, a clean 2-column table, a messy versioned table, a deck with
stacked SAFEs). Rule: never tune extraction on this set. Its first regex run is kept in
eval/results_heldout2_first_run.json.

Run: python eval/make_heldout2.py  -> writes eval/docs2/*.pdf and eval/heldout2_gold.json,
then checks that every gold evidence string appears verbatim in the PDF text the app reads.
Score: python scripts/eval_heldout.py --set 2 --regex
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fpdf import FPDF

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SYNTHETIC = "Synthetic document for a software evaluation. Not a real company, person, offer or document."

# Same schema as make_heldout.py. ("table", {"rows": [...], "widths": (...)}) sets column widths per table.
DOCS = [
    {
        "id": "h2_nvca_series_seed", "kind": "terms",
        "pages": [[
            ("h1", "NORTHWIND FOUNDRY, INC."),
            ("h2", "Summary of Terms for Proposed Private Placement of Series Seed Preferred Stock"),
            ("small", SYNTHETIC),
            ("p", "Issuer: Northwind Foundry, Inc., a Delaware corporation (the \"Company\")."),
            ("p", "Amount of Financing: An aggregate of $2,000,000, representing 2,000,000 shares of Series Seed."),
            ("p", "Price Per Share: $1.00 per share (the \"Original Purchase Price\"), based on a fully-diluted "
                  "pre-money valuation of $8,000,000 (the \"Pre-Money Valuation\")."),
            ("p", "Capitalization: The Pre-Money Valuation includes an unallocated option pool such that the pool "
                  "represents 10% of the fully-diluted post-closing capitalization."),
            ("p", "Liquidation Preference: One times the Original Purchase Price plus declared and unpaid dividends "
                  "on each share of Series Seed, with the balance of any proceeds paid to Common."),
        ], [
            ("p", "Antidilution Provisions: The conversion price of the Series Seed will be subject to a "
                  "broad-based weighted average adjustment to reduce dilution."),
            ("p", "Board of Directors: Three directors, one of whom shall be elected by holders of a majority of "
                  "the Series Seed."),
            ("p", "Participation Rights: Major Investors will have the right to participate on a pro rata basis in "
                  "subsequent issuances of equity securities of the Company."),
            ("p", "Founders' Stock: Shares held by the founders are subject to a repurchase right that lapses "
                  "monthly over a total of 48 months, with no shares released before the first anniversary."),
        ]],
        "gold": {
            "instrument": ["priced", "Series Seed Preferred Stock"],
            "investment_amount": [2_000_000, "An aggregate of $2,000,000"],
            "pre_money_valuation": [8_000_000, "pre-money valuation of $8,000,000"],
            "option_pool_post_pct": [0.10, "represents 10% of the fully-diluted post-closing capitalization"],
            "liq_pref_multiple": [1.0, "One times the Original Purchase Price"],
            "participating": [False, "with the balance of any proceeds paid to Common"],
            "anti_dilution": ["broad_weighted", "broad-based weighted average adjustment"],
            "pro_rata": [True, "participate on a pro rata basis"],
            "board_seats_investor": [1, "one of whom shall be elected by holders of a majority of the Series Seed"],
            "founder_vesting_months": [48, "lapses monthly over a total of 48 months"],
        },
    },
    {
        "id": "h2_yc_post_money_safe", "kind": "terms",
        "pages": [[
            ("h1", "ARBORLINE SOFTWARE, INC."),
            ("h2", "SAFE (Simple Agreement for Future Equity)"),
            ("small", SYNTHETIC),
            ("p", "THIS CERTIFIES THAT in exchange for the payment by Example Ventures I, L.P. (the \"Investor\") "
                  "of $300,000 (the \"Purchase Amount\") on or about December 1, 2026, Arborline Software, Inc. "
                  "(the \"Company\") issues to the Investor the right to certain shares of the Company's Capital "
                  "Stock, subject to the terms described below."),
            ("p", "This Safe is one of the forms available at the standard online repository and the Company and "
                  "the Investor agree that neither one has modified the form, except to fill in blanks."),
            ("p", "The \"Post-Money Valuation Cap\" is $15,000,000."),
            ("p", "1. Events. (a) Equity Financing. If there is an Equity Financing before the termination of this "
                  "Safe, on the initial closing of such Equity Financing, this Safe will automatically convert into "
                  "the number of shares of Safe Preferred Stock equal to the Purchase Amount divided by the "
                  "Conversion Price."),
        ]],
        "gold": {
            "instrument": ["safe_post", "Post-Money Valuation Cap"],
            "investment_amount": [300_000, "of $300,000 (the \"Purchase Amount\")"],
            "valuation_cap": [15_000_000, "The \"Post-Money Valuation Cap\" is $15,000,000."],
        },
    },
    {
        "id": "h2_uk_letter_negations", "kind": "terms",
        "pages": [[
            ("h1", "FENWICK & ROW LTD - HEADS OF TERMS"),
            ("small", SYNTHETIC),
            ("p", "Dear founders, further to our conversations we set out below the principal terms on which the "
                  "Investors would invest in the Company. Save for confidentiality, these heads are not binding."),
            ("p", "The Investors will subscribe for new A Ordinary Shares for a total of GBP 2,200,000 at a "
                  "pre-money valuation of GBP 9,000,000."),
            ("p", "Before Completion the ESOP will be enlarged so that it equals 12.5% on a fully-diluted "
                  "post-Completion basis."),
            ("p", "The A Ordinary Shares carry a 1x, non-participating liquidation preference."),
            ("p", "There will be no anti-dilution protection of any kind."),
            ("p", "The Investors will not take a seat on the board; they will instead have one observer."),
            ("p", "Founder shares will be subject to leaver provisions over 3 years from Completion."),
        ]],
        "gold": {
            "instrument": ["priced", "new A Ordinary Shares"],
            "investment_amount": [2_200_000, "a total of GBP 2,200,000"],
            "pre_money_valuation": [9_000_000, "pre-money valuation of GBP 9,000,000"],
            "option_pool_post_pct": [0.125, "equals 12.5% on a fully-diluted post-Completion basis"],
            "liq_pref_multiple": [1.0, "1x, non-participating liquidation preference"],
            "participating": [False, "non-participating"],
            "anti_dilution": ["none", "no anti-dilution protection of any kind"],
            "board_seats_investor": [0, "will not take a seat on the board"],
            "founder_vesting_months": [36, "leaver provisions over 3 years"],
        },
    },
    {
        "id": "h2_bsa_air_post_money", "kind": "terms",
        "pages": [[
            ("h1", "CIGALE ROBOTIQUE SAS"),
            ("h2", "BSA AIR - conditions de l'émission"),
            ("small", "Document synthétique pour une évaluation logicielle. Aucune société ni personne réelle."),
            ("p", "L'investisseur verse un prix de souscription global de 250 000 euros contre l'attribution de BSA AIR."),
            ("p", "Les BSA AIR donnent droit à des actions de préférence lors de la prochaine levée de fonds."),
            ("p", "Valorisation maximale retenue : 3,5 M€ post-money, en tenant compte de l'ensemble des BSA AIR émis."),
            ("p", "Taux de décote applicable : 20 % sur le prix du tour suivant."),
            ("p", "Clause NPF (nation la plus favorisée) : non applicable."),
        ]],
        "gold": {
            "instrument": ["safe_post", "3,5 M€ post-money"],
            "investment_amount": [250_000, "prix de souscription global de 250 000 euros"],
            "valuation_cap": [3_500_000, "Valorisation maximale retenue : 3,5 M€"],
            "discount": [0.20, "Taux de décote applicable : 20 %"],
            "mfn": [False, "(nation la plus favorisée) : non applicable"],
        },
    },
    {
        "id": "h2_two_column_table", "kind": "terms",
        "pages": [[
            ("h1", "Halcyon Freight - Series A key terms"),
            ("small", SYNTHETIC),
            ("table", {"widths": (60, 110), "rows": [
                ["Security", "Series A preferred"],
                ["Round size", "USD 4,000,000"],
                ["Pre-money valuation", "USD 16,000,000"],
                ["Option pool (post-money)", "10%"],
                ["Liquidation preference", "1x, participating, capped at 3x"],
                ["Anti-dilution", "Full ratchet"],
                ["Investor board seats", "2"],
                ["Pro rata", "Yes"],
                ["Founder vesting", "36 months"],
            ]}),
        ]],
        "gold": {
            "instrument": ["priced", "Series A preferred"],
            "investment_amount": [4_000_000, "USD 4,000,000"],
            "pre_money_valuation": [16_000_000, "USD 16,000,000"],
            "option_pool_post_pct": [0.10, "Option pool (post-money) 10%"],
            "liq_pref_multiple": [1.0, "1x, participating, capped at 3x"],
            "participating": [True, "1x, participating, capped at 3x"],
            "participation_cap_multiple": [3.0, "capped at 3x"],
            "anti_dilution": ["full_ratchet", "Full ratchet"],
            "board_seats_investor": [2, "Investor board seats 2"],
            "pro_rata": [True, "Pro rata Yes"],
            "founder_vesting_months": [36, "Founder vesting 36 months"],
        },
    },
    {
        "id": "h2_messy_versioned_table", "kind": "terms",
        "pages": [[
            ("h1", "pre-seed SAFE - tracker (shared w/ counsel)"),
            ("small", SYNTHETIC),
            ("p", "v1 column = what we were offered in Nov; AGREED column is final. Ignore v1."),
            ("table", {"widths": (28, 42, 42, 58), "rows": [
                ["term", "v1", "AGREED", "who / notes"],
                ["instr.", "pre-$ SAFE", "post-$ SAFE", "YC std form"],
                ["check", "$250K", "$350K", "angel syndicate"],
                ["cap", "$8M", "$9M post", "-"],
                ["disc.", "20%", "10%", "on next priced rd"],
                ["MFN", "yes", "n/a", "dropped"],
                ["pro-rata", "-", "side letter: yes", "lead only"],
            ]}),
        ]],
        "gold": {
            "instrument": ["safe_post", "post-$ SAFE"],
            "investment_amount": [350_000, "$350K"],
            "valuation_cap": [9_000_000, "$9M post"],
            "discount": [0.10, "10%"],
            "mfn": [False, "n/a"],
            "pro_rata": [True, "side letter: yes"],
        },
    },
    # ---------- decks ----------
    {
        "id": "h2_deck_stacked_safes", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Arborline"), ("p", "Inventory forecasting for independent pharmacies"), ("small", SYNTHETIC)],
            [("h1", "Traction"), ("p", "MRR: $42k (Nov 2026)"), ("p", "Net burn $60k / month")],
            [("h1", "Funding to date"), ("p", "Two SAFEs so far: $150k at a $6M post cap, then $300k at $15M post"),
             ("p", "Cash in bank today: $520k")],
            [("h1", "Team"), ("p", "6 full-time people, 4 in engineering")],
            [("h1", "This round"), ("p", "Now raising $1.5M on a post-money SAFE")],
        ],
        "gold": [
            ["mrr", 42_000, "MRR: $42k"],
            ["monthly_burn", 60_000, "Net burn $60k / month"],
            ["cash", 520_000, "Cash in bank today: $520k"],
            ["headcount", 6, "6 full-time people"],
            ["raise_amount", 1_500_000, "Now raising $1.5M"],
        ],
    },
    {
        "id": "h2_deck_french_kpis", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Cigale Robotique"), ("p", "Robots de tri pour centres de recyclage"), ("small", SYNTHETIC)],
            [("h1", "Chiffres clés"), ("p", "ARR annualisé : 850 k€"), ("p", "Équipe de 14 personnes"),
             ("p", "Burn mensuel net : 110 k€")],
            [("h1", "Financement"), ("p", "Trésorerie : 9 mois de runway"), ("p", "Nous levons 2 M€ en BSA AIR")],
        ],
        "gold": [
            ["arr", 850_000, "ARR annualisé : 850 k€"],
            ["headcount", 14, "Équipe de 14 personnes"],
            ["monthly_burn", 110_000, "Burn mensuel net : 110 k€"],
            ["runway_months", 9, "9 mois de runway"],
            ["raise_amount", 2_000_000, "Nous levons 2 M€"],
        ],
    },
]


def write_pdf(path: Path, pages: list, landscape: bool = False) -> None:
    pdf = FPDF(orientation="L" if landscape else "P", format="A4")
    pdf.core_fonts_encoding = "cp1252"  # core Helvetica can then print €, é, £
    pdf.set_auto_page_break(True, margin=15)
    pdf.set_margins(18, 18, 18)
    styles = {"h1": ("B", 18, 10), "h2": ("B", 13, 8), "p": ("", 10, 5.5), "small": ("I", 8, 5), "title": ("B", 32, 20)}
    for page in pages:
        pdf.add_page()
        for style, body in page:
            if style == "table":
                pdf.set_font("Helvetica", "", 10)
                with pdf.table(col_widths=body["widths"], text_align="LEFT") as t:
                    for row in body["rows"]:
                        r = t.row()
                        for cell in row:
                            r.cell(cell)
                pdf.ln(3)
                continue
            font, size, h = styles[style]
            if landscape and style == "p":
                size, h = 20, 14
            pdf.set_font("Helvetica", font, size)
            pdf.multi_cell(0, h, body, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
    pdf.output(str(path))


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from roundcheck.extract import norm
    from roundcheck.parse import pdf_pages

    (OUT / "docs2").mkdir(exist_ok=True)
    gold = {}
    for d in DOCS:
        path = OUT / "docs2" / f"{d['id']}.pdf"
        write_pdf(path, d["pages"], d.get("landscape", False))
        text = norm(" ".join(pdf_pages(path)))
        ev = d["gold"].values() if d["kind"] == "terms" else [g[1:] for g in d["gold"]]
        for _, evidence in ev:  # self-check: gold must be grounded in the text the app reads
            assert norm(evidence) in text, f"{d['id']}: evidence not in PDF text: {evidence!r}\n{text[:600]}"
        gold[d["id"]] = {"file": f"docs2/{d['id']}.pdf", "kind": d["kind"], "gold": d["gold"]}
    (OUT / "heldout2_gold.json").write_text(json.dumps(gold, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(DOCS)} PDFs to {OUT / 'docs2'} and heldout2_gold.json; all gold evidence found verbatim")


if __name__ == "__main__":
    main()
