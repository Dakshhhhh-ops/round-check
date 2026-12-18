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


def _others(f: Fact) -> str:
    """Said next to a value the code had to pick: which column it used, and what else the model states."""
    if not f.ambiguous:
        return f" ({f.column})" if "÷" in f.column else ""
    rest = [c for c in f.candidates if c["cell"] != f.cell]
    more = f" and {len(rest) - 4} more" if len(rest) > 4 else ""
    return (f" (column \"{f.column}\"" if f.column else " (no column header") + "; the model also says " + ", ".join(
        f"{_n(c['value'])} in {c['cell']}" + (f" ({c['column']})" if c["column"] else "") for c in rest[:4]) + more + ")"


def _term(terms: list[Term], key: str) -> Optional[Term]:
    return next((t for t in terms if t.key == key and t.value is not None and t.status != "not_found"), None)


def _model_value(metric: str, facts: list[Fact], terms: list[Term]) -> Optional[tuple[float, str, str]]:
    """(value, cell, arithmetic) the deck is checked against, or None when data is missing."""
    if metric == "arr":
        if f := _fact(facts, "arr"):
            return f.value, f.cell, f"ARR {f.cell} = {_n(f.value)}{_others(f)}"
        if f := _fact(facts, "mrr"):
            return f.value * 12, f.cell, f"MRR {_n(f.value)} ({f.cell}) x 12 = {_n(f.value * 12)}{_others(f)}"
        return None
    if metric == "mrr":
        if f := _fact(facts, "mrr"):
            return f.value, f.cell, f"MRR {f.cell} = {_n(f.value)}{_others(f)}"
        if f := _fact(facts, "arr"):
            return f.value / 12, f.cell, f"ARR {_n(f.value)} ({f.cell}) / 12 = {_n(f.value / 12)}{_others(f)}"
        return None
    if metric == "raise_amount":
        if t := _term(terms, "investment_amount"):
            where = f"term sheet p.{t.page}" if t.page else "term sheet"
            return float(t.value), where, f"investment amount in {where} = {_n(float(t.value))}"
        if f := _fact(facts, "raise_amount"):
            return f.value, f.cell, f"raise amount {f.cell} = {_n(f.value)}{_others(f)}"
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
    return (f.value, f.cell, f"{f.label or metric} {f.cell} = {_n(f.value)}{_others(f)}") if f else None


def _runway_context(c: Claim, claims: list[Claim], facts: list[Fact], terms: list[Term]) -> tuple[str, bool]:
    """Deck-implied burn = (cash + raise) / deck months, using the deck's own cash and raise when it states them."""
    burn = _fact(facts, "monthly_burn")
    deck = {x.metric: x.value for x in claims if x.value is not None}
    model_cash, model_raise = _fact(facts, "cash"), _model_value("raise_amount", facts, terms)
    cash = deck.get("cash", model_cash.value if model_cash else None)
    raised = deck.get("raise_amount", model_raise[0] if model_raise else None)
    if not (burn and cash is not None and raised is not None and c.value):
        return "", False
    implied = (cash + raised) / c.value
    why = []
    if model_raise and abs(raised - model_raise[0]) > TOLERANCE * model_raise[0]:
        why.append(f"the deck counts a raise of {_n(raised)}, the model side {_n(model_raise[0])} ({model_raise[1]})")
    if abs(implied - burn.value) > TOLERANCE * burn.value:
        why.append(f"the deck's months imply a burn of {_n(round(implied))} a month, the model uses {_n(burn.value)}")
    text = (f"Deck-implied monthly burn: (cash {_n(cash)} + raise {_n(raised)}) / {_n(c.value)} months = "
            f"{_n(round(implied))}; model burn {_n(burn.value)} ({burn.cell}).")
    if why:
        text += " Basis differs: " + "; ".join(why) + "."
    return text, bool(why)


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
        context, basis = _runway_context(c, claims, facts, terms) if c.metric == "runway_months" else ("", False)
        out.append(Conflict(
            metric=c.metric, deck_value=c.value, model_value=value, deck_quote=c.quote, deck_page=c.page,
            model_cell=cell,
            explanation=f"Deck p.{c.page} says {_n(c.value)} (\"{c.quote}\"). Model: {maths}. "
                        f"Difference {off:.1%}.",
            severity="high" if off > HIGH else "medium", context=context, basis_differs=basis))
    return out


def unchecked(claims: list[Claim], facts: list[Fact], terms: list[Term]) -> list[str]:
    """Metrics that were not compared: no deck claim, or the model/term data is missing."""
    claimed = {c.metric for c in claims if c.value is not None}
    if claimed & {"arr", "mrr"}:  # ARR and MRR are one check: a deck states one or the other
        claimed |= {"arr", "mrr"}
    return [m for m in METRICS if m not in claimed or _model_value(m, facts, terms) is None]
