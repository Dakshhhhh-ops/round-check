"""roundcheck.maths against worked examples published by others (fetched 18 Dec 2026).

Sources:
- YC = Y Combinator, "Post-Money Safe User Guide", PDF linked from https://www.ycombinator.com/documents
  (https://bookface-static.ycombinator.com/assets/ycdc/SAFE%20User%20Guide-a47c6588327d73aa2799e61ed7c2cae9f1a0ee9acfa9c43b62039dc06e715832.pdf),
  Appendix II, printed pages 19-26.
- CRV = CRV, "Liquidation preference", https://www.crv.com/content/liquidation-preference

The published figures are rounded (YC prints prices to 4 decimals and computes share counts from those rounded
prices), so the tolerances below are the rounding of the printed number, stated per test. Results table:
docs/PUBLISHED_EXAMPLES.md.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from roundcheck import maths  # noqa: E402
from roundcheck.types import Holder  # noqa: E402

# YC Appendix II, Examples 1 and 2: the cap table "immediately prior to the financing and safe conversion" (p. 19).
# Outstanding and promised options count in the capitalization like common; "Options available" is the unissued pool.
YC_CAP = [Holder("Founders", "common", 9_250_000), Holder("Options outstanding", "common", 300_000),
          Holder("Promised options", "common", 350_000), Holder("Options available", "pool", 100_000)]
YC_SAFES = [("Investor A", 200_000, 4_000_000, 0.0), ("Investor B", 800_000, 8_000_000, 0.0)]


def shares(res, name):
    return next(h.shares for h in res.post if h.name == name)


def priced_with_safes(pre, amount, pool, safes=YC_SAFES):
    """SAFEs convert in the round; the round price and the conversion depend on each other, so iterate to the
    fixed point (the same loop as web/backend/flow.py compute)."""
    conv = maths.convert_post_money_safes(YC_CAP, safes)
    res = maths.priced_round(conv.post, pre, amount, pool)
    for _ in range(50):
        conv = maths.convert_post_money_safes(YC_CAP, safes, res.price_per_share)
        nxt = maths.priced_round(conv.post, pre, amount, pool)
        if abs(nxt.price_per_share - res.price_per_share) < 1e-12:
            break
        res = nxt
    return conv, nxt


def test_yc_example1_q1_safe_dilution():
    # YC p.19: "Investor A = $200,000 / $4,000,000 = 5%", "Investor B = $800,000 / $8,000,000 = 10%"
    conv = maths.convert_post_money_safes(YC_CAP, YC_SAFES)
    total = sum(h.shares for h in conv.post)
    # p.20: Company Capitalization 11,764,705; A 588,235 shares; B 1,176,470 shares (YC truncates to whole shares)
    assert total == pytest.approx(11_764_705, abs=1)
    assert shares(conv, "Investor A") == pytest.approx(588_235, abs=1)
    assert shares(conv, "Investor B") == pytest.approx(1_176_470, abs=1)
    assert conv.ownership_after["Investor A"] == pytest.approx(0.05)
    assert conv.ownership_after["Investor B"] == pytest.approx(0.10)


def test_yc_example1_q2_series_a():
    # YC p.19-20: $5m at $15m pre, 10% available pool after closing. Published: option pool increase 1,695,000
    # shares, Series A price $1.1144, founders 51.54 % fully diluted after, Investor A 3.28 %.
    conv = maths.convert_post_money_safes(YC_CAP, YC_SAFES)
    res = maths.priced_round(conv.post, 15_000_000, 5_000_000, 0.10)
    assert res.price_per_share == pytest.approx(1.1144, abs=0.00005 + 0.0001)  # printed to 4 decimals
    assert res.new_pool_shares == pytest.approx(1_695_000, rel=0.001)  # YC rounds the increase to 1,695,000
    assert res.ownership_after["Founders"] == pytest.approx(0.5154, abs=0.00005)
    assert res.ownership_after["Investor A"] == pytest.approx(0.0328, abs=0.00005)
    assert res.ownership_after["Options available"] == pytest.approx(0.10)
    # Investor B's 9.06 % includes its pro rata purchase of new shares, which the round maths does not model;
    # its safe shares alone are 1,176,470 / 17,946,424 = 6.56 % in YC's own table.
    assert res.ownership_after["Investor B"] == pytest.approx(1_176_470 / 17_946_424, abs=0.0001)


def test_yc_example1_q3_q4_acquisition_before_a_round():
    # YC p.21-22: promised options removed; Liquidity Capitalization = 9,550,000 / 85 % (unissued pool excluded).
    cap = [Holder("Founders", "common", 9_250_000), Holder("Options outstanding", "common", 300_000)]
    conv = maths.convert_post_money_safes(cap, YC_SAFES)
    assert shares(conv, "Investor A") == pytest.approx(561_764, abs=1)
    assert shares(conv, "Investor B") == pytest.approx(1_123_529, abs=1)
    # $10m: both convert. Published $500,026 and $1,000,053 use the per-share price rounded to $0.8901.
    pay = maths.waterfall(conv.post, 10_000_000)
    assert pay["Investor A"] == pytest.approx(500_026, abs=30)
    assert pay["Investor B"] == pytest.approx(1_000_053, abs=60)
    # $3m: neither converts; each takes its Purchase Amount and "the remaining cash consideration of $2m is
    # shared pro rata among all other stockholders".
    pay = maths.waterfall(conv.post, 3_000_000)
    assert pay["Investor A"] == pytest.approx(200_000) and pay["Investor B"] == pytest.approx(800_000)
    assert pay["Founders"] + pay["Options outstanding"] == pytest.approx(2_000_000)


def test_yc_example1_q5_safe_converts_at_the_lower_round_price():
    # YC p.22-24: $2.2m at $8.8m pre. Series Seed price $0.6577 is below Investor B's safe price, so B converts at
    # the round price (published 1,216,360 shares = 800,000 / 0.6577) and Investor A's capitalization includes those
    # shares: (10,000,000 + 1,216,360) / 95 % = 11,806,694, A = 590,334 shares. Founders after: YC's own share
    # counts give 9,250,000 / 16,724,684 = 55.31 % (the table prints 55.32 %).
    conv, res = priced_with_safes(8_800_000, 2_200_000, 0.10)
    assert res.price_per_share == pytest.approx(0.6577, abs=0.00005 + 0.0001)
    assert shares(conv, "Investor B") == pytest.approx(1_216_360, rel=0.0002)  # YC divides by the rounded price
    assert shares(conv, "Investor A") == pytest.approx(590_334, rel=0.0001)
    assert res.ownership_after["Founders"] == pytest.approx(9_250_000 / 16_724_684, abs=0.0001)


def test_yc_example2_pre_money_safe_is_an_approximation():
    # YC p.24-26: Investor A holds a PRE-money safe ($200k at a $3.8m pre-money cap). YC: 615,763 shares, Series A
    # price $1.1115, founders 51.40 %. Round Check approximates a pre-money safe as post-money with cap
    # 3.8m + 0.2m = 4m and labels the result approximate. This test pins the known gap, so an exact
    # implementation shows up as a change here.
    cap = maths.effective_post_money_cap(3_800_000, [200_000])
    conv = maths.convert_post_money_safes(YC_CAP, [("Investor A", 200_000, cap, 0.0), YC_SAFES[1]])
    res = maths.priced_round(conv.post, 15_000_000, 5_000_000, 0.10)
    assert shares(conv, "Investor A") == pytest.approx(588_235, abs=1)  # published 615,763: 4.5 % fewer shares
    assert res.price_per_share == pytest.approx(1.11447, abs=0.0001)  # published 1.1115
    assert res.ownership_after["Founders"] == pytest.approx(0.5154, abs=0.0001)  # published 0.5140


def crv_cap(own=0.20, amount=5_000_000, multiple=1.0, participating=False, cap_multiple=None):
    # CRV: "$5 million for 20% ownership at 1x"; common holds the rest.
    return [Holder("Common", "common", (1 - own) * 10_000_000),
            Holder("Investor", "preferred", own * 10_000_000, invested=amount, liq_pref_multiple=multiple,
                   participating=participating, participation_cap_multiple=cap_multiple)]


@pytest.mark.parametrize("case,kw,exit_value,investor,common", [
    ("1x non-participating, $20M", {}, 20e6, 5e6, 15e6),
    ("1x non-participating, $50M", {}, 50e6, 10e6, 40e6),
    ("full participating, $20M", {"participating": True}, 20e6, 8e6, 12e6),
    ("full participating, $50M", {"participating": True}, 50e6, 14e6, 36e6),
    ("2x-capped participating, $20M", {"participating": True, "cap_multiple": 2.0}, 20e6, 8e6, 12e6),
    ("2x-capped participating, $50M", {"participating": True, "cap_multiple": 2.0}, 50e6, 10e6, 40e6),
    ("offer A: 2x participating at $25M post, $30M", {"multiple": 2.0, "participating": True}, 30e6, 14e6, 16e6),
    ("offer B: 1x non-participating at $20M post, $30M", {"own": 0.25}, 30e6, 7.5e6, 22.5e6),
])
def test_crv_liquidation_preference_examples(case, kw, exit_value, investor, common):
    pay = maths.waterfall(crv_cap(**kw), exit_value)
    assert pay["Investor"] == pytest.approx(investor) and pay["Common"] == pytest.approx(common), case


def test_crv_senior_and_pari_passu_stacks():
    # CRV, "How the Preference Stack Grows": $5M seed, $15M Series A, $40M Series B at 1x, $50M exit. Senior: "pays Series B
    # in full, gives Series A $10 million of its $15 million and pays seed and common nothing". Pari passu: "spreads the
    # shortfall across all three rounds". $70M exit: "Common sees $10 million". Share counts are ours (CRV gives none);
    # below the $60M stack they do not matter.
    def stack(*ranks):
        return [Holder("Common", "common", 60e6)] + [
            Holder(n, "preferred", 10e6, m, 1.0, seniority=r) for n, m, r in zip(("Seed", "A", "B"), (5e6, 15e6, 40e6), ranks)]
    assert maths.waterfall(stack(0, 1, 2), 50e6) == pytest.approx({"Common": 0, "Seed": 0, "A": 10e6, "B": 40e6})
    assert maths.waterfall(stack(0, 0, 0), 50e6) == pytest.approx({"Common": 0, "Seed": 50e6 * 5 / 60, "A": 12.5e6, "B": 50e6 * 40 / 60})
    for ranks in ((0, 1, 2), (0, 0, 0)):  # "at any exit at or above $60 million" every order pays the same
        assert maths.waterfall(stack(*ranks), 60e6) == pytest.approx({"Common": 0, "Seed": 5e6, "A": 15e6, "B": 40e6})
