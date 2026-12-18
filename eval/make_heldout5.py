"""Build HELD-OUT SET 5: 8 financing documents (one DOCX, one French) + 1 deck, all synthetic, written on 18 Dec 2026.

Written without reading the extraction rules or their tests, and never used to tune rules. Same gold format as set 4:
a key the document does not settle is left out of "gold", so any value returned for it counts as a false positive.

Run: python eval/make_heldout5.py  -> writes docs5/* and heldout5_gold.json next to this file, then checks that every
gold evidence string appears verbatim in the text the app reads (pdf_pages / docx_pages).
Outside eval/, put both the repo and its eval folder on PYTHONPATH.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SYNTHETIC = "Synthetic document for a software evaluation. Not a real company, person, offer or document."
SYNTHETIC_FR = "Document fictif pour l'évaluation d'un logiciel. Société, personnes et offre inventées."

DOCS = [
    {
        "id": "h5_heads_of_terms", "kind": "terms",
        "pages": [[
            ("h1", "TALLOWMERE DIAGNOSTICS LIMITED"),
            ("h2", "Heads of Terms for an investment round"),
            ("small", SYNTHETIC),
            ("p", "1. The round. The Investors will together subscribe £5,500,000 in cash for newly created Series A "
                  "Preference Shares, all payable at completion. Sable Quay Ventures leads the round."),
            ("p", "2. Price. The subscription price is set on the footing that the Company is worth £19,500,000 "
                  "immediately before the new money is received, counting all shares, options and warrants."),
            ("p", "3. Shares for future hires. At completion, ungranted shares equal to 11 per cent. of the fully "
                  "diluted share capital, as enlarged by the round, will be held back for employees."),
            ("p", "4. Return of capital. If the Company is sold or wound up, holders of Series A shares are first "
                  "repaid 1x their subscription price, rather than the 2x proposed earlier. They take no part in "
                  "the balance, which belongs to the ordinary shareholders, unless they convert."),
            ("p", "5. Price protection. Should the Company issue shares below the Series A price, the conversion rate "
                  "is corrected using the broad-based weighted average formula."),
        ], [
            ("p", "6. Directors. The Investors may together appoint two directors to a board of six."),
            ("p", "7. Later issues. Each Investor may subscribe for new shares in any later issue in proportion to "
                  "its holding, so as to keep its percentage."),
            ("p", "8. Founders. Each founder's shares are earned in equal monthly portions across three years from "
                  "completion. Anything not yet earned is forfeited if the founder leaves."),
            ("p", "9. Warranties. The founders' total liability under the warranties is limited to £150,000 each, "
                  "and claims must be notified within 18 months of completion."),
            ("p", "10. Reserved matters. Decisions on the agreed list need the consent of holders of 60% of the "
                  "Series A shares."),
            ("p", "11. Exclusivity. The Company will not solicit other offers for 45 days."),
        ]],
        "gold": {
            "instrument": ["priced", "Series A Preference Shares"],
            "investment_amount": [5_500_000, "subscribe £5,500,000 in cash"],
            "pre_money_valuation": [19_500_000, "worth £19,500,000 immediately before the new money is received"],
            "option_pool_post_pct": [0.11, "11 per cent. of the fully diluted share capital, as enlarged by the round"],
            "liq_pref_multiple": [1.0, "first repaid 1x their subscription price"],
            "participating": [False, "They take no part in the balance"],
            "anti_dilution": ["broad_weighted", "broad-based weighted average formula"],
            "board_seats_investor": [2, "The Investors may together appoint two directors"],
            "pro_rata": [True, "may subscribe for new shares in any later issue in proportion to its holding"],
            "founder_vesting_months": [36, "earned in equal monthly portions across three years"],
        },
    },
    {
        "id": "h5_lettre_fr", "kind": "terms",
        "pages": [[
            ("h1", "LUMIVERRE SAS"),
            ("h2", "Lettre d'intention - entrée au capital"),
            ("small", SYNTHETIC_FR),
            ("p", "Article 1 - Opération. Le Fonds et ses co-investisseurs apporteront à la Société un montant total "
                  "de 4 200 000 €, en souscrivant des actions de préférence de catégorie A (les ADP A)."),
            ("p", "Article 2 - Prix. La valeur de la Société avant l'augmentation de capital est arrêtée à "
                  "12 600 000 €, sur une base entièrement diluée."),
            ("p", "Article 3 - Salariés. Un plan de BSPCE non attribués sera mis en place, représentant 8 % du "
                  "capital entièrement dilué après l'opération."),
            ("p", "Article 4 - Répartition du prix de cession. Les titulaires d'ADP A reçoivent d'abord une fois "
                  "leur prix de souscription. Ils participent ensuite au partage du solde avec les autres "
                  "actionnaires, en proportion du capital détenu et sans plafond."),
            ("p", "Article 5 - Émission à un prix inférieur. Le Fonds bénéficie d'un ajustement selon la méthode de "
                  "la moyenne pondérée large (broad-based weighted average)."),
        ], [
            ("p", "Article 6 - Gouvernance. Le conseil d'administration comptera cinq membres, dont un désigné par "
                  "le Fonds."),
            ("p", "Article 7 - Fondateurs. Les fondateurs acquièrent définitivement leurs actions de façon "
                  "progressive sur 48 mois, avec une première échéance au bout de 12 mois."),
            ("p", "Article 8 - Exclusivité. La Société s'interdit de négocier avec un tiers pendant 60 jours."),
            ("p", "Article 9 - Frais. Les frais de conseil du Fonds sont pris en charge par la Société dans la "
                  "limite de 35 000 € hors taxes."),
        ]],
        "gold": {
            "instrument": ["priced", "actions de préférence de catégorie A"],
            "investment_amount": [4_200_000, "un montant total de 4 200 000 €"],
            "pre_money_valuation": [12_600_000, "avant l'augmentation de capital est arrêtée à 12 600 000 €"],
            "option_pool_post_pct": [0.08, "8 % du capital entièrement dilué après l'opération"],
            "liq_pref_multiple": [1.0, "reçoivent d'abord une fois leur prix de souscription"],
            "participating": [True, "Ils participent ensuite au partage du solde"],
            "anti_dilution": ["broad_weighted", "broad-based weighted average"],
            "board_seats_investor": [1, "dont un désigné par le Fonds"],
            "founder_vesting_months": [48, "progressive sur 48 mois"],
        },
    },
    {   # exit preference and price protection are truly open here
        "id": "h5_docx_seed", "kind": "terms", "docx": True,
        "paragraphs": [
            "PEPPERCOMBE ROBOTICS, INC. - OUTLINE OF SEED FINANCING",
            SYNTHETIC,
            "Ostler Lane Capital (the Fund) has agreed the outline below with the founders. It is not binding.",
            "Control: the board will have three members. The Fund fills one of these places and the founders fill "
            "the other two.",
            "Founders: unvested founder stock is released month by month over the next 30 months. Staff option "
            "grants follow the usual 48-month schedule.",
            "Keeping pace: the Fund is entitled, though not obliged, to buy enough of each new issue to hold its "
            "percentage steady.",
            "Investors participating in a later round will be asked to sign the same stockholders' agreement.",
            "How sale proceeds are divided, and what happens if a later round is cheaper, is left to the long-form "
            "documents.",
        ],
        "table": [
            ["Item", "What was agreed"],
            ["Stock to be issued", "Series Seed Preferred Stock"],
            ["Fund's cheque", "USD 2,400,000"],
            ["Company value, pre-money", "USD 9,600,000"],
            ["Unissued options, share of post-money", "13%"],
            ["Target signing date", "30 January 2027"],
        ],
        "gold": {
            "instrument": ["priced", "Series Seed Preferred Stock"],
            "investment_amount": [2_400_000, "Fund's cheque | USD 2,400,000"],
            "pre_money_valuation": [9_600_000, "Company value, pre-money | USD 9,600,000"],
            "option_pool_post_pct": [0.13, "Unissued options, share of post-money | 13%"],
            "board_seats_investor": [1, "The Fund fills one of these places"],
            "pro_rata": [True, "to buy enough of each new issue to hold its percentage steady"],
            "founder_vesting_months": [30, "released month by month over the next 30 months"],
        },
    },
    {
        "id": "h5_table_notes", "kind": "terms",
        "pages": [[
            ("h1", "Quillon Battery AG - deal points, final"),
            ("small", SYNTHETIC),
            ("p", "All amounts in Swiss francs. The middle column is what both sides accepted."),
            ("table", {"widths": (62, 58, 54), "rows": [
                ["Point", "Accepted", "Remark"],
                ["Class of share", "Series A-1 Preferred", "new class"],
                ["New money", "CHF 4.8M", "one closing"],
                ["Value before new money", "CHF 17.2M", "fully diluted"],
                ["Capital returned first", "1x", "fund had asked 1.5x"],
                ["Share of the remainder", "Yes, participating", "with common"],
                ["Limit on total proceeds", "2.5x", "incl. capital returned"],
                ["If a later round is cheaper", "Full ratchet", "no end date"],
                ["Reserve for hires", "7.5%", "of post-money shares"],
                ["Seats for the investors", "2", "board of five"],
                ["Follow-on rights", "None", "dropped"],
                ["Founder vesting", "24 months", "no cliff"],
                ["Drag-along threshold", "66%", "all classes"],
            ]}),
        ]],
        "gold": {
            "instrument": ["priced", "Series A-1 Preferred"],
            "investment_amount": [4_800_000, "New money CHF 4.8M"],
            "pre_money_valuation": [17_200_000, "Value before new money CHF 17.2M"],
            "liq_pref_multiple": [1.0, "Capital returned first 1x"],
            "participating": [True, "Share of the remainder Yes, participating"],
            "participation_cap_multiple": [2.5, "Limit on total proceeds 2.5x"],
            "anti_dilution": ["full_ratchet", "If a later round is cheaper Full ratchet"],
            "option_pool_post_pct": [0.075, "Reserve for hires 7.5% of post-money shares"],
            "board_seats_investor": [2, "Seats for the investors 2"],
            "pro_rata": [False, "Follow-on rights None"],
            "founder_vesting_months": [24, "Founder vesting 24 months"],
        },
    },
    {   # no pool size and no founder vesting in this one
        "id": "h5_offer_letter", "kind": "terms",
        "pages": [[
            ("h1", "Marlstone Growth Partners"),
            ("h2", "Letter to the board of Nettlebed Data, Inc."),
            ("small", SYNTHETIC),
            ("p", "Dear directors,"),
            ("p", "We would like to buy USD 14 million of new Series B Preferred Stock. Our price assumes a "
                  "pre-money value of USD 61 million, and so USD 75 million once our money is in."),
            ("p", "If the company is sold, we would receive the larger of two sums: 1x what we paid in, or what we "
                  "would have received as holders of common stock. We do not ask for both; the stock is "
                  "non-participating."),
            ("p", "We do not ask for any anti-dilution adjustment if a later round is priced lower."),
            ("p", "We would name one director. One observer from our team may also attend meetings but will not vote."),
            ("p", "We ask for the right to take up our proportional share of future issues of stock. Existing "
                  "holders participating in a later round would do so on the same terms as us."),
            ("p", "No change to the employee option plan is needed, and we have no comments on the founders' "
                  "present stock agreements."),
            ("p", "The company would pay our legal costs up to USD 60,000. This letter lapses after 21 days."),
        ]],
        "gold": {
            "instrument": ["priced", "new Series B Preferred Stock"],
            "investment_amount": [14_000_000, "USD 14 million of new Series B Preferred Stock"],
            "pre_money_valuation": [61_000_000, "pre-money value of USD 61 million"],
            "liq_pref_multiple": [1.0, "1x what we paid in"],
            "participating": [False, "the stock is non-participating"],
            "anti_dilution": ["none", "We do not ask for any anti-dilution adjustment"],
            "board_seats_investor": [1, "We would name one director"],
            "pro_rata": [True, "the right to take up our proportional share of future issues of stock"],
        },
    },
    {   # pro rata is not mentioned
        "id": "h5_safe_post", "kind": "terms",
        "pages": [[
            ("h1", "GORSEFIELD ANALYTICS, INC."),
            ("h2", "SAFE (Simple Agreement for Future Equity), post-money form"),
            ("small", SYNTHETIC),
            ("p", "1. Payment. On the date of this Safe the Investor pays the Company $1,250,000."),
            ("p", "2. Limit on conversion value. The Post-Money Valuation Cap is $14,000,000. It is measured after "
                  "counting this Safe and every other convertible security of the Company."),
            ("p", "3. Lower price. The Discount Rate is 85%, which means that the Investor converts at a price 15% "
                  "below the price paid by new investors, if that is better for the Investor than the cap."),
            ("p", "4. Conversion event. This Safe converts when the Company sells preferred stock for total proceeds "
                  "of at least $2,000,000."),
            ("p", "5. Sale before conversion. The Investor is entitled to a portion of the proceeds as set out in "
                  "Schedule 1."),
            ("p", "6. No other promises. This Safe does not contain a most favoured nation clause."),
            ("p", "7. Law. State of Delaware."),
        ]],
        "gold": {
            "instrument": ["safe_post", "SAFE (Simple Agreement for Future Equity), post-money form"],
            "investment_amount": [1_250_000, "the Investor pays the Company $1,250,000"],
            "valuation_cap": [14_000_000, "The Post-Money Valuation Cap is $14,000,000"],
            "discount": [0.15, "converts at a price 15% below the price paid by new investors"],
            "mfn": [False, "does not contain a most favoured nation clause"],
        },
    },
    {   # discount and MFN are not mentioned
        "id": "h5_safe_pre", "kind": "terms",
        "pages": [[
            ("h1", "WREN & HOLLOW FOODS B.V."),
            ("h2", "Simple agreement for future equity"),
            ("small", SYNTHETIC),
            ("p", "The Investor advances €400,000 to the Company today and will receive shares when the Company next "
                  "raises equity of €1,500,000 or more."),
            ("p", "The number of shares is worked out using the lower of the new round price and the price implied by "
                  "a pre-money valuation cap of €5.5 million. For that purpose neither the new money nor this "
                  "agreement is counted in the Company's capital."),
            ("p", "The Investor has no pro rata right and no other right to buy shares in later financings."),
            ("p", "No interest is due and there is no maturity date. If the Company is dissolved, the Investor ranks "
                  "behind its creditors."),
        ]],
        "gold": {
            "instrument": ["safe_pre", "a pre-money valuation cap"],
            "investment_amount": [400_000, "The Investor advances €400,000"],
            "valuation_cap": [5_500_000, "pre-money valuation cap of €5.5 million"],
            "pro_rata": [False, "The Investor has no pro rata right"],
        },
    },
    {
        "id": "h5_safe_side_letter", "kind": "terms",
        "pages": [[
            ("h1", "KESTRELWICK HEALTH, INC."),
            ("h2", "Simple Agreement for Future Equity"),
            ("small", SYNTHETIC),
            ("p", "THIS CERTIFIES THAT, in return for $300,000 received from Dunmarrow Angels LLC (the Investor), the "
                  "Company grants the Investor a right to shares of its capital stock."),
            ("p", "(a) The valuation cap is $8,500,000 on a post-money basis."),
            ("p", "(b) The price per share is reduced by one tenth (10%) compared with the next priced round."),
            ("p", "(c) Matching better terms. If the Company signs another convertible instrument with terms that are "
                  "better for its holder, it must tell the Investor within 10 days, and the Investor may have this "
                  "Safe amended to match."),
        ], [
            ("h2", "Side letter to the Safe"),
            ("p", "The Company and the Investor agree as follows, on the same date as the Safe."),
            ("p", "1. In the first priced round after the date of this letter, the Investor may buy preferred stock up "
                  "to its ownership percentage, at the price paid by the other buyers."),
            ("p", "2. The Company will send the Investor unaudited accounts within 45 days of each quarter end."),
            ("p", "3. This letter ends when the first priced round closes, or on a sale of the Company."),
        ]],
        "gold": {
            "instrument": ["safe_post", "The valuation cap is $8,500,000 on a post-money basis"],
            "investment_amount": [300_000, "in return for $300,000 received"],
            "valuation_cap": [8_500_000, "The valuation cap is $8,500,000"],
            "discount": [0.10, "reduced by one tenth (10%)"],
            "mfn": [True, "the Investor may have this Safe amended to match"],
            "pro_rata": [True, "the Investor may buy preferred stock up to its ownership percentage"],
        },
    },
    # ---------- deck ----------
    {
        "id": "h5_deck", "kind": "claims", "landscape": True,
        "pages": [
            [("title", "Lumiverre"), ("p", "Smart glazing that cuts cooling bills for offices"), ("small", SYNTHETIC)],
            [("h1", "A market that is moving"), ("p", "€12 billion is spent each year on office glazing in Europe")],
            [("h1", "Where we stand today"), ("p", "Monthly recurring revenue of €120k"),
             ("p", "That is €1.44M in ARR"), ("p", "34 people on the team, in Nantes and Turin")],
            [("h1", "Finances"), ("p", "We hold €2.64M in cash"), ("p", "Our net burn is €165k per month"),
             ("p", "Enough to run for 16 months (runway)")],
            [("h1", "What we need"), ("p", "We are raising €6.5M to build a second production line")],
        ],
        "gold": [
            ["mrr", 120_000, "Monthly recurring revenue of €120k"],
            ["arr", 1_440_000, "€1.44M in ARR"],
            ["headcount", 34, "34 people on the team"],
            ["cash", 2_640_000, "We hold €2.64M in cash"],
            ["monthly_burn", 165_000, "Our net burn is €165k per month"],
            ["runway_months", 16, "Enough to run for 16 months (runway)"],
            ["raise_amount", 6_500_000, "We are raising €6.5M"],
        ],
    },
]


def main() -> None:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(OUT))
    from make_heldout3 import write_pdf  # same PDF styles as set 3
    from make_heldout4 import write_docx
    from roundcheck.extract import norm
    from roundcheck.parse import docx_pages, pdf_pages

    (OUT / "docs5").mkdir(exist_ok=True)
    gold = {}
    for d in DOCS:
        name = f"{d['id']}.{'docx' if d.get('docx') else 'pdf'}"
        path = OUT / "docs5" / name
        if d.get("docx"):
            write_docx(path, d)
            text = norm(" ".join(docx_pages(path)))
        else:
            write_pdf(path, d["pages"], d.get("landscape", False))
            text = norm(" ".join(pdf_pages(path)))
        ev = d["gold"].values() if d["kind"] == "terms" else [g[1:] for g in d["gold"]]
        for _, evidence in ev:  # self-check: gold must be grounded in the text the app reads
            assert norm(evidence) in text, f"{d['id']}: evidence not in document text: {evidence!r}\n{text[:800]}"
        gold[d["id"]] = {"file": f"docs5/{name}", "kind": d["kind"], "gold": d["gold"]}
    (OUT / "heldout5_gold.json").write_text(json.dumps(gold, indent=2, ensure_ascii=False), encoding="utf-8")
    n = {k: sum(len(d["gold"]) for d in DOCS if d["kind"] == k) for k in ("terms", "claims")}
    print(f"wrote {len(DOCS)} documents to {OUT / 'docs5'} and heldout5_gold.json; {n}; all gold evidence found")


if __name__ == "__main__":
    main()
