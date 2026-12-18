"""Goal-seeking negotiation agent: "at least EUR 7.5M for me at a EUR 20M sale" -> packages of term changes that reach it.

Loop: the model picks experiments -> code refuses anything off limits -> code calculates -> the model sees the results
and picks the next ones, until the goal is reached or MAX_STEPS is used up. The model never states a result: every
number, every "reached" and the size of every change comes from `compute_fn`, the same round maths as the report.
With no model, a fixed search over the same tools answers instead.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from itertools import combinations
from typing import Optional

from .llm import LLMUnavailable, chat_json
from .maths import waterfall_table

DEFAULT_EXIT = 20e6
MAX_STEPS, MAX_TRIES, MAX_PACKAGES = 4, 3, 3
TOLERANCE = 1e-9


@dataclass
class Goal:
    metric: str                  # "payout" (EUR at `exit`) | "ownership" (fraction after the round)
    target: float
    quote: str                   # the founder's own words
    exit: Optional[float] = None
    exit_assumed: bool = False
    keep: list[str] = field(default_factory=list)  # term keys the founder said must not move


@dataclass
class Try:
    changes: list[str]           # described for the founder
    value: Optional[float] = None  # EUR or fraction, from code
    reached: bool = False
    refused: str = ""


@dataclass
class Step:
    why: str                     # the model's reason, shown only if it contains no number of its own
    tries: list[Try]


# ---------------------------------------------------------------- reading the goal
_AMOUNT = re.compile(r"(\d+(?:[.,\s]\d{3})+(?!\d)|\d+(?:[.,]\d+)?)\s*(m\b|mn\b|millions?\b|k\b|thousand\b|%)?", re.I)
_WANTS = re.compile(r"\b(at least|no less than|not less than|minimum|or more|goal|end up with|walk away with|reach|"
                    r"how (?:do|can|could|would) (?:i|we))\b", re.I)
_SALE = re.compile(r"\b(sale|sells?|sold|selling|exits?|acquired|acquisition)\b", re.I)
_OWNS = re.compile(r"\b(own|owning|ownership|stake|equity|of the company)\b", re.I)
_FIXED = re.compile(r"(?:without (?:changing|touching|moving)|(?:won'?t|will not|can'?t|cannot|refuses? to|not) (?:move|budge|change|touch|"
                    r"negotiate)(?: on)?|(?:must|should|has to|have to) (?:stay|not change)|keep(?:ing)?|leave|leaving)", re.I)
_NAMES = {"pre_money_valuation": r"pre-?\s?money|valuation(?! cap)", "investment_amount": r"amount|money raised|round size|raise",
          "option_pool_post_pct": r"pool", "liq_pref_multiple": r"liquidation|preference",
          "participating": r"participat\w*", "participation_cap_multiple": r"participation cap",
          "valuation_cap": r"valuation cap|\bcap\b|valuation", "discount": r"discount"}


def amounts(text: str) -> list[tuple[float, str, int]]:
    """(value, "%" or "", position) of every number in the text; 7.5M, 7,500,000 and 45% are read."""
    out = []
    for m in _AMOUNT.finditer(text):
        raw, unit = m.group(1), (m.group(2) or "").lower()
        raw = re.sub(r"[.,\s]", "", raw) if re.fullmatch(r"\d+(?:[.,\s]\d{3})+", raw) else raw.replace(",", ".")
        v = float(raw) * (1e6 if unit.startswith("m") else 1e3 if unit in ("k", "thousand") else 1)
        out.append((v / 100 if unit == "%" else v, "%" if unit == "%" else "", m.start()))
    return out


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def verify_goal(raw: dict, question: str, allowed: tuple) -> Goal:
    """Every number must be in the founder's own sentence. Raises ValueError with a reason the founder can read."""
    metric, quote = raw.get("metric"), str(raw.get("from_question") or "")
    if metric not in ("payout", "ownership"):
        raise ValueError("Give a goal as money you take home at a sale price, or as a share of the company you keep.")
    if not quote.strip() or _norm(quote) not in _norm(question):
        raise ValueError("The goal is not in your own words.")
    said = amounts(question)
    near = lambda v, unit: any(u == unit and abs(x - v) <= 1e-6 * max(1.0, abs(v)) for x, u, _ in said)  # noqa: E731
    target = raw.get("target")
    if isinstance(target, bool) or not isinstance(target, (int, float)):
        raise ValueError("Your goal needs a number, for example: at least 7.5M at a 20M sale.")
    target = float(target)
    if metric == "ownership" and 1 < target <= 100:
        target /= 100
    if not near(target, "%" if metric == "ownership" else ""):
        raise ValueError("The number in the goal is not one you wrote.")
    if metric == "ownership" and not 0 < target < 1 or metric == "payout" and not 1e3 <= target <= 1e10:
        raise ValueError("That goal is outside the range Round Check can work with.")
    sale, assumed = None, False
    if metric == "payout":
        sale = raw.get("exit")
        if isinstance(sale, (int, float)) and not isinstance(sale, bool) and 1e5 <= sale <= 1e11 and near(float(sale), ""):
            sale = float(sale)
        else:
            sale, assumed = DEFAULT_EXIT, True
    keep = []
    for k in raw.get("keep") or []:
        if isinstance(k, dict) and k.get("key") in allowed and str(k.get("from_question") or "").strip() \
                and _norm(k["from_question"]) in _norm(question) and k["key"] not in keep:
            keep.append(k["key"])
    return Goal(metric, target, quote, sale, assumed, keep)


def regex_goal(question: str, allowed: tuple) -> dict | None:
    """The goal in a sentence, by rules; None when it does not read like one."""
    if re.match(r"\s*what if\b", question, re.I) or not _WANTS.search(question):
        return None
    said = amounts(question)
    keep = []
    for m in _FIXED.finditer(question):
        rest = re.split(r"[.;]|\bbut\b|\bif\b", question[m.end():])[0][:80]
        before = re.split(r"[.;,]|\band\b", question[:m.start()])[-1]
        # "the valuation won't move" names the term before the verb, "won't move on the valuation" after it
        phrase = before if re.match(r"(must|should|has|have)", m.group(0), re.I) or not re.match(r"\W*\w", rest) else rest
        for k in allowed:
            if re.search(_NAMES[k], phrase, re.I) and not (k == "participating" and re.search("participation cap", phrase, re.I)):
                keep.append({"key": k, "from_question": m.group(0) + rest if phrase is rest else before + m.group(0)})
    share = [v for v, u, _ in said if u == "%"]
    if len(share) == 1 and _OWNS.search(question):
        return {"metric": "ownership", "target": share[0], "from_question": question, "keep": keep}
    money = [(v, at) for v, u, at in said if u == "" and v >= 1e4]
    sale = _SALE.search(question)
    if len(money) == 1 and not sale:
        return {"metric": "payout", "target": money[0][0], "from_question": question, "keep": keep}
    if len(money) == 2 and sale:
        # "a 20M sale": the amount ends right before the word; otherwise it is the first one after it ("sold for 20M")
        just_before = [a for a in money if re.fullmatch(r"[\d.,\s]+(?:m|mn|millions?|k|thousand)?\s*(?:€|eur|euros?|\$)?\s*(?:euro\s*)?",
                                                         question[a[1]:sale.start()], re.I)]
        price = (just_before or [a for a in money if a[1] > sale.start()] or money[-1:])[0]
        wanted = next(a for a in money if a is not price)
        return {"metric": "payout", "target": wanted[0], "exit": price[0], "from_question": question, "keep": keep}
    return None


def money(v: float) -> str:
    return f"€{v:,.0f}"


def show(goal: Goal, v: float) -> str:
    return money(v) if goal.metric == "payout" else f"{v:.1%}"


def describe_goal(goal: Goal, holder: str) -> str:
    if goal.metric == "ownership":
        return f"{holder} keeps at least {goal.target * 100:g}% after this round"
    return f"{holder} takes home at least {money(goal.target)} if the company sells for {money(goal.exit)}"


# ---------------------------------------------------------------- the tools, all plain code
class Bench:
    """What the agent may use: try a set of changes, or find the smallest change of one term that reaches the goal."""

    def __init__(self, goal: Goal, compute_fn, instrument: str, current: dict, holder: str):
        from . import whatif as W  # whatif plans goals too: imported here to keep the two modules free of a cycle
        self.W, self.goal, self.compute, self.holder = W, goal, compute_fn, holder
        self.allowed = W.FOR_INSTRUMENT["safe" if instrument.startswith("safe") else "priced"]
        self.current, self.memo = current, {}
        self.start = self.value({})

    def open_keys(self) -> list[str]:
        return [k for k in self.allowed if not self.locked(k)]

    def locked(self, key: str) -> str:
        """Why the founder's words rule this term out, or "". Removing participation also removes its cap."""
        name = self.W.LEVERS[key][0]
        if key in self.goal.keep:
            return f"{name} must not change: the founder said so"
        cap = "participation_cap_multiple"
        if key == "participating" and cap in self.goal.keep and self.current.get(cap) is not None:
            return f"{name} must not change: without it there is no participation cap, and the founder said the cap must stay"
        return ""

    def value(self, over: dict) -> float:
        key = tuple(sorted(over.items(), key=lambda x: x[0]))
        if key not in self.memo:
            res = self.compute(over)["res"]
            self.memo[key] = (res.ownership_after.get(self.holder, 0.0) if self.goal.metric == "ownership"
                              else waterfall_table(res.post, [self.goal.exit])[0].get(self.holder, 0.0))
        return self.memo[key]

    def reached(self, over: dict) -> bool:
        return self.value(over) >= self.goal.target * (1 - TOLERANCE)

    def clean(self, changes) -> dict:
        """Term changes the founder allows, in range. Raises ValueError with the reason."""
        over = {}
        for ch in changes if isinstance(changes, list) else []:
            key = ch.get("key") if isinstance(ch, dict) else None
            if key not in self.allowed:
                raise ValueError(f"'{key}' is not a term of this round that can be changed")
            if why := self.locked(key):
                raise ValueError(why)
            over[key] = self.W._coerce(key, ch.get("value"))
        over = {k: v for k, v in over.items() if v != self.current.get(k)}
        if self.ends_participation(over):
            raise ValueError("a cap that low ends participation, and the founder said participation must stay")
        return self.complete(over)

    def ends_participation(self, over: dict) -> bool:
        """A cap no higher than the preference leaves nothing to participate in: off limits when participation must stay."""
        cap = {**self.current, **over}.get("participation_cap_multiple")
        return ("participating" in self.goal.keep and bool(self.current.get("participating")) and bool(over)
                and cap is not None and cap <= float({**self.current, **over}.get("liq_pref_multiple") or 1))

    def complete(self, over: dict) -> dict:
        """A cap only means something with participation, and non-participating has none."""
        if over.get("participating") is False and self.current.get("participation_cap_multiple") is not None:
            over["participation_cap_multiple"] = None
        return over

    def _ladder(self, key: str) -> list:
        """Values from just past today's to the best one for the founder, in steps people negotiate in."""
        now, kind = self.current.get(key), self.W.LEVERS[key][1]
        if key == "participating":
            return [False] if now else []
        if key == "participation_cap_multiple":
            floor = max(float(self.current.get("liq_pref_multiple") or 1), 1.0)
            top = float(now) if now is not None else 5.5
            return [x / 2 for x in range(int(top * 2), 1, -1) if floor <= x / 2 < top
                    and not self.ends_participation({key: x / 2})] if self.current.get("participating") else []
        if now is None:
            return []
        if key == "liq_pref_multiple":
            return [x / 2 for x in range(int(now * 2), 1, -1) if x / 2 < now]
        if kind == "frac":  # half points down to zero
            return [x / 200 for x in range(int(round(now * 200, 6)), -1, -1) if x / 200 < now - 1e-9]
        step = 1e5 if now >= 2e6 else 1e4
        if key == "investment_amount":
            return [x * step for x in range(int(now / step), int(now / 2 / step), -1) if x * step < now]
        return [x * step for x in range(int(now / step) + 1, int(now * 3 / step) + 1)]

    def smallest(self, key: str, over: dict | None = None):
        """The smallest change of `key` that reaches the goal on top of `over`; None when even the largest does not."""
        rungs = self._ladder(key)
        at = lambda i: {**(over or {}), **self.complete({key: rungs[i]})}  # noqa: E731
        if not rungs or not self.reached(at(len(rungs) - 1)):
            return None
        lo, hi = 0, len(rungs) - 1  # the holder's number rises along the ladder, so halving finds the first rung
        while lo < hi:
            mid = (lo + hi) // 2
            lo, hi = (lo, mid) if self.reached(at(mid)) else (mid + 1, hi)
        return at(lo)

    def trim(self, over: dict) -> dict:
        """Ask for no more than the goal needs: drop changes it does without, then shrink the others."""
        out = dict(over)
        for key in list(out):
            less = {k: v for k, v in out.items() if k != key}
            if key in out and less and not (key == "participation_cap_multiple" and out.get("participating") is False) \
                    and self.reached(self.complete(less)):
                out = less
        for key in list(out):
            rungs = self._ladder(key)
            if key in out and len(rungs) > 1 and out[key] is not None and not isinstance(out[key], bool):
                small = self.smallest(key, {k: v for k, v in out.items() if k != key})
                up = rungs[-1] > rungs[0]
                ask = lambda v: sum(r < v if up else r > v for r in rungs)  # rungs between today's value and v  # noqa: E731
                if small and ask(small[key]) < ask(out[key]):  # only ever shrink the ask
                    out = small
        return out

    def text(self, over: dict) -> list[str]:
        return self.W.describe_all(over)


# ---------------------------------------------------------------- the agent
SYSTEM = """You negotiate a funding round for a startup founder. You search for term changes that reach the founder's goal.
You cannot calculate. Each turn you choose 1 to 3 experiments, code runs them, and you see the results next turn.
Two tools:
- "try": code calculates one set of term changes.
- "find_smallest": code finds the smallest change of the term in "key" that reaches the goal, on top of "changes".
Terms you may change: {keys}
Units: money in EUR as a plain number; option_pool_post_pct and discount as fractions; multiples as numbers;
participating true/false; participation_cap_multiple null means no cap.
Rules:
- Never change these terms, the founder said so: {keep}
- Look for up to 3 different routes, each changing different terms, so the founder has a choice.
- Prefer one change over two, and asks investors often accept (1x non-participating, a smaller pool) over extreme ones.
- Raising less money shortens the runway: use it only when nothing else works.
- If one term alone cannot reach the goal, combine two: the stronger one in "changes", the other with find_smallest.
- Learn from the results so far. Never repeat an experiment.
- "why" is one plain sentence on what you learned and why you try this next. Put no numbers in it.
- Set "done" to true with no experiments when you have 3 routes or nothing useful is left."""
SCHEMA = ('{"why": "one sentence", "experiments": [{"tool": "try or find_smallest", "key": "for find_smallest only", '
          '"changes": [{"key": "term", "value": 0}]}], "done": false}')


def _run_one(bench: Bench, x: dict) -> tuple[Try, dict | None]:
    """One experiment -> what happened, and the changes when they are worth keeping."""
    label = [str(x.get("key") or "")] if isinstance(x, dict) else []
    try:
        if not isinstance(x, dict) or x.get("tool") not in ("try", "find_smallest"):
            raise ValueError("unknown tool")
        changes = x.get("changes") if isinstance(x.get("changes"), list) else []
        if x["tool"] == "find_smallest":  # the term to search often comes back with a placeholder value as well
            changes = [c for c in changes if not (isinstance(c, dict) and c.get("key") == x.get("key"))]
        over = bench.clean(changes)
        if x["tool"] == "find_smallest":
            key = x.get("key")
            if key not in bench.allowed:
                raise ValueError(f"'{key}' is not a term of this round that can be changed")
            if why := bench.locked(key):
                raise ValueError(why)
            over.pop(key, None)
            found = bench.smallest(key, over)
            if found is None:
                rungs = bench._ladder(key)
                if not rungs:
                    raise ValueError(f"{bench.W.LEVERS[key][0]} cannot move any further in the founder's favour")
                best = {**over, **bench.complete({key: rungs[-1]})}
                return Try(bench.text(best), bench.value(best)), best
            over = found
        if not over:
            raise ValueError("this changes nothing")
        return Try(bench.text(over), bench.value(over), bench.reached(over)), over
    except ValueError as e:
        return Try([x for x in label if x], refused=str(e)), None
    except Exception as e:  # noqa: BLE001 - terms the maths cannot combine are a result, not a crash
        return Try([x for x in label if x], refused=f"could not be calculated ({getattr(e, 'message', None) or type(e).__name__})"), None


def _grounded(why: str, seen: str) -> str:
    """The model's reason, or nothing if it states a number that code did not give it."""
    why = re.sub(r"\s+", " ", str(why or "")).strip()[:240]
    known = {v for v, _, _ in amounts(seen)}
    return why if all(v in known for v, _, _ in amounts(why)) else ""


def _agent(bench: Bench, steps: list[Step], tried: list[dict], call_log, llm_kwargs):
    W, goal = bench.W, bench.goal
    system = SYSTEM.format(keys=", ".join(f"{k} ({W.LEVERS[k][0]})" for k in bench.open_keys()),
                           keep=", ".join(goal.keep) or "none")
    head = (f"Goal: {describe_goal(goal, bench.holder)}\nToday's terms: "
            f"{json.dumps({k: bench.current.get(k) for k in bench.allowed})}\n"
            f"With today's terms: {show(goal, bench.start)}. Still missing: {show(goal, goal.target - bench.start)}.")
    for n in range(MAX_STEPS):
        done = "\n".join(f"- {', '.join(t.changes) or 'experiment'}: " + (f"refused, {t.refused}" if t.refused else
                         f"{show(goal, t.value)}, {'GOAL REACHED' if t.reached else 'not reached'}")
                         for s in steps for t in s.tries)
        user = f"{head}\nResults so far:\n{done or '- none yet'}\nTurns left: {MAX_STEPS - n}"
        raw, _ = chat_json(system, user, SCHEMA, "goal_step", call_log=call_log, **llm_kwargs)
        todo = raw.get("experiments") if isinstance(raw.get("experiments"), list) else []
        if raw.get("done") and not todo:
            return
        out = []
        for x in todo[:MAX_TRIES]:
            t, over = _run_one(bench, x)
            if over is not None and over in tried:
                continue
            out.append(t)
            if over is not None:
                tried.append(over)
        if not out:  # nothing new: another turn would only repeat itself
            return
        steps.append(Step(_grounded(raw.get("why"), user + json.dumps(todo)), out))
        if len({frozenset(o) for o in tried if bench.reached(o)}) >= MAX_PACKAGES:
            return


def fixed_search(bench: Bench) -> list[dict]:
    """Every term alone, then pairs: one term at its best for the founder plus the smallest change of another."""
    keys = [k for k in bench.open_keys() if k != "investment_amount"] + [k for k in bench.open_keys() if k == "investment_amount"]
    out = [o for k in keys if (o := bench.smallest(k))]
    if all("investment_amount" in o for o in out):  # raising less costs runway: look for another way too
        for a, b in combinations([k for k in keys if bench._ladder(k)], 2):
            if {a, b} != {"participating", "participation_cap_multiple"} and \
                    (o := bench.smallest(b, bench.complete({a: bench._ladder(a)[-1]}))):
                out.append(o)
    return out


def seek(goal: Goal, compute_fn, instrument: str, current: dict, holder: str, use_llm: bool = True,
         call_log: list | None = None, steps: list | None = None, tried: list | None = None, **llm_kwargs) -> dict:
    """steps, tried: pass the lists of a search that was cut short to keep what it already found.
    {"packages": [{key: value}], "steps": [Step], "source", "start", "best"}: packages reach the goal, smallest first."""
    bench = Bench(goal, compute_fn, instrument, current, holder)
    out = {"packages": [], "steps": [] if steps is None else steps, "source": "fixed", "start": bench.start, "best": None}
    if bench.reached({}):
        return out
    tried = [] if tried is None else tried
    if use_llm:
        try:
            _agent(bench, out["steps"], tried, call_log, llm_kwargs)
        except LLMUnavailable:
            pass  # the steps already taken stay; the fixed search fills in
    good = [o for o in tried if bench.reached(o)]
    if good:
        out["source"] = "agent"
    else:
        good = fixed_search(bench)
        tried += good
    packs = []
    for o in sorted((bench.trim(o) for o in good), key=lambda o: (len(bench.text(o)), "investment_amount" in o)):
        if o not in packs and not any(set(p) == set(o) for p in packs):
            packs.append(o)
    out["packages"] = packs[:MAX_PACKAGES]
    if not packs:  # say how close it gets instead of nothing
        tops = [bench.complete({k: bench._ladder(k)[-1]}) for k in bench.open_keys() if bench._ladder(k)]
        everything = tried + tops + [bench.complete({k: v for top in tops for k, v in top.items()})] * bool(tops)
        if everything:
            best = max(everything, key=bench.value)
            out["best"] = {"changes": bench.text(best), "value": bench.value(best)}
    return out
