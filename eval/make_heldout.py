"""Build the HELD-OUT evaluation set: 8 financing documents + 3 decks, all synthetic.

The extractor was never tuned on these files. The phrasings were written for this set on purpose
to differ from sample/ (the tuning set). Companies, people and investors are invented.

Run: python eval/make_heldout.py  -> writes eval/docs/*.pdf and eval/heldout_gold.json,
then checks that every gold evidence string appears verbatim in the PDF text the app reads.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fpdf import FPDF

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SYNTHETIC = "Synthetic document for a software evaluation. Not a real company, person, offer or document."

# Each doc: id, kind ("terms" | "claims"), pages = list of pages, each a list of (style, text | rows).
# gold for terms: key -> [value, evidence]; a key that is absent means the document does not state it.
# gold for claims: list of [metric, value, evidence].
DOCS = [
    {
        "id": "ts1_priced_1x_nonpart", "kind": "terms",
        "pages": [[
            ("h1", "BRIGHTFERN LABS SAS"),
            ("h2", "Indicative Terms - Series A Preferred Financing"),
            ("small", SYNTHETIC),
            ("p", "These indicative terms are not binding, save for the confidentiality and governing law paragraphs."),
            ("p", "Securities: Series A Preferred Shares of the Company."),
            ("p", "Aggregate Proceeds: EUR 3,000,000, of which the lead investor commits EUR 2,000,000."),
            ("p", "Valuation: EUR 12,000,000 pre-money on a fully diluted basis, including an unallocated "
                  "employee option pool equal to 10% of the post-money capitalisation."),
            ("p", "Liquidation Preference: On a liquidation or a sale of the Company, each Series A holder receives "
                  "the greater of (i) 1x its original subscription price plus declared but unpaid dividends and "
                  "(ii) the amount it would receive on conversion into ordinary shares. The Series A is non-participating."),
        ], [
            ("p", "Anti-dilution: Broad-based weighted average."),
            ("p", "Board: Five directors - three nominated by the founders, one by the Series A investors and one "
                  "independent director agreed by both."),
            ("p", "Pro rata rights: Major Investors may take up new securities in future rounds pro rata to their holdings."),
            ("p", "Founder Vesting: Each founder's shares vest monthly over 48 months, with a 12-month cliff."),
            ("p", "Information rights: monthly management accounts and the annual budget."),
        ]],
        "gold": {
            "instrument": ["priced", "Series A Preferred Shares"],
            "investment_amount": [3_000_000, "Aggregate Proceeds: EUR 3,000,000"],
            "pre_money_valuation": [12_000_000, "EUR 12,000,000 pre-money"],
            "option_pool_post_pct": [0.10, "employee option pool equal to 10% of the post-money capitalisation"],
            "liq_pref_multiple": [1.0, "1x its original subscription price"],
            "participating": [False, "The Series A is non-participating."],
            "anti_dilution": ["broad_weighted", "Broad-based weighted average."],
            "pro_rata": [True, "pro rata to their holdings"],
            "board_seats_investor": [1, "one by the Series A investors"],
            "founder_vesting_months": [48, "vest monthly over 48 months"],
        },
    },
    {
        "id": "ts2_priced_2x_participating_uncapped", "kind": "terms",
        "pages": [[
            ("h1", "TIDEWATER ANALYTICS, INC."),
            ("h2", "Series Seed Preferred Stock - Summary of Terms"),
            ("small", SYNTHETIC),
            ("p", "Offering Size: up to $1,750,000 of Series Seed Preferred Stock (the \"Offering\")."),
            ("p", "Pre-Money Valuation: $6,500,000, which includes a post-closing available option pool of 15%."),
            ("p", "Liquidation Preference: Two times (2x) the Original Issue Price, after which the Series Seed "
                  "shares in the remaining proceeds with the Common Stock on an as-converted basis, with no "
                  "ceiling on that participation."),
            ("p", "Anti-dilution: Customary broad-based weighted average protection."),
            ("p", "Board Composition: Three seats in total; the holders of Series Seed elect one (1) director."),
            ("p", "Founder Stock: subject to four-year vesting with a one-year cliff."),
            ("p", "Future Rounds: No pro rata rights are granted under this Offering."),
        ]],
        "gold": {
            "instrument": ["priced", "Series Seed Preferred Stock"],
            "investment_amount": [1_750_000, "Offering Size: up to $1,750,000"],
            "pre_money_valuation": [6_500_000, "Pre-Money Valuation: $6,500,000"],
            "option_pool_post_pct": [0.15, "post-closing available option pool of 15%"],
            "liq_pref_multiple": [2.0, "Two times (2x) the Original Issue Price"],
            "participating": [True, "shares in the remaining proceeds with the Common Stock on an as-converted basis"],
            "anti_dilution": ["broad_weighted", "broad-based weighted average protection"],
            "pro_rata": [False, "No pro rata rights are granted"],
            "board_seats_investor": [1, "the holders of Series Seed elect one (1) director"],
            "founder_vesting_months": [48, "four-year vesting with a one-year cliff"],
        },
    },
    {
        "id": "ts3_priced_full_ratchet_2_seats", "kind": "terms",
        "pages": [[
            ("h1", "KESTREL GRID GMBH"),
            ("h2", "Term Sheet - Series A Financing"),
            ("small", SYNTHETIC),
            ("p", "Instrument: Series A Preferred Shares."),
            ("p", "Investment Amount: EUR 5,000,000."),
            ("p", "Pre-Money Valuation: EUR 20,000,000."),
            ("p", "Option Pool: An employee option pool of 12% of the fully diluted post-money share capital shall "
                  "be created prior to Closing."),
            ("p", "Liquidation Preference: 1.5x the invested amount, non-participating."),
            ("p", "Anti-Dilution Protection: Full ratchet in the event of a down round within 24 months of Closing."),
            ("p", "Board: The Investors shall be entitled to appoint two (2) members of a five-member Board of Directors."),
            ("p", "Pre-emption: Investors have a right to subscribe pro rata in future issuances."),
            ("p", "Founder Shares: subject to reverse vesting over 36 months."),
        ]],
        "gold": {
            "instrument": ["priced", "Series A Preferred Shares"],
            "investment_amount": [5_000_000, "Investment Amount: EUR 5,000,000"],
            "pre_money_valuation": [20_000_000, "Pre-Money Valuation: EUR 20,000,000"],
            "option_pool_post_pct": [0.12, "employee option pool of 12%"],
            "liq_pref_multiple": [1.5, "1.5x the invested amount, non-participating"],
            "participating": [False, "non-participating"],
            "anti_dilution": ["full_ratchet", "Full ratchet in the event of a down round"],
            "pro_rata": [True, "subscribe pro rata in future issuances"],
            "board_seats_investor": [2, "appoint two (2) members"],
            "founder_vesting_months": [36, "reverse vesting over 36 months"],
        },
    },
    {
        "id": "safe1_post_money_cap_only", "kind": "terms",
        "pages": [[
            ("h1", "PELLUCID SYSTEMS, INC."),
            ("h2", "SAFE (Simple Agreement for Future Equity)"),
            ("small", SYNTHETIC),
            ("p", "In return for a payment of $500,000 (the \"Purchase Amount\"), the Company grants the Investor "
                  "the right to receive shares of its capital stock on the terms below."),
            ("p", "Valuation Cap: $10,000,000, measured on a post-money basis, meaning the cap already counts the "
                  "shares issued on conversion of this SAFE and of every other SAFE."),
            ("p", "Conversion: at the next equity financing, this SAFE converts at the price per share implied by "
                  "the Valuation Cap."),
            ("p", "Side letter: the Investor may buy its pro rata share of the equity financing in which this SAFE converts."),
        ]],
        "gold": {
            "instrument": ["safe_post", "measured on a post-money basis"],
            "investment_amount": [500_000, "$500,000 (the \"Purchase Amount\")"],
            "valuation_cap": [10_000_000, "Valuation Cap: $10,000,000"],
            "pro_rata": [True, "buy its pro rata share"],
        },
    },
    {
        "id": "safe2_discount_only", "kind": "terms",
        "pages": [[
            ("h1", "OAKMOSS HEALTH SAS"),
            ("h2", "Simple Agreement for Future Equity - post-money, discount only"),
            ("small", SYNTHETIC),
            ("p", "Purchase Amount: EUR 150,000."),
            ("p", "Discount Rate: 85%"),
            ("p", "Valuation Cap: none."),
            ("p", "On an equity financing, the Investor receives shares at the price paid by the new investors "
                  "multiplied by the Discount Rate."),
            ("p", "Most Favored Nation: not applicable to this instrument."),
        ]],
        "gold": {
            "instrument": ["safe_post", "post-money, discount only"],
            "investment_amount": [150_000, "Purchase Amount: EUR 150,000."],
            "discount": [0.15, "Discount Rate: 85%"],
            "mfn": [False, "Most Favored Nation: not applicable"],
        },
    },
    {
        "id": "safe3_pre_money_cap_mfn", "kind": "terms",
        "pages": [[
            ("h1", "QUILLON DATA LTD"),
            ("h2", "Pre-Money SAFE - Key Terms"),
            ("small", SYNTHETIC),
            ("p", "Investment amount: $250,000, payable by wire at signing."),
            ("p", "Valuation cap: $5,000,000 pre-money. Shares issued on conversion of SAFEs are not counted in the "
                  "capitalisation used for the cap."),
            ("p", "Discount: 20%."),
            ("p", "Most Favoured Nation: if, before this SAFE converts, the Company issues another convertible "
                  "instrument on better terms, the Investor may elect to take those terms instead."),
        ]],
        "gold": {
            "instrument": ["safe_pre", "Pre-Money SAFE"],
            "investment_amount": [250_000, "Investment amount: $250,000"],
            "valuation_cap": [5_000_000, "Valuation cap: $5,000,000 pre-money"],
            "discount": [0.20, "Discount: 20%."],
            "mfn": [True, "Most Favoured Nation"],
        },
    },
    {
        "id": "bsa_air_french", "kind": "terms",
        "pages": [[
            ("h1", "MARELLE BIO SAS"),
            ("h2", "Résumé des principaux termes - émission de BSA AIR"),
            ("small", "Document synthétique pour une évaluation logicielle. Aucune société ni personne réelle."),
            ("p", "Instrument : bons de souscription d'actions « accord d'investissement rapide » (BSA AIR)."),
            ("p", "Montant de souscription : 400 000 €, versé à la signature."),
            ("p", "Valorisation plafond : 4 000 000 € (pré-monnaie)."),
            ("p", "Décote : 15 % sur le prix par action du prochain tour qualifiant."),
            ("p", "Durée : les BSA AIR sont exercés au plus tard 24 mois après leur émission."),
            ("p", "Clause de la nation la plus favorisée (MFN) : applicable."),
        ]],
        "gold": {
            "instrument": ["safe_pre", "(pré-monnaie)"],
            "investment_amount": [400_000, "Montant de souscription : 400 000 €"],
            "valuation_cap": [4_000_000, "Valorisation plafond : 4 000 000 €"],
            "discount": [0.15, "Décote : 15 %"],
            "mfn": [True, "(MFN) : applicable"],
        },
    },
    {
        "id": "messy_table_seed", "kind": "terms",
        "pages": [[
            ("h1", "Lumenhaus Robotics - seed round, deal summary v3"),
            ("small", SYNTHETIC),
            ("p", "Notes from the call, cleaned up. Figures below replace the ones in v2."),
            ("table", [
                ["Item", "Proposal", "Comment"],
                ["Round", "Seed, priced (pref. shares)", "lead + 3 angels"],
                ["Ticket", "€1.5m", "1,500 k€ in total"],
                ["Pre-money", "6,000 k€", "fully diluted"],
                ["ESOP", "8 % post", "top-up before close"],
                ["Liq. pref", "1x non-part.", "standard"],
                ["Anti-dil.", "broad-based WA", ""],
                ["Board", "1 investor seat out of 3", ""],
                ["Vesting", "4 yrs / 1 yr cliff", "founders only"],
            ]),
            ("p", "Open points: legal counsel, closing date (target end of Q1)."),
        ]],
        "gold": {
            "instrument": ["priced", "Seed, priced (pref. shares)"],
            "investment_amount": [1_500_000, "€1.5m"],
            "pre_money_valuation": [6_000_000, "6,000 k€"],
            "option_pool_post_pct": [0.08, "8 % post"],
            "liq_pref_multiple": [1.0, "1x non-part."],
            "participating": [False, "1x non-part."],
            "anti_dilution": ["broad_weighted", "broad-based WA"],
            "board_seats_investor": [1, "1 investor seat out of 3"],
            "founder_vesting_months": [48, "4 yrs / 1 yr cliff"],
        },
    },
    # ---------- decks ----------
    {
        "id": "deckA_brightfern", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Brightfern Labs"), ("p", "Lab scheduling software for contract research labs"), ("small", SYNTHETIC)],
            [("h1", "Traction"), ("p", "€1.2M ARR, growing 9% month on month"), ("p", "48 paying labs in 6 countries")],
            [("h1", "Team"), ("p", "23 people across Paris and Lisbon")],
            [("h1", "The ask"), ("p", "Raising €3M Series A"), ("p", "Current runway: 14 months at today's spend")],
        ],
        "gold": [
            ["arr", 1_200_000, "€1.2M ARR"],
            ["headcount", 23, "23 people"],
            ["raise_amount", 3_000_000, "Raising €3M"],
            ["runway_months", 14, "Current runway: 14 months"],
        ],
    },
    {
        "id": "deckB_tidewater", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Tidewater Analytics"), ("p", "Port congestion forecasts for freight forwarders"), ("small", SYNTHETIC)],
            [("h1", "Where we are"), ("p", "Annual recurring revenue of $640k"), ("p", "Monthly burn ~$85k")],
            [("h1", "Team"), ("p", "We are a team of 9 (7 engineers, 2 commercial)")],
            [("h1", "Financing"), ("p", "18 months runway before this round")],
        ],
        "gold": [
            ["arr", 640_000, "Annual recurring revenue of $640k"],
            ["monthly_burn", 85_000, "Monthly burn ~$85k"],
            ["headcount", 9, "We are a team of 9"],
            ["runway_months", 18, "18 months runway"],
        ],
    },
    {
        "id": "deckC_kestrel", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Kestrel Grid"), ("p", "Grid-edge battery orchestration"), ("small", SYNTHETIC)],
            [("h1", "KPIs (Dec. 2026)"), ("p", "ARR 2,4 M€"), ("p", "Effectif : 41 FTE"), ("p", "Runway: ~20 months")],
            [("h1", "Use of funds"), ("p", "EUR 5,000,000 to scale to 3 new markets")],
        ],
        "gold": [
            ["arr", 2_400_000, "ARR 2,4 M€"],
            ["headcount", 41, "41 FTE"],
            ["runway_months", 20, "Runway: ~20 months"],
        ],
    },
]


def write_pdf(path: Path, pages: list, landscape: bool = False) -> None:
    pdf = FPDF(orientation="L" if landscape else "P", format="A4")
    pdf.core_fonts_encoding = "cp1252"  # core Helvetica can then print €, é, «»
    pdf.set_auto_page_break(True, margin=15)
    pdf.set_margins(18, 18, 18)
    styles = {"h1": ("B", 18, 10), "h2": ("B", 13, 8), "p": ("", 10, 5.5), "small": ("I", 8, 5), "title": ("B", 32, 20)}
    for page in pages:
        pdf.add_page()
        for style, body in page:
            if style == "table":
                pdf.set_font("Helvetica", "", 10)
                with pdf.table(col_widths=(30, 70, 70), text_align="LEFT") as t:
                    for row in body:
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

    (OUT / "docs").mkdir(exist_ok=True)
    gold = {}
    for d in DOCS:
        path = OUT / "docs" / f"{d['id']}.pdf"
        write_pdf(path, d["pages"], d.get("landscape", False))
        text = norm(" ".join(pdf_pages(path)))
        ev = d["gold"].values() if d["kind"] == "terms" else [g[1:] for g in d["gold"]]
        for _, evidence in ev:  # self-check: gold must be grounded in the text the app reads
            assert norm(evidence) in text, f"{d['id']}: evidence not in PDF text: {evidence!r}"
        gold[d["id"]] = {"file": f"docs/{d['id']}.pdf", "kind": d["kind"], "gold": d["gold"]}
    (OUT / "heldout_gold.json").write_text(json.dumps(gold, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(DOCS)} PDFs to {OUT / 'docs'} and heldout_gold.json; all gold evidence found verbatim")


if __name__ == "__main__":
    main()
