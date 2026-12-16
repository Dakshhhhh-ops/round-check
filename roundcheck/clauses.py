"""Compare extracted terms with short paraphrases of public seed-stage standards.

Paraphrases only (no copied document text). Every source URL was opened when this was written.
Output states facts; it never says what the founder should do.
"""
from __future__ import annotations

from typing import Optional

from roundcheck.types import ClauseDiff, Term

YC = "https://www.ycombinator.com/documents"
CRV = "https://www.crv.com/content/term-sheet"
MERCURY = "https://mercury.com/blog/the-venture-capital-term-sheet"
FELD = "https://feld.com/archives/2005/01/term-sheet-liquidation-preference/"

STANDARDS: dict[str, dict] = {
    "Liquidation preference": {
        "standard": "At seed, a 1x non-participating preference is the usual term: the investor gets its money "
                    "back or its as-converted share of the exit, whichever is larger, not both.",
        "source": MERCURY},
    "Participation": {
        "standard": "Standard preferred is non-participating. Participating preferred takes its preference and "
                    "then also shares in what is left, sometimes up to a cap stated as a multiple of the investment.",
        "source": FELD},
    "Anti-dilution": {
        "standard": "Broad-based weighted average is the market-standard adjustment: in a down round the "
                    "conversion price moves only part of the way to the new price. Full ratchet is the outlier.",
        "source": CRV},
    "Option pool": {
        "standard": "A seed option pool is often about 10 % and is usually carved out of the pre-money "
                    "valuation, so creating or topping it up dilutes existing holders only, not the new investor.",
        "source": MERCURY},
    "Pro rata": {
        "standard": "A pro rata right lets the investor buy into later rounds to keep its percentage; it is "
                    "treated as founder-neutral. On a YC SAFE it sits in a separate optional side letter.",
        "source": CRV},
    "MFN": {
        "standard": "YC publishes an MFN SAFE with no valuation cap and no discount: the holder may adopt better "
                    "terms given to later SAFE investors. The capped and discount forms carry no MFN clause.",
        "source": YC},
    "Board composition": {
        "standard": "A common early board has three seats: one founder, one investor and one independent. "
                    "Seed investors often take no seat or one seat.",
        "source": CRV},
    "Founder vesting": {
        "standard": "Founder shares commonly vest over four years (48 months) with a one-year cliff.",
        "source": MERCURY},
    "Valuation cap / discount": {
        "standard": "YC's post-money SAFE forms carry either a valuation cap or a discount, not both. A SAFE has "
                    "no interest and no maturity date.",
        "source": YC},
}


# Differing clause -> (term values of the public standard, how that standard is named in the cost line).
# Clauses not listed (pro rata, MFN, board, vesting) change rights, not the payout maths.
SWAPS: dict[str, tuple[dict, str]] = {
    "Liquidation preference": ({"liq_pref_multiple": 1.0}, "the standard 1x preference"),
    "Participation": ({"participating": False, "participation_cap_multiple": None},
                      "the standard 1x non-participating preference"),
    "Option pool": ({"option_pool_post_pct": 0.10}, "the standard 10 % pool carved from the pre-money"),
    "Anti-dilution": ({"anti_dilution": "broad_weighted"}, "broad-based weighted average anti-dilution"),
    "Valuation cap / discount": ({"discount": 0.0}, "YC's post-money SAFE with a valuation cap and no discount"),
}


def standard_swap(clause: str) -> tuple[dict, str] | None:
    """(term overrides, label) that make this clause match its public standard, or None when not modelled."""
    return SWAPS.get(clause.replace(" (existing SAFE)", ""))


def cost_line(label: str, holder: str, deltas: list[tuple[float, float]], pts: float, scenario: str = "") -> str:
    """Neutral sentence: holder's payout change at each exit and ownership change if the standard term applied."""
    def one(e, d):
        word = "more" if d > 0.5 else "less" if d < -0.5 else "the same"
        amt = f"EUR {abs(d):,.0f} {word}" if word != "the same" else "the same"
        return f"{amt} at a EUR {e / 1e6:g}M exit"
    parts = [one(e, d) for e, d in deltas]
    pay = ", ".join(parts[:-1]) + f" and {parts[-1]}" if len(parts) > 1 else "".join(parts)
    own = "unchanged" if abs(pts) < 0.005 else f"{pts:+.2f} pts"
    return f"With {label}{scenario}, {holder} would receive {pay}; {holder}'s ownership: {own}."


def _m(v: float) -> str:
    return f"{v / 1e6:.1f}M" if abs(v) >= 1e6 else f"{v:,.0f}"


def _found(terms: list[Term]) -> dict[str, Term]:
    return {t.key: t for t in terms if t.value is not None and t.status != "not_found"}


def _diff(clause: str, term: Term, differs: bool, what: str) -> ClauseDiff:
    s = STANDARDS[clause]
    return ClauseDiff(clause=clause, standard=s["standard"], standard_source=s["source"],
                      found_quote=term.quote, page=term.page, differs=differs, what_changes=what)


def compare(terms: list[Term]) -> list[ClauseDiff]:
    """One ClauseDiff per standard clause that appears in the extracted terms."""
    t = _found(terms)
    v = {k: x.value for k, x in t.items()}
    amount: Optional[float] = float(v["investment_amount"]) if "investment_amount" in v else None
    money = f"its {_m(amount)}" if amount else "its investment"
    out: list[ClauseDiff] = []

    if "liq_pref_multiple" in t:
        mult = float(v["liq_pref_multiple"])
        paid = f" ({_m(mult * amount)})" if amount else ""
        out.append(_diff("Liquidation preference", t["liq_pref_multiple"], mult != 1.0,
                         f"Investor is paid {mult:g}x its investment{paid} before common holders receive anything."))

    if "participating" in t:
        cap = v.get("participation_cap_multiple")
        if not v["participating"]:
            what = "Investor takes either its preference or its as-converted share of the exit, not both."
        elif cap is not None:
            total = _m(float(cap) * amount) if amount else f"{float(cap):g}x its investment"
            what = (f"Investor receives {money} back and also shares in the remainder until it has received "
                    f"{total} ({float(cap):g}x); above that point it can convert to common instead.")
        else:
            what = f"Investor receives {money} back and also shares pro rata in everything that remains, with no cap."
        out.append(_diff("Participation", t["participating"], bool(v["participating"]), what))

    if "anti_dilution" in t:
        kind = v["anti_dilution"]
        what = {"full_ratchet": "In a down round the investor's conversion price drops all the way to the new "
                                "price, whatever the number of new shares issued.",
                "none": "The investor's conversion price does not change in a down round."}.get(
            kind, "In a down round the conversion price moves part of the way to the new price, weighted by the "
                  "new shares issued against all shares outstanding.")
        out.append(_diff("Anti-dilution", t["anti_dilution"], kind == "full_ratchet", what))

    if "option_pool_post_pct" in t:
        pct = float(v["option_pool_post_pct"])
        out.append(_diff("Option pool", t["option_pool_post_pct"], pct > 0.10 + 1e-9,
                         f"The pool is set at {pct:.0%} of the post-money capitalization inside the pre-money "
                         f"valuation, so any new pool shares dilute existing holders and not the incoming investor."))

    if "pro_rata" in t:
        out.append(_diff("Pro rata", t["pro_rata"], not v["pro_rata"],
                         "Investor may buy into future rounds to keep its ownership percentage." if v["pro_rata"]
                         else "Investor has no contractual right to buy into future rounds."))

    has_cap_or_discount = bool(v.get("valuation_cap") or v.get("discount"))
    if "mfn" in t:
        what = ("If later SAFEs are issued on better terms, this holder may adopt those terms." if v["mfn"]
                else "Later SAFEs on better terms do not change this SAFE.")
        if v["mfn"] and has_cap_or_discount:
            what += " This SAFE also has a valuation cap or discount; YC's MFN form has neither."
        out.append(_diff("MFN", t["mfn"], bool(v["mfn"]) and has_cap_or_discount, what))

    if "board_seats_investor" in t:
        seats = int(v["board_seats_investor"])
        out.append(_diff("Board composition", t["board_seats_investor"], seats > 1,
                         f"Investors appoint {seats} board seat{'s' if seats != 1 else ''}."))

    if "founder_vesting_months" in t:
        months = int(v["founder_vesting_months"])
        out.append(_diff("Founder vesting", t["founder_vesting_months"], months != 48,
                         f"Founder shares vest over {months} months ({months / 12:g} years)."))

    if has_cap_or_discount:
        cap, disc = v.get("valuation_cap"), v.get("discount")
        parts = ([f"the cap price (post-money cap {_m(float(cap))})"] if cap else []) + \
                ([f"the round price less {float(disc):.0%}"] if disc else [])
        what = "SAFE converts at " + (parts[0] if len(parts) == 1 else f"the lower of {parts[0]} and {parts[1]}") + "."
        out.append(_diff("Valuation cap / discount", t["valuation_cap"] if cap else t["discount"],
                         bool(cap and disc), what))
    return out
