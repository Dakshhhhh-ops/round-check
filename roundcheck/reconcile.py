"""Compare deck claims with the financial model and the term sheet."""
from __future__ import annotations

from typing import Optional

from roundcheck.types import Claim, Conflict, Fact, Term

TOLERANCE = 0.05   # up to 5 % off is not a conflict
HIGH = 0.20        # more than 20 % off is high severity
METRICS = ("runway_months", "arr", "mrr", "raise_amount", "headcount", "cash", "monthly_burn")


def _n(v: float) -> str:
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.1f}"


def _fact(facts: list[Fact], metric: str) -> Optional[Fact]:
    return next((f for f in facts if f.metric == metric and f.value is not None), None)


def _term(terms: list[Term], key: str) -> Optional[Term]:
    return next((t for t in terms if t.key == key and t.value is not None and t.status != "not_found"), None)


def _model_value(metric: str, facts: list[Fact], terms: list[Term]) -> Optional[tuple[float, str, str]]:
    """(value, cell, arithmetic) the deck is checked against, or None when data is missing."""
    if metric == "arr":
        if f := _fact(facts, "arr"):
            return f.value, f.cell, f"ARR {f.cell} = {_n(f.value)}"
        if f := _fact(facts, "mrr"):
            return f.value * 12, f.cell, f"MRR {_n(f.value)} ({f.cell}) x 12 = {_n(f.value * 12)}"
        return None
    if metric == "mrr":
        if f := _fact(facts, "mrr"):
            return f.value, f.cell, f"MRR {f.cell} = {_n(f.value)}"
        if f := _fact(facts, "arr"):
            return f.value / 12, f.cell, f"ARR {_n(f.value)} ({f.cell}) / 12 = {_n(f.value / 12)}"
        return None
    if metric == "raise_amount":
        if t := _term(terms, "investment_amount"):
            where = f"term sheet p.{t.page}" if t.page else "term sheet"
            return float(t.value), where, f"investment amount in {where} = {_n(float(t.value))}"
        if f := _fact(facts, "raise_amount"):
            return f.value, f.cell, f"raise amount {f.cell} = {_n(f.value)}"
        return None
    if metric == "runway_months":
        cash, burn = _fact(facts, "cash"), _fact(facts, "monthly_burn")
        raised = _model_value("raise_amount", facts, terms)
        if not (cash and burn and raised) or burn.value <= 0:
            return None
        months = (cash.value + raised[0]) / burn.value
        maths = (f"(cash {_n(cash.value)} ({cash.cell}) + net raise {_n(raised[0])} ({raised[1]})) "
                 f"/ burn {_n(burn.value)} ({burn.cell}) = {months:.1f} months")
        return months, f"{cash.cell},{burn.cell}", maths
    f = _fact(facts, metric)
    return (f.value, f.cell, f"{f.label or metric} {f.cell} = {_n(f.value)}") if f else None


def reconcile(claims: list[Claim], facts: list[Fact], terms: list[Term]) -> list[Conflict]:
    """One Conflict per deck claim that is more than 5 % away from the model/term value."""
    out = []
    for c in claims:
        if c.metric not in METRICS or c.value is None:
            continue
        model = _model_value(c.metric, facts, terms)
        if model is None:
            continue
        value, cell, maths = model
        off = abs(c.value - value) / abs(value) if value else (0.0 if c.value == 0 else float("inf"))
        if off <= TOLERANCE:
            continue
        out.append(Conflict(
            metric=c.metric, deck_value=c.value, model_value=value, deck_quote=c.quote, deck_page=c.page,
            model_cell=cell,
            explanation=f"Deck p.{c.page} says {_n(c.value)} (\"{c.quote}\"). Model: {maths}. "
                        f"Difference {off:.1%}.",
            severity="high" if off > HIGH else "medium"))
    return out


def unchecked(claims: list[Claim], facts: list[Fact], terms: list[Term]) -> list[str]:
    """Metrics that were not compared: no deck claim, or the model/term data is missing."""
    claimed = {c.metric for c in claims if c.value is not None}
    if claimed & {"arr", "mrr"}:  # ARR and MRR are one check: a deck states one or the other
        claimed |= {"arr", "mrr"}
    return [m for m in METRICS if m not in claimed or _model_value(m, facts, terms) is None]
