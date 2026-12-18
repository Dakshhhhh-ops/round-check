"""What-if negotiation agent. The founder asks about a change (here) or gives a goal (goal.py); the model tells which.

A change: the founder's question -> scenarios -> the existing round maths, one run per scenario.

Plan -> verify -> (one repair) -> founder confirms -> tools run -> compare. The LLM only translates the question
into term changes, and every change must quote the founder's own words. Every number comes from `compute_fn`
(the same round maths as the reveal), never from the model. With no model, a regex parser plans instead.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from . import goal as G
from .llm import LLMUnavailable, chat_json

# key -> (label, kind, low, high). Values are the units of roundcheck.types TERM_KEYS (fractions, multiples, EUR).
LEVERS = {
    "pre_money_valuation": ("Pre-money valuation", "money", 1e5, 1e10),
    "investment_amount": ("Amount raised", "money", 1e4, 1e10),
    "option_pool_post_pct": ("Option pool (share of post-money)", "frac", 0.0, 0.3),
    "liq_pref_multiple": ("Liquidation preference", "mult", 0.0, 3.0),
    "participating": ("Participating preferred", "bool", None, None),
    "participation_cap_multiple": ("Participation cap", "cap", 1.0, 10.0),
    "valuation_cap": ("SAFE valuation cap", "money", 1e5, 1e10),
    "discount": ("SAFE discount", "frac", 0.0, 0.5),
}
FOR_INSTRUMENT = {
    "priced": ("pre_money_valuation", "investment_amount", "option_pool_post_pct", "liq_pref_multiple",
               "participating", "participation_cap_multiple"),
    "safe": ("investment_amount", "valuation_cap", "discount"),
}
MAX_SCENARIOS, MAX_CHANGES = 4, 4

SYSTEM = """You turn a startup founder's what-if question about a funding round into scenarios to calculate.
You never calculate results and never give advice. A scenario is a set of term changes. Use only these keys:
{keys}
Units: money in EUR as a plain number (2.5M = 2500000); option_pool_post_pct and discount as fractions (10% = 0.1);
multiples as numbers (2x = 2); participating true/false; participation_cap_multiple null means uncapped.
Every change must give from_question: the exact words of the question it comes from, copied character for character.
If the question compares options ("2x cap or no participation"), make one scenario per option.
If part of the question cannot be expressed with these keys, list it in cannot_model instead of guessing.
If the founder states a result they want instead of a change ("I want at least 5M if we sell for 30M", "how do I keep
45%?"), leave scenarios empty and fill goal: metric "payout" (target and exit in EUR) or "ownership" (target as a
fraction, exit null), from_question, and keep: the terms the founder says must not change. Otherwise goal is null."""
SCHEMA = ('{"scenarios": [{"name": "short label", "changes": [{"key": "one of the keys", "value": 0, '
          '"from_question": "exact words"}]}], "goal": null or {"metric": "payout or ownership", "target": 0, "exit": 0, '
          '"from_question": "exact words", "keep": [{"key": "one of the keys", "from_question": "exact words"}]}, '
          '"cannot_model": ["text"]}')


@dataclass
class Change:
    key: str
    value: object
    from_question: str


@dataclass
class Scenario:
    name: str
    changes: list[Change]


@dataclass
class Plan:
    scenarios: list[Scenario] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)   # shown to the founder: what was not modelled and why
    source: str = "regex"                               # "llm" | "llm+repair" | "regex"
    goal: Optional[G.Goal] = None                       # set when the founder gave a goal instead of a change
    steps: list[G.Step] = field(default_factory=list)   # what the goal agent tried, in order
    found_by: str = ""                                  # "agent" | "fixed", once the goal has been searched


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def describe(key: str, value) -> str:
    label, kind, *_ = LEVERS[key]
    if key == "participating":
        return "Participation: yes" if value else "No participation"
    if kind == "money":
        return f"{label}: EUR {value:,.0f}"
    if kind == "frac":
        return f"{label}: {value * 100:.3g}%"
    if kind == "bool":
        return f"{label}: {'yes' if value else 'no'}"
    if kind == "cap":
        return f"{label}: {'none (uncapped)' if value is None else f'{value:g}x'}"
    return f"{label}: {value:g}x"


def describe_all(over: dict) -> list[str]:
    """Without participation there is no cap to mention."""
    return [describe(k, v) for k, v in over.items() if not (k == "participation_cap_multiple" and over.get("participating") is False)]


def _coerce(key: str, value):
    """Value in the lever's units, or raise ValueError with a reason the founder can read."""
    label, kind, lo, hi = LEVERS[key]
    if kind == "bool":
        if isinstance(value, bool):
            return value
        raise ValueError(f"{label} must be yes or no")
    if kind == "cap" and value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label}: {value!r} is not a number")
    v = float(value)
    if kind == "frac" and 1 < v <= 100:
        v /= 100  # "10" for 10 %: the unit is unambiguous in this range
    if not lo <= v <= hi:
        shown = f"{v:.0%}" if kind == "frac" else f"{v:,.4g}"
        raise ValueError(f"{label}: {shown} is outside the range Round Check models")
    return v


def verify(raw: dict, question: str, instrument: str, current: dict) -> Plan:
    """Keep only grounded, known, in-range changes. Everything dropped is explained in plan.problems."""
    allowed = FOR_INSTRUMENT["safe" if instrument.startswith("safe") else "priced"]
    q, plan = _norm(question), Plan()
    if isinstance(raw.get("goal"), dict):
        try:
            plan.goal = G.verify_goal(raw["goal"], question, allowed)
            return plan
        except ValueError as e:
            plan.problems.append(str(e))
    for item in (raw.get("cannot_model") or [])[:5]:
        plan.problems.append(f"Not modelled: {item}")
    for sc in [s for s in raw.get("scenarios") or [] if isinstance(s, dict)][:MAX_SCENARIOS]:
        name = str(sc.get("name") or f"Scenario {len(plan.scenarios) + 1}")[:60]
        kept = []
        for ch in [c for c in sc.get("changes") or [] if isinstance(c, dict)][:MAX_CHANGES]:
            key, quote = ch.get("key"), str(ch.get("from_question") or "")
            if key not in LEVERS:
                plan.problems.append(f"{name}: '{key}' is not a term Round Check can change")
            elif key not in allowed:
                plan.problems.append(f"{name}: {LEVERS[key][0]} does not apply to this round's instrument")
            elif not quote.strip() or _norm(quote) not in q:
                plan.problems.append(f"{name}: the change to {LEVERS[key][0]} is not in your question's words")
            else:
                try:
                    kept.append(Change(key, _coerce(key, ch.get("value")), quote))
                except ValueError as e:
                    plan.problems.append(f"{name}: {e}")
        # participation cap given without participation: the cap only bites on a participating preference
        keys = {c.key for c in kept}
        if "participation_cap_multiple" in keys and "participating" not in keys and not current.get("participating"):
            kept.append(Change("participating", True, next(c.from_question for c in kept
                                                           if c.key == "participation_cap_multiple")))
        if kept:
            plan.scenarios.append(Scenario(name, kept))
    return plan


# ---------------------------------------------------------------- regex planner (no model)
_NUM = r"(\d+(?:[.,]\d+)?)"
_MONEY = rf"(?:€|eur\s*|\$)?\s*{_NUM}\s*(m\b|mn\b|million|k\b|thousand)?"
_SPLIT = re.compile(r";|\n|\bvs\.?\b|\bversus\b|\bor\b|\balternatively\b", re.I)


def _money(num: str, unit: str | None) -> float:
    v = float(num.replace(",", "."))
    u = (unit or "").lower()
    return v * (1e6 if u.startswith("m") else 1e3 if u.startswith(("k", "t")) else 1)


def _regex_changes(part: str, instrument: str) -> list[dict]:
    out = []

    def add(key, value, m):
        out.append({"key": key, "value": value, "from_question": m.group(0)})

    low = part.lower()
    if m := re.search(r"\b(?:non-?participating|no participation|without participation|drop(?:s|ping)? (?:the )?participation)\b", part, re.I):
        add("participating", False, m)
        out.append({"key": "participation_cap_multiple", "value": None, "from_question": m.group(0)})
    elif m := re.search(rf"particip\w*[^.;]{{0,30}}?(?:cap(?:ped)?|limit(?:ed)?|at|to)\s*(?:at|of|to)?\s*{_NUM}\s*x", part, re.I) \
            or re.search(rf"(?:cap(?:ped)?|limit(?:ed)?)\s*(?:the )?particip\w*\s*(?:at|to)\s*{_NUM}\s*x", part, re.I):
        add("participation_cap_multiple", float(m.group(1).replace(",", ".")), m)
    if m := re.search(rf"{_NUM}\s*x\s*(?:liq\w*|pref\w*|non-?particip\w*)|(?:liq\w*\s*)?pref\w*\s*(?:of|at|to|down to)\s*{_NUM}\s*x", part, re.I):
        add("liq_pref_multiple", float((m.group(1) or m.group(2)).replace(",", ".")), m)
    if m := re.search(rf"pool[^.;%]{{0,25}}?{_NUM}\s*%|{_NUM}\s*%\s*(?:option )?pool", part, re.I):
        add("option_pool_post_pct", float((m.group(1) or m.group(2)).replace(",", ".")) / 100, m)
    if m := re.search(rf"{_NUM}\s*%\s*discount|discount[^.;%]{{0,20}}?{_NUM}\s*%|\bno discount\b", part, re.I):
        add("discount", 0.0 if "no discount" in m.group(0).lower() else
            float((m.group(1) or m.group(2)).replace(",", ".")) / 100, m)
    if m := re.search(rf"pre-?\s?money[^.;\d]{{0,25}}?{_MONEY}|valu\w*\s*(?:of|at|to)\s*{_MONEY}", part, re.I):
        g = m.groups()
        num, unit = (g[0], g[1]) if g[0] else (g[2], g[3])
        key = "valuation_cap" if instrument.startswith("safe") else "pre_money_valuation"
        add(key, _money(num, unit), m)
    elif instrument.startswith("safe") and (m := re.search(rf"\bcap\w*\s*(?:of|at|to)\s*{_MONEY}", part, re.I)) \
            and "particip" not in low:
        add("valuation_cap", _money(m.group(1), m.group(2)), m)
    if m := re.search(rf"(?:rais\w*|tak\w*|amount\w*)\s*(?:only |just )?(?:of )?{_MONEY}", part, re.I):
        if m.group(2) or float(m.group(1).replace(",", ".")) >= 1e4:
            add("investment_amount", _money(m.group(1), m.group(2)), m)
    return out


def regex_plan(question: str, instrument: str, current: dict) -> Plan:
    allowed = FOR_INSTRUMENT["safe" if instrument.startswith("safe") else "priced"]
    if (raw_goal := G.regex_goal(question, allowed)) and (p := verify({"goal": raw_goal}, question, instrument, current)).goal:
        return p
    parts = [p for p in _SPLIT.split(question) if p.strip()]
    raw = {"scenarios": [{"name": p.strip()[:60], "changes": _regex_changes(p, instrument)} for p in parts]}
    raw["scenarios"] = [s for s in raw["scenarios"] if s["changes"]]
    plan = verify(raw, question, instrument, current)
    if not plan.scenarios:
        plan.problems.append("No term change found in the question. Try: 'participation capped at 2x', "
                             "'pool 8%', 'pre-money 12M' or '1x non-participating'. Or give a goal: "
                             "'at least 7.5M for me at a 20M sale'.")
    return plan


# ---------------------------------------------------------------- the agent
def plan(question: str, instrument: str, current: dict, use_llm: bool = True, call_log: list | None = None,
         **llm_kwargs) -> Plan:
    """Model plans, code verifies, one repair call fixes what failed. Falls back to the regex planner."""
    question = (question or "").strip()[:600]
    if not question:
        return Plan(problems=["Type a question first."])
    if not use_llm:
        return regex_plan(question, instrument, current)
    allowed = FOR_INSTRUMENT["safe" if instrument.startswith("safe") else "priced"]
    system = SYSTEM.format(keys="\n".join(f"- {k}: {LEVERS[k][0]}" for k in allowed))
    now = json.dumps({k: current.get(k) for k in allowed})
    user = f"Current terms: {now}\nInstrument: {instrument}\nQuestion: {question}"
    try:
        raw, _ = chat_json(system, user, SCHEMA, "whatif_plan", call_log=call_log, **llm_kwargs)
        out = verify(raw, question, instrument, current)
        out.source = "llm"
        if out.problems and not out.goal and len(out.scenarios) < MAX_SCENARIOS:
            fix = "\n".join(f"- {p}" for p in out.problems)
            raw2, _ = chat_json(system, f"{user}\n\nYour last answer had these problems. Answer again, fixing them, "
                                        f"and copy from_question exactly from the question:\n{fix}",
                                SCHEMA, "whatif_repair", call_log=call_log, **llm_kwargs)
            second = verify(raw2, question, instrument, current)
            if second.goal or len(second.scenarios) >= len(out.scenarios):
                out, out.source = second, "llm+repair"
        if not out.scenarios and not out.goal:  # the model found nothing usable: try the rules before giving up
            rx = regex_plan(question, instrument, current)
            if rx.scenarios or rx.goal:
                rx.problems = out.problems + rx.problems
                return rx
        return out
    except LLMUnavailable:
        rx = regex_plan(question, instrument, current)
        rx.problems.insert(0, "No AI model answered, so the question was read by pattern matching.")
        return rx


def run(scenarios: list[Scenario], compute_fn, base: dict, holder: str, exits: list[float]) -> list[dict]:
    """Tool step: one compute_fn call per scenario. Each row: name, changes, ownership, payouts and deltas vs base."""
    own0 = base["res"].ownership_after.get(holder, 0.0)
    pay0 = {r["exit"]: r.get(holder, 0.0) for r in base["table"]}
    rows = []
    for sc in scenarios:
        over = {c.key: c.value for c in sc.changes}
        row = {"name": sc.name, "over": over, "changes": describe_all(over)}
        try:
            r = compute_fn(row["over"])
        except Exception as e:  # noqa: BLE001 - a bad scenario must not break the others
            row["error"] = str(e) or type(e).__name__
            rows.append(row)
            continue
        own = r["res"].ownership_after.get(holder, 0.0)
        pay = {x["exit"]: x.get(holder, 0.0) for x in r["table"]}
        row.update(ownership=own, ownership_delta_pts=(own - own0) * 100,
                   payouts={e: pay.get(e, 0.0) for e in exits},
                   payout_deltas={e: pay.get(e, 0.0) - pay0.get(e, 0.0) for e in exits})
        rows.append(row)
    return rows


def sensitivity(compute_fn, base: dict, instrument: str, current: dict, holder: str, exit_value: float,
                exits: list[float] | None = None) -> list[dict]:
    """One fixed move per term, run one at a time, sorted by how much the holder's payout moves at exit_value.
    Facts, not advice."""
    moves = []
    if instrument.startswith("safe"):
        if (c := current.get("valuation_cap")) is not None:
            moves.append(("Valuation cap 20% higher", {"valuation_cap": float(c) * 1.2}))
        if current.get("discount"):
            moves.append(("No discount", {"discount": 0.0}))
    else:
        if (p := current.get("pre_money_valuation")) is not None:
            moves.append(("Pre-money 20% higher", {"pre_money_valuation": float(p) * 1.2}))
        if (q := current.get("option_pool_post_pct")) and q >= 0.05:
            moves.append(("Option pool 5 points smaller", {"option_pool_post_pct": float(q) - 0.05}))
        if (m := current.get("liq_pref_multiple")) and m > 1:
            moves.append(("1x preference", {"liq_pref_multiple": 1.0}))
        if current.get("participating"):
            moves.append(("Non-participating", {"participating": False, "participation_cap_multiple": None}))
            cap = current.get("participation_cap_multiple")
            if cap is None or cap > 2:
                moves.append(("Participation capped at 2x", {"participation_cap_multiple": 2.0}))
    scen = [Scenario(n, [Change(k, v, "") for k, v in o.items()]) for n, o in moves]
    rows = [r for r in run(scen, compute_fn, base, holder, exits or [exit_value]) if "error" not in r]
    return sorted(rows, key=lambda r: -abs(r["payout_deltas"][exit_value]))


def effect_line(row: dict, holder: str) -> str:
    """Neutral sentence for the negotiate list."""
    if "error" in row:
        return f"Could not be calculated: {row['error']}"
    pays = ", ".join(f"EUR {d:+,.0f} at a EUR {e / 1e6:g}M exit" for e, d in row["payout_deltas"].items())
    return (f"{'; '.join(row['changes'])}. {holder}: ownership {row['ownership'] * 100:.1f}% "
            f"({row['ownership_delta_pts']:+.2f} pts); payout {pays}.")
