"""Build HELD-OUT SET 4: 6 financing documents (one DOCX) + 1 deck, all synthetic, written on 17 Dec 2026.

Written BEFORE the 17 Dec extraction changes (short quotes backed by a label on the same line, row context in the
follow-up call, concurrent calls) and never used to tune rules. New here, compared with sets 1-3:
- a two-column term table whose value cells are bare ("$3M", "1x", "10%", "Yes"), under labels not used before;
- a long term sheet with terms spread over four pages between boilerplate clauses;
- a DOCX term sheet (paragraphs + a table), read with parse.docx_pages;
- a post-money SAFE that never says "MFN", "discount" or "pro rata";
- a pre-money SAFE written as terse bullets;
- a priced round with capped participation written as "up to 3x";
- a deck with abbreviations ("$140K/mo", "22 mo.", "27 FTEs").

Run: python eval/make_heldout4.py  -> writes eval/docs4/* and eval/heldout4_gold.json, then checks that every gold
evidence string appears verbatim in the text the app reads (pdf_pages / docx_pages).
Score: python scripts/eval_heldout.py --set 4 --regex   (or --hosted)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SYNTHETIC = "Synthetic document for a software evaluation. Not a real company, person, offer or document."
BOILER = ("This clause is part of a non-binding summary. Nothing in this section creates an obligation of either "
          "party until definitive agreements are signed, save for confidentiality, costs and governing law. "
          "Each party bears its own advisers' fees unless the definitive agreements provide otherwise.")

DOCS = [
    {
        "id": "h4_bare_table", "kind": "terms",
        "pages": [[
            ("h1", "Harrowgate Robotics Ltd - Series Seed key terms"),
            ("small", SYNTHETIC),
            ("p", "Summary agreed on the call. All money in US dollars."),
            ("table", {"widths": (85, 85), "rows": [
                ["Term", "Agreed"],
                ["Security", "Series Seed Preferred"],
                ["Capital in", "$3M"],
                ["Valuation (pre)", "$15M"],
                ["Preference multiple", "1x"],
                ["Participation", "No"],
                ["Unallocated pool (post-close)", "10%"],
                ["Investor directors", "1"],
                ["Down-round protection", "Broad-based WA"],
                ["Follow-on right", "Yes"],
            ]}),
        ]],
        "gold": {
            "instrument": ["priced", "Series Seed Preferred"],
            "investment_amount": [3_000_000, "Capital in $3M"],
            "pre_money_valuation": [15_000_000, "Valuation (pre) $15M"],
            "liq_pref_multiple": [1.0, "Preference multiple 1x"],
            "participating": [False, "Participation No"],
            "option_pool_post_pct": [0.10, "Unallocated pool (post-close) 10%"],
            "board_seats_investor": [1, "Investor directors 1"],
            "anti_dilution": ["broad_weighted", "Broad-based WA"],
            "pro_rata": [True, "Follow-on right Yes"],
        },
    },
    {
        "id": "h4_long_multipage", "kind": "terms",
        "pages": [[
            ("h1", "CINDERWELL THERAPEUTICS, INC."),
            ("h2", "Summary of Principal Terms - Series B Preferred Stock"),
            ("small", SYNTHETIC),
            ("p", "1. Parties. Cinderwell Therapeutics, Inc. (the Company) and Example Life Science Partners IV "
                  "(the Lead Investor) together with other investors approved by the Lead Investor."),
            ("p", "2. Status. " + BOILER),
            ("p", "3. Securities. The Company will issue shares of Series B Preferred Stock for an aggregate "
                  "subscription price of USD 9,000,000 at a single closing."),
            ("p", "4. Use of proceeds. Clinical development of the lead programme and general corporate purposes."),
        ], [
            ("p", "5. Costs. " + BOILER),
            ("p", "6. Valuation. The pre-money valuation of the Company shall be USD 36,000,000 on a fully "
                  "diluted basis, including the reserve described in section 9."),
            ("p", "7. Dividends. Non-cumulative, when and if declared by the Board."),
            ("p", "8. Conversion. Each share converts into common stock at the holder's option, one for one."),
        ], [
            ("p", "9. Equity reserve. Before the closing, the Company will set aside an unallocated employee "
                  "option reserve of 9% of the fully diluted post-money capitalisation."),
            ("p", "10. Liquidation. On a liquidation event the Series B holders receive first an amount equal to "
                  "1.5 times the Original Issue Price, and after that do not share in the remaining proceeds."),
            ("p", "11. Confidentiality. " + BOILER),
        ], [
            ("p", "12. Price-based adjustment. The conversion price is adjusted on a customary broad-based "
                  "weighted average basis."),
            ("p", "13. Board composition. The Board shall have five directors, two of whom shall be designated "
                  "by the Series B holders."),
            ("p", "14. Founder stock. Founder shares are subject to vesting over 36 months from the closing."),
            ("p", "15. Governing law. Delaware."),
        ]],
        "gold": {
            "instrument": ["priced", "Series B Preferred Stock"],
            "investment_amount": [9_000_000, "aggregate subscription price of USD 9,000,000"],
            "pre_money_valuation": [36_000_000, "The pre-money valuation of the Company shall be USD 36,000,000"],
            "option_pool_post_pct": [0.09, "option reserve of 9% of the fully diluted post-money capitalisation"],
            "liq_pref_multiple": [1.5, "1.5 times the Original Issue Price"],
            "participating": [False, "do not share in the remaining proceeds"],
            "anti_dilution": ["broad_weighted", "broad-based weighted average"],
            "board_seats_investor": [2, "two of whom shall be designated by the Series B holders"],
            "founder_vesting_months": [36, "vesting over 36 months"],
        },
    },
    {
        "id": "h4_docx_terms", "kind": "terms", "docx": True,
        "paragraphs": [
            "VELDMOOR FOODS B.V. - SEED TERM SHEET (NON-BINDING)",
            SYNTHETIC,
            "The Investor subscribes for Seed Preferred Shares as set out below.",
            "Governance: the Investor nominates one non-executive director.",
            "Founders' shares vest over four years with a twelve-month cliff.",
        ],
        "table": [
            ["Heading", "Position"],
            ["Subscription amount", "EUR 1,800,000"],
            ["Pre-money valuation", "EUR 7,200,000"],
            ["Liquidation preference", "1x, non-participating"],
            ["Anti-dilution", "full ratchet"],
            ["ESOP (post-money)", "12%"],
        ],
        "gold": {
            "instrument": ["priced", "Seed Preferred Shares"],
            "investment_amount": [1_800_000, "Subscription amount | EUR 1,800,000"],
            "pre_money_valuation": [7_200_000, "Pre-money valuation | EUR 7,200,000"],
            "liq_pref_multiple": [1.0, "1x, non-participating"],
            "participating": [False, "non-participating"],
            "anti_dilution": ["full_ratchet", "full ratchet"],
            "option_pool_post_pct": [0.12, "ESOP (post-money) | 12%"],
            "board_seats_investor": [1, "the Investor nominates one non-executive director"],
            "founder_vesting_months": [48, "vest over four years"],
        },
    },
    {
        "id": "h4_safe_unusual", "kind": "terms",
        "pages": [[
            ("h1", "BRACKENRIDGE SOFTWARE CORP."),
            ("h2", "Simple Agreement for Future Equity"),
            ("small", SYNTHETIC),
            ("p", "In exchange for the payment by the Holder of US$750,000 (the Consideration), the Company "
                  "issues to the Holder the right to certain shares of its capital stock, as set out below."),
            ("p", "Post-Money Valuation Ceiling: US$9,000,000."),
            ("p", "Conversion price reduction: new-round price minus 20 percent."),
            ("p", "Equal treatment: if the Company later issues convertible instruments on terms more favourable "
                  "to their holders, the Holder may elect to adopt those terms."),
            ("p", "The Holder may purchase its proportionate share of the next Equity Financing on the same terms "
                  "as the new investors."),
        ]],
        "gold": {
            "instrument": ["safe_post", "Post-Money Valuation Ceiling"],
            "investment_amount": [750_000, "US$750,000 (the Consideration)"],
            "valuation_cap": [9_000_000, "Post-Money Valuation Ceiling: US$9,000,000."],
            "discount": [0.20, "new-round price minus 20 percent"],
            "mfn": [True, "the Holder may elect to adopt those terms"],
            "pro_rata": [True, "may purchase its proportionate share of the next Equity Financing"],
        },
    },
    {
        "id": "h4_safe_pre_bullets", "kind": "terms",
        "pages": [[
            ("h1", "Fernhill Audio - angel SAFE (pre-money)"),
            ("small", SYNTHETIC),
            ("p", "- Type: SAFE, pre-money valuation cap"),
            ("p", "- Cheque: $200k"),
            ("p", "- Cap: $6M pre"),
            ("p", "- Discount: 25%"),
            ("p", "- MFN: no"),
            ("p", "- Pro-rata: no"),
        ]],
        "gold": {
            "instrument": ["safe_pre", "SAFE, pre-money valuation cap"],
            "investment_amount": [200_000, "Cheque: $200k"],
            "valuation_cap": [6_000_000, "Cap: $6M pre"],
            "discount": [0.25, "Discount: 25%"],
            "mfn": [False, "MFN: no"],
            "pro_rata": [False, "Pro-rata: no"],
        },
    },
    {
        "id": "h4_capped_participation", "kind": "terms",
        "pages": [[
            ("h1", "OPALINE GRID SAS - Series A memo"),
            ("small", SYNTHETIC),
            ("p", "We propose to put in EUR 6,000,000 for Series A Preferred Shares, valuing the company at "
                  "EUR 24,000,000 before the new money."),
            ("p", "On exit, Series A gets its money back first (1x) and then also takes its share of what is left, "
                  "with total proceeds per share limited to 3x the issue price."),
            ("p", "We will ask for two seats on a seven-person board."),
            ("p", "No anti-dilution protection is requested."),
        ]],
        "gold": {
            "instrument": ["priced", "Series A Preferred Shares"],
            "investment_amount": [6_000_000, "EUR 6,000,000 for Series A Preferred Shares"],
            "pre_money_valuation": [24_000_000, "EUR 24,000,000 before the new money"],
            "liq_pref_multiple": [1.0, "gets its money back first (1x)"],
            "participating": [True, "then also takes its share of what is left"],
            "participation_cap_multiple": [3.0, "limited to 3x the issue price"],
            "board_seats_investor": [2, "two seats on a seven-person board"],
            "anti_dilution": ["none", "No anti-dilution protection"],
        },
    },
    # ---------- deck ----------
    {
        "id": "h4_deck_abbrev", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Harrowgate"), ("p", "Warehouse picking robots, leased by the month"), ("small", SYNTHETIC)],
            [("h1", "Traction"), ("p", "Annualised revenue (ARR): $2.3 million"), ("p", "27 FTEs, 19 in engineering")],
            [("h1", "Cash"), ("p", "Net burn $140K/mo"), ("p", "Cash in the bank: $3.1M"), ("p", "Runway: 22 mo.")],
            [("h1", "The ask"), ("p", "Raising $8M Series A to open two new sites")],
        ],
        "gold": [
            ["arr", 2_300_000, "Annualised revenue (ARR): $2.3 million"],
            ["headcount", 27, "27 FTEs"],
            ["monthly_burn", 140_000, "Net burn $140K/mo"],
            ["cash", 3_100_000, "Cash in the bank: $3.1M"],
            ["runway_months", 22, "Runway: 22 mo."],
            ["raise_amount", 8_000_000, "Raising $8M"],
        ],
    },
]


def write_docx(path: Path, d: dict) -> None:
    import docx
    doc = docx.Document()
    for p in d["paragraphs"]:
        doc.add_paragraph(p)
    t = doc.add_table(rows=len(d["table"]), cols=len(d["table"][0]))
    for i, row in enumerate(d["table"]):
        for j, cell in enumerate(row):
            t.cell(i, j).text = cell
    doc.save(str(path))


def main() -> None:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(OUT))
    from make_heldout3 import write_pdf  # same PDF styles as set 3
    from roundcheck.extract import norm
    from roundcheck.parse import docx_pages, pdf_pages

    (OUT / "docs4").mkdir(exist_ok=True)
    gold = {}
    for d in DOCS:
        name = f"{d['id']}.{'docx' if d.get('docx') else 'pdf'}"
        path = OUT / "docs4" / name
        if d.get("docx"):
            write_docx(path, d)
            text = norm(" ".join(docx_pages(path)))
        else:
            write_pdf(path, d["pages"], d.get("landscape", False))
            text = norm(" ".join(pdf_pages(path)))
        ev = d["gold"].values() if d["kind"] == "terms" else [g[1:] for g in d["gold"]]
        for _, evidence in ev:  # self-check: gold must be grounded in the text the app reads
            assert norm(evidence) in text, f"{d['id']}: evidence not in document text: {evidence!r}\n{text[:800]}"
        gold[d["id"]] = {"file": f"docs4/{name}", "kind": d["kind"], "gold": d["gold"]}
    (OUT / "heldout4_gold.json").write_text(json.dumps(gold, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(DOCS)} documents to {OUT / 'docs4'} and heldout4_gold.json; all gold evidence found")


if __name__ == "__main__":
    main()
