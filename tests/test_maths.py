import pytest
from roundcheck import maths

from roundcheck.maths import (convert_post_money_safe, dilution, priced_round, runway_months,
                              waterfall, waterfall_table)
from roundcheck.types import Holder

approx = pytest.approx


def base_cap():
    return [Holder("Founder A", "common", 9_000_000), Holder("ESOP", "pool", 1_000_000)]


# ---------- post-money SAFE ----------

def test_safe_at_cap():
    # 500k at 5M cap -> 500,000 / 5,000,000 = 10 % of post-money.
    # Existing 10,000,000 shares = 90 % -> post total 10M / 0.9 = 11,111,111.11
    # SAFE shares = 1,111,111.11; cap price = 5M / 11,111,111.11 = 0.45
    # Founder A: 9M / 11,111,111.11 = 81 %
    r = convert_post_money_safe(base_cap(), 500_000, 5_000_000)
    safe = r.post[-1]
    assert safe.cls == "safe" and safe.invested == 500_000 and safe.liq_pref_multiple == 1.0
    assert safe.shares == approx(1_111_111.111, rel=1e-9)
    assert r.price_per_share == approx(0.45)
    assert r.ownership_after["SAFE investor"] == approx(0.10)
    assert r.ownership_after["Founder A"] == approx(0.81)
    assert r.ownership_before["Founder A"] == approx(0.90)
    assert dilution(r.ownership_before, r.ownership_after, "Founder A") == approx(0.09)
    assert any("500,000 / 5,000,000 = 10.00 %" in n for n in r.notes)


def test_safe_cap_vs_discount():
    # Cap price 0.45 (above). Round at 0.60, 20 % discount -> 0.48 > 0.45 -> cap price wins.
    r = convert_post_money_safe(base_cap(), 500_000, 5_000_000, discount=0.2, round_price=0.60)
    assert r.price_per_share == approx(0.45)
    # Round at 0.50 -> 0.50 x 0.8 = 0.40 < 0.45 -> discount wins; shares = 500,000 / 0.40 = 1,250,000
    r = convert_post_money_safe(base_cap(), 500_000, 5_000_000, discount=0.2, round_price=0.50)
    assert r.price_per_share == approx(0.40)
    assert r.post[-1].shares == approx(1_250_000)


def test_safe_bad_inputs():
    with pytest.raises(ValueError):
        convert_post_money_safe(base_cap(), 500_000, 0)
    with pytest.raises(ValueError):
        convert_post_money_safe([], 500_000, 5_000_000)


# ---------- priced round with pool shuffle ----------

def test_priced_round_pool_shuffle():
    # pre 8M, raise 2M -> investor f = 2 / 10 = 20 % of post.
    # S = 9M founders + 1M pool = 10M. Pool target 10 % post.
    # new = (0.10 x 10M - 1M x 0.8) / (0.8 - 0.10) = 200,000 / 0.7 = 285,714.29
    # price = 8M / 10,285,714.29 = 0.77778; investor = 2M / 0.77778 = 2,571,428.57
    # post total = 12,857,142.86; pool = 1,285,714.29 / total = 10 %; Founder A = 9M / total = 70 %
    r = priced_round(base_cap(), 8_000_000, 2_000_000, 0.10)
    assert r.new_pool_shares == approx(285_714.2857)
    assert r.price_per_share == approx(0.777777778)
    inv = r.post[-1]
    assert inv.name == "Investor 1" and inv.cls == "preferred" and inv.shares == approx(2_571_428.571)
    assert r.ownership_after["Investor 1"] == approx(0.20)
    assert r.ownership_after["ESOP"] == approx(0.10)
    assert r.ownership_after["Founder A"] == approx(0.70)
    assert dilution(r.ownership_before, r.ownership_after, "Founder A") == approx(0.20)


def test_priced_round_pool_already_big_enough():
    # Existing pool 3M of 10M = 30 % pre -> 24 % post > 10 % target -> no new pool.
    cap = [Holder("Founder A", "common", 7_000_000), Holder("ESOP", "pool", 3_000_000)]
    r = priced_round(cap, 8_000_000, 2_000_000, 0.10)
    assert r.new_pool_shares == 0
    assert r.price_per_share == approx(0.8)  # 8M / 10M


def test_priced_round_converts_safe_and_adds_pool():
    # No existing pool; SAFE holder already as-converted with 1M shares.
    # S = 10M, pool0 = 0, f = 20 %, q = 10 % -> new = 1M / 0.7 = 1,428,571.43
    cap = [Holder("Founder A", "common", 9_000_000), Holder("Angel 1", "safe", 1_000_000, invested=500_000)]
    r = priced_round(cap, 8_000_000, 2_000_000, 0.10, liq_pref_multiple=2.0, participating=True)
    angel = next(h for h in r.post if h.name == "Angel 1")
    assert angel.cls == "preferred" and angel.liq_pref_multiple == 1.0
    assert r.new_pool_shares == approx(1_428_571.4286)
    assert r.ownership_after["Option pool"] == approx(0.10)
    assert r.post[-1].liq_pref_multiple == 2.0 and r.post[-1].participating


def test_priced_round_rejects_unconverted_safe():
    cap = [Holder("Founder A", "common", 9_000_000), Holder("Angel 1", "safe", 0, invested=500_000)]
    with pytest.raises(ValueError):
        priced_round(cap, 8_000_000, 2_000_000, 0.10)


# ---------- waterfall ----------
# Founder 8M common + ESOP 1M unallocated pool + Investor 2M preferred shares, invested 5M.
# Issued shares = 10M, investor as-converted = 20 %. Pool gets nothing.

def cap_with(participating=False, cap_mult=None):
    return [Holder("Founder", "common", 8_000_000), Holder("ESOP", "pool", 1_000_000),
            Holder("Investor", "preferred", 2_000_000, invested=5_000_000, liq_pref_multiple=1.0,
                   participating=participating, participation_cap_multiple=cap_mult)]


@pytest.mark.parametrize("exit_value, investor", [
    (0, 0),                    # nothing to pay
    (3_000_000, 3_000_000),    # below preference: investor takes all 3M
    (10_000_000, 5_000_000),   # pref 5M > 20 % x 10M = 2M -> keeps pref
    (30_000_000, 6_000_000),   # 20 % x 30M = 6M > 5M -> converts to common
])
def test_non_participating(exit_value, investor):
    w = waterfall(cap_with(), exit_value)
    assert w["Investor"] == approx(investor)
    assert w["Founder"] == approx(exit_value - investor)
    assert w["ESOP"] == 0


@pytest.mark.parametrize("exit_value, investor", [
    (3_000_000, 3_000_000),    # below preference
    (10_000_000, 6_000_000),   # 5M + 20 % x 5M = 6M
    (30_000_000, 10_000_000),  # 5M + 20 % x 25M = 10M
    (100_000_000, 24_000_000), # 5M + 20 % x 95M = 24M (uncapped)
])
def test_participating(exit_value, investor):
    w = waterfall(cap_with(participating=True), exit_value)
    assert w["Investor"] == approx(investor)
    assert w["Founder"] == approx(exit_value - investor)


@pytest.mark.parametrize("exit_value, investor", [
    (10_000_000, 6_000_000),    # same as uncapped: 6M < cap 15M
    (30_000_000, 10_000_000),   # 10M < 15M
    (60_000_000, 15_000_000),   # uncapped 5 + 0.2 x 55 = 16M > 3 x 5M = 15M -> capped; convert = 12M < 15M
    (100_000_000, 20_000_000),  # capped 15M < as-converted 20 % x 100M = 20M -> converts
])
def test_participating_capped_3x(exit_value, investor):
    w = waterfall(cap_with(participating=True, cap_mult=3.0), exit_value)
    assert w["Investor"] == approx(investor)
    assert w["Founder"] == approx(exit_value - investor)


def test_trados_like():
    # Investor put in 10M for 40 %; exit 10.5M. Pref 10M > 40 % x 10.5M = 4.2M -> keeps pref.
    # Common (60 % of the company) shares only 10.5M - 10M = 0.5M.
    cap = [Holder("Founders", "common", 6_000_000),
           Holder("VC", "preferred", 4_000_000, invested=10_000_000, liq_pref_multiple=1.0)]
    w = waterfall(cap, 10_500_000)
    assert w["VC"] == approx(10_000_000)
    assert w["Founders"] == approx(500_000)


def test_pari_passu_preferences():
    # Two prefs: A claims 2M, B claims 1x3M = 3M -> total 5M; exit 2.5M paid 2:3 -> 1M / 1.5M.
    cap = [Holder("Common", "common", 1_000_000),
           Holder("A", "preferred", 100_000, invested=2_000_000, liq_pref_multiple=1.0),
           Holder("B", "preferred", 100_000, invested=3_000_000, liq_pref_multiple=1.0)]
    w = waterfall(cap, 2_500_000)
    assert (w["A"], w["B"], w["Common"]) == (approx(1_000_000), approx(1_500_000), 0)


def test_waterfall_table_sums():
    rows = waterfall_table(cap_with(participating=True, cap_mult=3.0), [0, 5e6, 20e6, 60e6, 150e6])
    assert [r["exit"] for r in rows] == [0, 5e6, 20e6, 60e6, 150e6]
    for r in rows:
        assert sum(v for k, v in r.items() if k != "exit") == approx(r["exit"], abs=1e-6)


def test_waterfall_after_priced_round():
    r = priced_round(base_cap(), 8_000_000, 2_000_000, 0.10)
    w = waterfall(r.post, 20_000_000)
    # Investor 20 % of all shares; issued (excl. pool) = 90 % -> as-converted 2/9 x 20M = 4.44M > 2M pref
    assert w["Investor 1"] == approx(20_000_000 * 2 / 9)
    assert w["ESOP"] == 0


def test_waterfall_negative_exit():
    with pytest.raises(ValueError):
        waterfall(cap_with(), -1)


# ---------- runway / dilution ----------

def test_runway():
    # (1.1M + 2M) / 100k = 31 months
    assert runway_months(1_100_000, 2_000_000, 100_000) == approx(31)
    with pytest.raises(ValueError):
        runway_months(1_000_000, 0, 0)
    with pytest.raises(ValueError):
        runway_months(1_000_000, 0, -5)


def test_dilution_missing_holder():
    assert dilution({"A": 0.5}, {"A": 0.4, "B": 0.1}, "B") == approx(-0.1)


def test_two_post_money_safes_convert_together():
    # 2 SAFEs of 1M at a 10M post-money cap: each must own exactly 10 % (not 9 % for the first)
    cap = [Holder("Founder A", "common", 8_000_000)]
    r = maths.convert_post_money_safes(cap, [("S1", 1e6, 10e6, 0.0), ("S2", 1e6, 10e6, 0.0)])
    assert abs(r.ownership_after["S1"] - 0.10) < 1e-9
    assert abs(r.ownership_after["S2"] - 0.10) < 1e-9
    assert abs(r.ownership_after["Founder A"] - 0.80) < 1e-9


def test_safe_rejects_bad_round_price_and_full_ownership():
    cap = [Holder("Founder A", "common", 1_000_000)]
    with pytest.raises(ValueError):
        maths.convert_post_money_safe(cap, 1e5, 1e6, 0.2, round_price=0)
    with pytest.raises(ValueError):
        maths.convert_post_money_safes(cap, [("S1", 6e5, 1e6, 0.0), ("S2", 6e5, 1e6, 0.0)])


# ---------- clause counterfactuals (standard term swapped in) ----------

def _founder_only():
    return [Holder("Founder A", "common", 10_000_000)]


def _founder_pay(post, exit_value):
    return waterfall(post, exit_value)["Founder A"]


def test_cost_participation_vs_standard_non_participating():
    # pre 8M, raise 2M, no pool: price 0.8, investor 2.5M shares = 20 %.
    # 20M exit, 1x participating: investor 2M + 20 % x 18M = 5.6M -> founder 14.4M.
    #           1x non-participating: converts, 20 % x 20M = 4M -> founder 16M. Delta +1.6M.
    # 5M exit, participating: 2M + 20 % x 3M = 2.6M -> founder 2.4M; non-part: takes 2M -> founder 3M. Delta +0.6M.
    from roundcheck.clauses import standard_swap
    over, _ = standard_swap("Participation")
    part = priced_round(_founder_only(), 8e6, 2e6, 0.0, participating=True)
    std = priced_round(_founder_only(), 8e6, 2e6, 0.0, participating=over["participating"],
                       participation_cap_multiple=over["participation_cap_multiple"])
    assert _founder_pay(std.post, 20e6) - _founder_pay(part.post, 20e6) == approx(1_600_000)
    assert _founder_pay(std.post, 5e6) - _founder_pay(part.post, 5e6) == approx(600_000)


def test_cost_liq_pref_2x_vs_standard_1x():
    # Same round. 5M exit: 2x non-part takes 4M (as-converted only 1M) -> founder 1M; 1x takes 2M -> founder 3M.
    # 20M exit: 2x pref 4M = as-converted 4M, 1x converts to 4M -> founder 16M both ways. Delta 0.
    from roundcheck.clauses import standard_swap
    over, _ = standard_swap("Liquidation preference")
    two = priced_round(_founder_only(), 8e6, 2e6, 0.0, liq_pref_multiple=2.0)
    one = priced_round(_founder_only(), 8e6, 2e6, 0.0, liq_pref_multiple=over["liq_pref_multiple"])
    assert _founder_pay(one.post, 5e6) - _founder_pay(two.post, 5e6) == approx(2_000_000)
    assert _founder_pay(one.post, 20e6) - _founder_pay(two.post, 20e6) == approx(0, abs=1e-6)


def test_cost_pool_15_vs_standard_10():
    # Founder after = 1 - investor 20 % - pool: 65 % with a 15 % pool, 70 % with 10 % -> +5 pts.
    # 20M exit, pool unallocated so excluded: founder 0.65/0.85 x 20M = 15,294,117.65 vs 0.70/0.90 x 20M
    # = 15,555,555.56 -> delta 261,437.91.
    from roundcheck.clauses import standard_swap
    over, _ = standard_swap("Option pool")
    big = priced_round(_founder_only(), 8e6, 2e6, 0.15)
    std = priced_round(_founder_only(), 8e6, 2e6, over["option_pool_post_pct"])
    assert (std.ownership_after["Founder A"] - big.ownership_after["Founder A"]) * 100 == approx(5.0)
    assert _founder_pay(std.post, 20e6) - _founder_pay(big.post, 20e6) == approx(261_437.91, abs=0.01)


def test_cost_full_ratchet_vs_broad_weighted_in_down_round():
    # Founder 8M shares, Investor 1 2M shares at 1.00 (2M invested). Down round at 0.50 raising 2M -> 4M new shares.
    # Full ratchet: CP 0.50 -> investor 4M shares; total 16M; founder 50 %; 20M exit founder 10M.
    # Broad WA: A = 10M, B = 2M / 1.00 = 2M, C = 4M; CP2 = 1.00 x 12/14 = 0.857143 -> 2,333,333.33 shares;
    # total 14,333,333.33; founder 55.814 %; 20M exit founder 8/14.3333 x 20M = 11,162,790.70.
    from roundcheck.maths import down_round
    post = [Holder("Founder A", "common", 8e6),
            Holder("Investor 1", "preferred", 2e6, invested=2e6, liq_pref_multiple=1.0)]
    fr = down_round(post, "Investor 1", 1.0, 2e6, 0.5, "full_ratchet")
    wa = down_round(post, "Investor 1", 1.0, 2e6, 0.5, "broad_weighted")
    assert fr.ownership_after["Founder A"] == approx(0.5)
    assert wa.ownership_after["Founder A"] == approx(8 / (8 + 2 / (12 / 14) + 4))
    assert _founder_pay(fr.post, 20e6) == approx(10_000_000)
    assert _founder_pay(wa.post, 20e6) == approx(11_162_790.70, abs=0.01)
    assert post[1].shares == 2e6  # input not mutated


def test_cost_safe_discount_vs_cap_only():
    # 500k, cap 5M, 20 % discount, round 0.50: discount price 0.40 beats cap price 0.45.
    # With discount: 1,250,000 shares -> founder 9M / 11.25M = 80 %. Cap only: 1,111,111 -> 81 %. +1 pt.
    from roundcheck.clauses import standard_swap
    over, _ = standard_swap("Valuation cap / discount (existing SAFE)")
    disc = convert_post_money_safe(base_cap(), 500_000, 5_000_000, discount=0.2, round_price=0.50)
    std = convert_post_money_safe(base_cap(), 500_000, 5_000_000, discount=over["discount"], round_price=0.50)
    assert (std.ownership_after["Founder A"] - disc.ownership_after["Founder A"]) * 100 == approx(1.0)


def test_pre_money_safe_effective_cap():
    # 250k at a 6M pre-money cap, alone: effective post cap 6.25M -> 250k / 6.25M = 4.00 %
    # (post-money maths on the raw cap would give 250k / 6M = 4.17 %).
    from roundcheck.maths import effective_post_money_cap
    cap = effective_post_money_cap(6_000_000, [250_000])
    assert cap == 6_250_000
    r = convert_post_money_safe(base_cap(), 250_000, cap)
    assert r.ownership_after["SAFE investor"] == approx(0.04)
    # two pre-money SAFEs of 250k each: cap 6.5M, each 3.85 %
    assert 250_000 / effective_post_money_cap(6_000_000, [250_000, 250_000]) == approx(0.03846, abs=1e-5)
