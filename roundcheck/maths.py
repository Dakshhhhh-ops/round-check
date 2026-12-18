"""Round maths: SAFE conversion, priced round with option-pool shuffle, exit waterfall, runway.

Modelling choices (shown to the founder via RoundResult.notes where relevant):
- Shares are floats; no rounding to whole shares.
- Post-money SAFE: ownership = amount / valuation cap, measured on the capitalization that
  includes the SAFE itself and every existing holder (existing pool included). The converted
  SAFE carries a 1x non-participating preference on the amount paid (YC "Safe Preferred").
  A pre-money SAFE is approximated as a post-money SAFE with cap = pre-money cap + the pre-money SAFE
  amounts; the app labels that result approximate.
  Several post-money SAFEs convert together: each gets amount / cap
  of the capitalization that includes all of them, so later SAFEs do not dilute earlier ones.
- SAFE holders are converted to shares before the priced round. They count in the pre-money fully diluted
  shares and become preferred (1x non-participating on the amount paid unless set otherwise).
- Waterfall: the unallocated option pool gets nothing; payouts go to issued shares only.
  Preferences are paid most senior first (cap table column "seniority"; equal numbers are paid together,
  pari passu, which is what we assume when nothing is stated), non-cumulative. Non-participating preferred and capped
  participating preferred convert to common when that pays more (iterated until stable).
"""
from __future__ import annotations

from dataclasses import replace

from .types import Holder, RoundResult


def _fmt(x: float) -> str:
    return f"{x:,.0f}"


def _pct(x: float) -> str:
    return f"{x * 100:.2f} %"


def _ownership(cap: list[Holder]) -> dict[str, float]:
    total = sum(h.shares for h in cap)
    if total <= 0:
        raise ValueError("cap table has no shares")
    out: dict[str, float] = {}
    for h in cap:
        out[h.name] = out.get(h.name, 0.0) + h.shares / total
    return out


def convert_post_money_safes(cap: list[Holder], safes: list[tuple], round_price=None) -> RoundResult:
    """Convert several post-money SAFEs together: (name, amount, valuation_cap, discount) each.

    Post-money SAFEs are converted simultaneously, so each one gets amount / cap of the post-money
    capitalization that includes every SAFE (later SAFEs do not dilute earlier ones).
    """
    if not safes:
        raise ValueError("no SAFEs to convert")
    if round_price is not None and round_price <= 0:
        raise ValueError("round price must be positive")
    for name, amount, valuation_cap, discount in safes:
        if amount <= 0 or valuation_cap <= amount:
            raise ValueError(f"{name}: SAFE needs 0 < amount < valuation cap")
        if not 0 <= discount < 1:
            raise ValueError(f"{name}: discount must be between 0 and 1")
    base = sum(h.shares for h in cap)
    if base <= 0:
        raise ValueError("cap table has no shares")
    p_total = sum(a / c for _, a, c, _ in safes)
    if p_total >= 1:
        raise ValueError("SAFEs together would own 100 % or more of the company")

    def disc_price(discount):
        return None if round_price is None else round_price * (1 - discount)

    # A SAFE converts at the cap price or, when lower, the (discounted) round price. YC's Company Capitalization
    # counts the actual shares of a SAFE that converts at the round price, so the capped SAFEs' total is solved on
    # top of those shares (YC Post-Money Safe User Guide, Appendix II, Example 1, question 5). Repeat until the set
    # of SAFEs at the round price stops changing.
    at_round: set[str] = set()
    for _ in range(len(safes) + 1):
        fixed = sum(a / disc_price(d) for n, a, _, d in safes if n in at_round)
        p_cap = sum(a / c for n, a, c, _ in safes if n not in at_round)
        post_total = (base + fixed) / (1 - p_cap)
        now = {n for n, a, c, d in safes if disc_price(d) is not None and disc_price(d) < c / post_total}
        if now == at_round:
            break
        at_round = now
    notes = [f"SAFEs at their cap take {_pct(p_cap)} of the post-money SAFE capitalization: "
             f"({_fmt(base)} + {_fmt(fixed)} shares of SAFEs at the round price) / {1 - p_cap:.4f} = "
             f"{_fmt(post_total)} shares."]
    post, price = [replace(h) for h in cap], None
    for name, amount, valuation_cap, discount in safes:
        cap_price = valuation_cap / post_total
        price = cap_price
        note = f"{name}: {_fmt(amount)} / {_fmt(valuation_cap)} = {_pct(amount / valuation_cap)} at the cap price {cap_price:.4f}"
        if name in at_round:  # with no discount, a round price below the cap price still applies
            price = disc_price(discount)
            note = (f"{name}: discount price {round_price:.4f} x (1 - {discount:.2f}) = {price:.4f} "
                    f"is below the cap price {cap_price:.4f}, so the discount applies")
        shares = amount / price
        notes.append(f"{note}; {_fmt(shares)} shares.")
        post.append(Holder(name, "safe", shares, invested=amount, liq_pref_multiple=1.0))
    after = _ownership(post)
    for name, *_ in safes:
        notes.append(f"{name} owns {_pct(after[name])} after conversion.")
    return RoundResult(post, price, 0.0, _ownership(cap), after, notes)


def convert_post_money_safe(cap: list[Holder], amount, valuation_cap, discount=0.0, round_price=None,
                            investor_name="SAFE investor") -> RoundResult:
    return convert_post_money_safes(cap, [(investor_name, amount, valuation_cap, discount)], round_price)


def priced_round(cap, pre_money, amount, pool_post_pct, liq_pref_multiple=1.0, participating=False,
                 participation_cap_multiple=None, investor_name="Investor 1", seniority=0.0) -> RoundResult:
    if pre_money <= 0 or amount <= 0:
        raise ValueError("pre-money and amount must be positive")
    for h in cap:
        if h.cls == "safe" and h.shares <= 0:
            raise ValueError(f"{h.name}: SAFE has no as-converted shares; run convert_post_money_safe first")
    s = sum(h.shares for h in cap)
    if s <= 0:
        raise ValueError("cap table has no shares")
    pool0 = sum(h.shares for h in cap if h.cls == "pool")
    f = amount / (pre_money + amount)
    q = pool_post_pct
    if not 0 <= q < 1 - f:
        raise ValueError("pool target plus investor stake must stay below 100 % of post-money")
    # Pool (pool0 + new) = q of post total, post total = (s + new) / (1 - f); solve for new.
    new_pool = max(0.0, (q * s - pool0 * (1 - f)) / (1 - f - q))
    price = pre_money / (s + new_pool)
    inv_shares = amount / price
    total = s + new_pool + inv_shares
    notes = [
        f"Investor stake = {_fmt(amount)} / ({_fmt(pre_money)} + {_fmt(amount)}) = {_pct(f)} of post-money.",
        f"Pool target {_pct(q)} of post-money; existing unallocated pool {_fmt(pool0)} shares.",
        f"New pool = ({q:.4f} x {_fmt(s)} - {_fmt(pool0)} x {1 - f:.4f}) / ({1 - f:.4f} - {q:.4f}) "
        f"= {_fmt(new_pool)} shares, created before the investment (dilutes existing holders only).",
        f"Price per share = {_fmt(pre_money)} / ({_fmt(s)} + {_fmt(new_pool)}) = {price:.4f}.",
        f"Investor shares = {_fmt(amount)} / {price:.4f} = {_fmt(inv_shares)}; post total {_fmt(total)}.",
    ]
    post = []
    for h in cap:
        h = replace(h)
        if h.cls == "safe":
            h.cls = "preferred"
            h.liq_pref_multiple = h.liq_pref_multiple or 1.0
            notes.append(f"{h.name} (SAFE, {_fmt(h.shares)} as-converted shares) becomes preferred "
                         f"with a {h.liq_pref_multiple:g}x preference on {_fmt(h.invested)}.")
        post.append(h)
    if new_pool > 0:
        pool = next((h for h in post if h.cls == "pool"), None)
        if pool is None:
            pool = Holder("Option pool", "pool", 0.0)
            post.append(pool)
        pool.shares += new_pool
    post.append(Holder(investor_name, "preferred", inv_shares, invested=amount, liq_pref_multiple=liq_pref_multiple,
                       participating=participating, participation_cap_multiple=participation_cap_multiple,
                       seniority=seniority))
    before, after = _ownership(cap), _ownership(post)
    for name in before:
        notes.append(f"{name}: {_pct(before[name])} before, {_pct(after[name])} after.")
    return RoundResult(post, price, new_pool, before, after, notes)


def _payouts(holders: list[Holder], exit_value: float, converted: set[int]) -> dict[int, float]:
    pay = {i: 0.0 for i in range(len(holders))}
    prefs = {i: h.invested * h.liq_pref_multiple for i, h in enumerate(holders)
             if h.liq_pref_multiple > 0 and h.invested > 0 and i not in converted}
    remaining = exit_value
    for rank in sorted({holders[i].seniority for i in prefs}, reverse=True):  # senior first; one rank shares pro rata
        tier = {i: c for i, c in prefs.items() if holders[i].seniority == rank}
        claims = sum(tier.values())
        paid = min(remaining, claims)
        for i, c in tier.items():
            pay[i] = paid * c / claims
        remaining -= paid
    # Remainder goes pro rata to common, converted preferred and participating preferred.
    sharers = {i for i, h in enumerate(holders) if i not in prefs or h.participating}
    while remaining > 1e-9 and sharers:
        tot = sum(holders[i].shares for i in sharers)
        capped = set()
        for i in sharers:
            h = holders[i]
            share = remaining * h.shares / tot
            if i in prefs and h.participation_cap_multiple is not None:
                room = h.participation_cap_multiple * h.invested - pay[i]
                if share >= room:
                    share = max(room, 0.0)
                    capped.add(i)
            pay[i] += share
        remaining = exit_value - sum(pay.values())
        if not capped:
            break
        sharers -= capped
    return pay


def waterfall(cap: list[Holder], exit_value) -> dict[str, float]:
    if exit_value < 0:
        raise ValueError("exit value cannot be negative")
    issued = [h for h in cap if h.cls != "pool" and h.shares > 0]
    # Who may choose to convert: non-participating preferred, and capped participating preferred.
    choosers = [i for i, h in enumerate(issued) if h.liq_pref_multiple > 0 and h.invested > 0
                and (not h.participating or h.participation_cap_multiple is not None)]
    converted: set[int] = set()
    for _ in range(50):
        changed = False
        for i in choosers:
            now = _payouts(issued, exit_value, converted)[i]
            flipped = converted ^ {i}
            if _payouts(issued, exit_value, flipped)[i] > now + 1e-9:
                converted, changed = flipped, True
        if not changed:
            break
    pay = _payouts(issued, exit_value, converted)
    out: dict[str, float] = {h.name: 0.0 for h in cap}
    for i, v in pay.items():
        out[issued[i].name] += v
    if abs(sum(out.values()) - exit_value) > 1e-6:
        raise ValueError("payouts do not sum to exit value (no common shares left to take the remainder)")
    return out


def waterfall_table(cap, exits: list[float]) -> list[dict]:
    return [{"exit": e, **waterfall(cap, e)} for e in exits]


def effective_post_money_cap(pre_money_cap, pre_money_safe_amounts) -> float:
    """Approximate a pre-money SAFE as a post-money one: cap + every pre-money SAFE amount converting with it."""
    return pre_money_cap + sum(pre_money_safe_amounts)


def down_round(post: list[Holder], investor_name: str, conversion_price, new_amount, down_factor=0.5,
               method="broad_weighted") -> RoundResult:
    """Scenario: a later round at down_factor x the price, raising new_amount, after the investor's anti-dilution.

    full_ratchet: conversion price drops to the new price. broad_weighted: CP2 = CP1 x (A + B) / (A + C),
    A = fully diluted shares before, B = new_amount / CP1, C = new shares issued. Only investor_name is adjusted.
    """
    if conversion_price <= 0 or new_amount <= 0 or not 0 < down_factor < 1:
        raise ValueError("down round needs a positive price and amount, and a factor between 0 and 1")
    inv = next((h for h in post if h.name == investor_name), None)
    if inv is None:
        raise ValueError(f"{investor_name} is not in the cap table")
    new_price = conversion_price * down_factor
    a = sum(h.shares for h in post)
    b, c = new_amount / conversion_price, new_amount / new_price
    cp2 = new_price if method == "full_ratchet" else conversion_price * (a + b) / (a + c)
    out = [replace(h, shares=h.invested / cp2) if h is inv else replace(h) for h in post]
    out.append(Holder("Down-round investor", "preferred", c, invested=new_amount, liq_pref_multiple=1.0))
    notes = [f"Down round at {new_price:.4f} ({down_factor:.0%} of {conversion_price:.4f}) raising "
             f"{_fmt(new_amount)}: {_fmt(c)} new shares.",
             f"{investor_name} conversion price {conversion_price:.4f} -> {cp2:.4f} ({method}); "
             f"as-converted shares {_fmt(inv.shares)} -> {_fmt(inv.invested / cp2)}."]
    return RoundResult(out, new_price, 0.0, _ownership(post), _ownership(out), notes)


def runway_months(cash, net_raise, monthly_burn) -> float:
    if monthly_burn <= 0:
        raise ValueError("monthly burn must be positive")
    return (cash + net_raise) / monthly_burn


def dilution(before: dict, after: dict, holder) -> float:
    return before.get(holder, 0.0) - after.get(holder, 0.0)
