from roundcheck import extract
from roundcheck.extract import extract_claims, extract_terms
from roundcheck.llm import LLMUnavailable
from roundcheck.types import TERM_KEYS

SAFE = """THIS CERTIFICATE IS A SIMPLE AGREEMENT FOR FUTURE EQUITY (SAFE).
In exchange for the payment by Angel 1 of $500,000 (the "Purchase Amount"), the Company issues
the Investor the right to certain shares. The "Post-Money Valuation Cap" is $8,000,000.
The "Discount Rate" is 80%. The Investor has pro rata rights and Most Favored Nation treatment."""

TERM_SHEET = [
    """Term Sheet - Series A Preferred Shares
Amount raised: €2,000,000. Pre-money valuation of €8,000,000 on a fully diluted basis.
The option pool will be increased so that it equals 10% of the post-money capitalisation.""",
    """Liquidation preference: 2x non-participating.
Anti-dilution: full ratchet.
Board: the Investors shall appoint one (1) director.
Founder shares vest over 48 months with a 12-month cliff.""",
]


def by_key(terms):
    return {t.key: t for t in terms}


def test_regex_safe():
    t = by_key(extract_terms([SAFE], use_llm=False))
    assert set(t) == set(TERM_KEYS)
    assert t["instrument"].value == "safe_post"
    assert t["investment_amount"].value == 500_000
    assert t["valuation_cap"].value == 8_000_000
    assert abs(t["discount"].value - 0.2) < 1e-9
    assert t["pro_rata"].value is True and t["mfn"].value is True
    assert t["board_seats_investor"].status == "not_found" and t["board_seats_investor"].value is None
    for term in t.values():
        if term.status == "found":
            assert term.quote in SAFE and term.page == 1


def test_regex_term_sheet():
    t = by_key(extract_terms(TERM_SHEET, use_llm=False))
    assert t["instrument"].value == "priced"
    assert t["investment_amount"].value == 2_000_000
    assert t["pre_money_valuation"].value == 8_000_000
    assert t["option_pool_post_pct"].value == 0.1
    assert t["liq_pref_multiple"].value == 2.0 and t["liq_pref_multiple"].page == 2
    assert t["participating"].value is False
    assert t["anti_dilution"].value == "full_ratchet"
    assert t["board_seats_investor"].value == 1
    assert t["founder_vesting_months"].value == 48
    assert t["participation_cap_multiple"].status == "not_found"


def test_llm_hallucinated_quote_rejected(monkeypatch):
    pages = ["The cap is set out in a side letter."]
    reply = {"terms": [
        {"key": "valuation_cap", "value": 9000000, "quote": "Valuation Cap of $9,000,000", "page": 1},  # not in text
        {"key": "instrument", "value": "safe_post", "quote": "The  cap is set\nout", "page": 3},  # real; wrong page
    ]}
    monkeypatch.setattr(extract, "chat_json", lambda **kw: (reply, None))
    t = by_key(extract_terms(pages))
    assert t["valuation_cap"].status == "not_found" and t["valuation_cap"].value is None
    assert t["instrument"].value == "safe_post" and t["instrument"].page == 1 and t["instrument"].source == "llm"


def test_llm_unavailable_falls_back_to_regex(monkeypatch):
    def boom(**kw):
        raise LLMUnavailable("none")
    monkeypatch.setattr(extract, "chat_json", boom)
    assert by_key(extract_terms([SAFE]))["valuation_cap"].source == "regex"


DECK = ["Nordlys Robotics. €1.2M ARR, 14 FTEs.", "We are raising €2M. Monthly burn: €100k. Cash in bank: €1.1M. 24 months of runway. TAM: €40bn"]


def test_regex_claims():
    c = {x.metric: x for x in extract_claims(DECK, use_llm=False)}
    assert c["arr"].value == 1_200_000 and c["arr"].page == 1
    assert c["headcount"].value == 14 and c["headcount"].unit == "people"
    assert c["raise_amount"].value == 2_000_000
    assert c["monthly_burn"].value == 100_000
    assert c["cash"].value == 1_100_000
    assert c["runway_months"].value == 24 and c["runway_months"].unit == "months"
    assert c["tam"].value == 40e9
    for x in c.values():
        assert x.quote in DECK[x.page - 1]


def test_llm_claims_quote_rule(monkeypatch):
    reply = {"claims": [
        {"metric": "runway_months", "value": 30, "unit": "months", "quote": "30 months of runway", "page": 2},  # fake
        {"metric": "arr", "value": 1200000, "unit": "EUR", "quote": "€1.2M ARR", "page": 1},
    ]}
    monkeypatch.setattr(extract, "chat_json", lambda **kw: (reply, None))
    c = {x.metric: x for x in extract_claims(DECK)}
    assert c["runway_months"].value == 24  # fake LLM quote dropped, regex found the real one
    assert c["arr"].value == 1_200_000


def test_llm_value_checked_against_quote(monkeypatch):
    pages = ["Pre-money valuation of €8,000,000. The Discount Rate is 80%. Investor gets pro rata rights.\n"
             "Liquidation preference: 1x non-participating. The valuation cap is described in Annex B."]
    reply = {"terms": [
        {"key": "pre_money_valuation", "value": 9000000, "quote": "Pre-money valuation of €8,000,000", "page": 1},
        {"key": "discount", "value": 0.8, "quote": "The Discount Rate is 80%", "page": 1},  # 80% rate = 20% discount
        {"key": "participating", "value": True, "quote": "1x non-participating", "page": 1},
        {"key": "pro_rata", "value": True, "quote": "Investor gets pro rata rights", "page": 1},
        {"key": "valuation_cap", "value": 5000000, "quote": "The valuation cap is described in Annex B", "page": 1},
    ]}
    monkeypatch.setattr(extract, "chat_json", lambda **kw: (reply, None))
    t = by_key(extract_terms(pages))
    assert t["pre_money_valuation"].value == 8_000_000           # wrong value, right quote -> corrected
    assert abs(t["discount"].value - 0.2) < 1e-9
    assert t["participating"].value is False
    assert t["pro_rata"].value is True and t["pro_rata"].source == "llm"
    assert t["valuation_cap"].status == "not_found" and t["valuation_cap"].value is None  # no number in quote


def test_llm_claim_value_checked(monkeypatch):
    reply = {"claims": [
        {"metric": "cash", "value": 1500000, "unit": "EUR", "quote": "Cash in bank: €1.1M", "page": 2},
        {"metric": "tam", "value": 4e10, "unit": "EUR", "quote": "Nordlys Robotics.", "page": 1},
        {"metric": "arr", "value": 1190000, "unit": "EUR", "quote": "€1.2M ARR", "page": 1},  # within 1 %
    ]}
    monkeypatch.setattr(extract, "chat_json", lambda **kw: (reply, None))
    c = {x.metric: x for x in extract_claims(DECK)}
    assert c["cash"].value == 1_100_000
    assert "tam" not in c
    assert c["arr"].value == 1_190_000


def test_regex_matches_gold_on_sample_pack():
    # every planted term in the sample documents must be found by the no-LLM path
    import json
    from pathlib import Path
    from roundcheck import parse
    root = Path(__file__).resolve().parent.parent / "sample"
    gold = json.loads((root / "gold.json").read_text(encoding="utf-8"))["terms"]
    for doc, expected in (("term_sheet", gold["term_sheet"]), ("safe", gold["safe"])):
        got = {t.key: t.value for t in extract_terms(parse.pdf_pages(str(root / f"{doc}.pdf")), use_llm=False)}
        for t in expected:
            v = got.get(t["key"])
            assert (abs(v - t["value"]) < 1e-6 if isinstance(t["value"], float) and v is not None else v == t["value"]), (doc, t["key"], v, t["value"])
