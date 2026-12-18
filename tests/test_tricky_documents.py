"""Documents written to fool Round Check. Each one once gave a confident wrong answer, or could have."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from roundcheck import extract, maths, session  # noqa: E402
from roundcheck.types import Holder  # noqa: E402
from test_api import _keyless, confirm_body  # noqa: E402, F401 - the fixture keeps every session here without AI

PRICED = ("Term sheet: Series Seed Preferred Shares.\nAmount raised: EUR 2,000,000.\n"
          "Pre-money valuation: EUR 8,000,000.\nOption pool: 10% of the post-money capitalization.\n")


def read(*pages):
    terms = extract.extract_terms(list(pages), use_llm=False, warnings=[])
    return {t.key: t for t in terms}


def llm_says(key, value, quote, page):
    return extract._accept_term({"key": key, "value": value, "quote": quote, "page": 1}, [page])[1]


# ---------------------------------------------------------------- a real quote from the wrong clause
@pytest.mark.parametrize("clause", [
    "Pay-to-play: holders not participating in a later round convert to ordinary shares.",
    "Pro rata: each participating investor may buy its share of later rounds.",
    "Any Investor that does not participate in the next financing loses its board seat.",
    "Each holder may participate pro rata in any future equity financing.",
])
def test_taking_part_in_a_round_is_not_participation(clause):
    page = PRICED + "Liquidation preference: 1x the invested amount.\n" + clause
    assert read(page)["participating"].value is None
    for said in (True, False):
        assert llm_says("participating", said, clause, page) is None


@pytest.mark.parametrize("clause, want", [
    ("Liquidation preference: 1x, participating with the ordinary shares.", True),
    ("Liquidation preference: 1x. The Preferred shall not participate further.", False),
    ("On a sale the holders get 1x back, and after that do not share in the remaining proceeds.", False),
    ("Liquidation preference: 1x non-participating.", False),
    ("Participation: No.", False),
])
def test_the_real_participation_clause_still_reads(clause, want):
    trap = "\nPay-to-play: holders not participating in a later round convert to ordinary shares.\n"
    for page in (PRICED + trap + clause, PRICED + clause + trap):
        assert read(page)["participating"].value is want


def test_a_redemption_multiple_is_not_the_liquidation_preference():
    page = PRICED + "Redemption: from year five the Investors may sell their shares back at 2x the purchase price."
    assert llm_says("liq_pref_multiple", 2.0, "the Investors may sell their shares back at 2x the purchase price", page) is None
    assert read(page)["liq_pref_multiple"].value is None


# ---------------------------------------------------------------- units
def test_currency_comes_from_the_quote_then_from_the_document():
    t = read("Term sheet, Series Seed Preferred.\nAmount raised: $2,000,000.\nPre-money valuation: EUR 8,000,000.")
    assert (t["investment_amount"].unit, t["pre_money_valuation"].unit) == ("USD", "EUR")
    t = read("Term sheet, Series Seed Preferred. All amounts in US dollars.\nAmount raised: 2,000,000.")
    assert t["investment_amount"].unit == "USD" and not t["investment_amount"].note
    t = read("Term sheet, Series Seed Preferred.\nAmount raised: 2,000,000.\nFee: $5,000.\nPre-money valuation: EUR 8,000,000.")
    assert t["investment_amount"].unit == "" and "more than one currency" in t["investment_amount"].note


@pytest.mark.parametrize("pool, value, asks", [
    ("10% of the post-money capitalization, included in the pre-money valuation", 0.10, False),
    ("a post-closing option pool of 10%", 0.10, False),
    ("10% of the pre-money fully diluted capitalization", 0.08, True),  # 10% of the 8M before = 8% of the 10M after
    ("10% of the fully diluted capitalization", 0.10, True),
])
def test_option_pool_basis(pool, value, asks):
    t = read("Term sheet, Series Seed Preferred.\nAmount raised: EUR 2,000,000.\nPre-money valuation: EUR 8,000,000.\n"
             f"Option pool: {pool}.")["option_pool_post_pct"]
    assert t.value == pytest.approx(value) and bool(t.note) is asks


# ---------------------------------------------------------------- clauses nothing calculates
def test_clauses_we_do_not_calculate_are_listed_with_their_quote():
    page = PRICED + ("Liquidation preference: 1x non-participating.\nDividends: 8% cumulative dividend each year.\n"
                     "Redemption: the Investors may redeem after year five.\nWarrants: the lead receives a warrant for 2% of the company.\n"
                     "Drag-along: a majority may force a sale.\nGarden hose: the Company shall water the plants every day.")
    terms = extract.extract_terms([page], use_llm=False, warnings=[])
    left = {c["title"]: c for c in extract.not_included([page], terms)}
    for title in ("Cumulative dividends", "Redemption", "Warrants"):
        assert left[title]["can_change_payout"] and left[title]["quote"] in page
    assert not left["Drag-along"]["can_change_payout"]
    assert "Garden hose" in left  # nobody wrote a rule for this one
    assert not {"Liquidation preference", "Option pool", "Amount raised"} & set(left)  # those are in the numbers


def test_a_preference_nobody_could_read_is_listed_first():
    page = PRICED + "Information rights: quarterly accounts for each investor.\nPreference on exit: investors get the amount agreed in the side letter."
    terms = extract.extract_terms([page], use_llm=False, warnings=[])
    left = extract.not_included([page], terms)
    assert left[0]["title"] == "Preference on exit" and left[0]["can_change_payout"]


# ---------------------------------------------------------------- who is paid first
def test_senior_investors_are_paid_before_junior_ones():
    def pay(exit_value, *ranks):
        a, b = (Holder(n, "preferred", 2e6, money, 1.0, seniority=r) for n, money, r in zip("AB", (2e6, 6e6), ranks))
        return maths.waterfall([Holder("F", "common", 6e6), a, b], exit_value)
    assert pay(4e6, 0, 0) == pytest.approx({"F": 0, "A": 1e6, "B": 3e6})
    assert pay(4e6, 0, 1) == pytest.approx({"F": 0, "A": 0, "B": 4e6})
    assert pay(7e6, 0, 1) == pytest.approx({"F": 0, "A": 1e6, "B": 6e6})
    assert pay(4e6, 1, 0) == pytest.approx({"F": 0, "A": 2e6, "B": 2e6})


def test_seniority_column_and_wording():
    cap, _ = session.parse_cap_table("name,cls,shares,invested,seniority\nF,common,10,0,\nA,preferred,5,100,2\n")
    assert [h.seniority for h in cap] == [0.0, 2.0]
    yes = "Liquidation preference: 1x, senior to all existing preferred shares."
    for text, want in ((yes, True), ("Liquidation preference: 1x, pari passu with the existing preferred shares.", False),
                       ("Liquidation preference: 1x, in preference to the ordinary shares.", False)):
        t = extract.seniority_term([text])
        assert bool(t) is want and (not want or t.value is True and t.quote in text)


# ---------------------------------------------------------------- through the app
def app_session(term_page, cap_extra=""):
    from web.backend import flow
    s = flow.Session()
    s.load_sample()
    s.docs["term_pages"] = [term_page]
    if cap_extra:
        s.docs["cap"] += session.parse_cap_table("name,cls,shares,invested,seniority\n" + cap_extra)[0]
    s.lock_guesses("Founder A", 8.0, 7.5e6, 18.0)
    return s


def confirm(s, own=True, **values):
    view = s.terms_view()
    body = confirm_body(view, own=own)["documents"]
    for k, v in values.items():
        body["term"]["values"][k] = {"value": v}
        body["term"]["own_ticks"].append(k)
    s.confirm_terms(body)
    return {t["key"]: t for g in view["documents"][0]["groups"] for t in g["terms"]}


REST = "Liquidation preference: 1x non-participating.\nAnti-dilution: broad-based weighted average.\n"


def test_mixed_currencies_stop_the_maths_until_the_founder_converts():
    from web.backend.flow import ApiError
    page = PRICED.replace("EUR 2,000,000", "$2,000,000") + REST
    with pytest.raises(ApiError, match="different currencies") as e:
        confirm(app_session(page))
    assert "USD: Investment amount" in e.value.message and "EUR: " in e.value.message and e.value.next_step
    s = app_session(page)
    confirm(s, investment_amount=1_850_000)
    assert s.reveal({}, None, None)["instrument"] == "priced"


def test_unknown_pool_basis_needs_its_own_tick():
    from web.backend.flow import ApiError
    page = PRICED.replace("10% of the post-money capitalization", "10% of the fully diluted capitalization") + REST
    s = app_session(page)
    with pytest.raises(ApiError) as e:
        confirm(s, own=False)
    assert any("Option pool" in x for x in e.value.details["unchecked"])
    assert "before or after" in confirm(s)["option_pool_post_pct"]["note"]


def test_senior_new_money_lowers_what_earlier_investors_get():
    def early(clause):
        s = app_session(PRICED + REST + clause, "Early Fund,preferred,1000000,3000000,1\n")
        confirm(s)
        rows = s.reveal({}, None, None)["waterfall"]["rows"]
        return rows[0]["payouts"], s.reveal_view["assumptions"]
    same, why = early("")
    assert same["Investor 1"] < 2e6 * 0.5 and any("together" in a for a in why)  # 2M sale shared with Early Fund's 3M
    first, why = early("Ranking: in a sale the new shares are senior to all existing preferred shares.")
    assert first["Investor 1"] == pytest.approx(2e6) and first["Early Fund"] == pytest.approx(0)
    assert any("paid before" in a for a in why)


def test_the_sample_report_lists_what_it_leaves_out():
    from web.backend import flow
    s = flow.Session()
    s.load_sample()
    s.lock_guesses("Founder A", 8.0, 7.5e6, 18.0)
    confirm(s)
    s.reveal({}, None, None)
    r = s.report()
    assert [c["title"] for c in r["not_included"] if c["can_change_payout"]] == ["Leaver terms"]
    assert "## Clauses not included in these numbers" in r["negotiate_markdown"]


def test_a_model_in_another_currency_is_asked_for_not_added_up():
    from dataclasses import replace
    s = app_session(PRICED + REST)
    s.docs["facts"] = [replace(f, currency="USD") if f.metric in ("cash", "monthly_burn") else f for f in s.docs["facts"]]
    confirm(s)
    run = s.reveal({}, None, None)["runway"]
    assert run["months"] is None and run["cells"] == []
    assert run["other_currency"] == [{"metric": m, "model": "USD", "terms": "EUR"} for m in ("cash", "monthly_burn")]
    run = s.reveal({}, 500_000, 100_000)["runway"]
    assert run["months"] == pytest.approx(25) and run["other_currency"] == []
    assert s.reveal({}, None, None)["runway"]["months"] == pytest.approx(25)  # kept when the page is opened again


# ---------------------------------------------------------------- 18 Dec, second round
@pytest.mark.parametrize("clause, want", [
    ("Liquidation preference: unlike the usual 1x, investors receive 2x their investment.", 2.0),
    ("Liquidation preference: 2x instead of the standard 1x, non-participating.", 2.0),
    ("Liquidation preference: not 1x but 1.5x, non-participating.", 1.5),
])
def test_a_multiple_the_clause_only_compares_with_is_not_the_preference(clause, want):
    t = read(PRICED + clause)["liq_pref_multiple"]
    assert t.value == want and "1x" in t.note
    assert llm_says("liq_pref_multiple", 1.0, clause, PRICED + clause).value == want  # the model's wrong answer too


@pytest.mark.parametrize("clause", ["Liquidation preference: 1x participating, capped at 3x.", "A 1x liquidation preference with participation up to 3x.",
                                    "Standard 1x non-participating liquidation preference.", "Liquidation preference: 1x, participating (3x cap)."])
def test_one_multiple_and_a_cap_need_no_extra_check(clause):
    t = read(PRICED + clause)["liq_pref_multiple"]
    assert t.value == 1.0 and not t.note


@pytest.mark.parametrize("ratchet, want", [
    ("For 18 months after closing, any lower-priced round triggers a full ratchet.", "full_ratchet"),
    ("There is no full ratchet.", "broad_weighted"), ("This applies instead of a full ratchet.", "broad_weighted"),
])
def test_a_later_ratchet_is_shown(ratchet, want):
    t = read(PRICED + "Anti-dilution: broad-based weighted average.", ratchet)["anti_dilution"]
    assert t.value == want and bool(t.note) is (want == "full_ratchet")
    if t.note:
        assert (t.page, t.quote) == (2, ratchet) and "page 1" in t.note


@pytest.mark.parametrize("text, want", [
    ("Annual burn: €840,000", 70e3), ("Our net burn is €840k per year", 70e3), ("Quarterly net burn €210,000", 70e3),
    ("Monthly burn: €70,000", 70e3), ("Annual recurring revenue €600k. Burn €70k", 70e3), ("Burn: €70k per month", 70e3),
])
def test_deck_burn_is_per_month(text, want):
    assert [c.value for c in extract.regex_claims([text]) if c.metric == "monthly_burn"] == [pytest.approx(want)]
    assert extract._check_claim("monthly_burn", want, text) == pytest.approx(want)


def test_new_visitors_never_wipe_out_a_founder():
    from web.backend import flow
    store = flow.Store()
    store.MAX = 5
    mine, sample = store.create(), store.create()
    mine.docs, sample.docs = {"source": "your files"}, {"source": "sample company"}
    for _ in range(50):
        store.create()  # pages opened and left
    assert mine.id in store.items and sample.id in store.items
    for s in store.items.values():
        s.docs = s.docs or {"source": "your files"}
    with pytest.raises(flow.ApiError) as e:
        store.create()
    assert e.value.status == 503
    sample.touched -= store.QUIET + 1
    store.create()
    assert mine.id in store.items and sample.id not in store.items
