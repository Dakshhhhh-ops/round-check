"""Decision log and small state helpers for the web app. Pure functions."""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone

from .types import Holder

CHOICES = {
    "conflict": {"deck_right": "Deck is right", "model_right": "Model is right", "fix_both": "Both need fixing"},
    "clause": {"accept": "Accept", "negotiate": "Negotiate", "ask_lawyer": "Ask a lawyer"},
    "whatif": {"propose": "Propose to the investor", "keep_in_mind": "Keep as a fallback",
               "drop": "Taken off the list"},
}
# Only the risky direction needs a written reason; every other choice is one click.
REASON_REQUIRED = {("clause", "accept"), ("conflict", "deck_right")}
NOT_CHECKED = "not checked by the founder"
MIN_REASON = 10
HOLDER_CLASSES = ("common", "pool", "preferred", "safe")
_CELL = re.compile(r"^.+!\$?[A-Za-z]{1,3}\$?\d+$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_log() -> dict:
    return {"created_at": now_iso(), "guesses": None, "terms": [], "maths": None, "decisions": []}


def _norm(reason: str | None) -> str:
    return " ".join((reason or "").lower().split())


def validate_reason(reason: str | None, log: dict | None = None) -> str | None:
    """Return an error message, or None when the reason is long enough and not a copy of a logged reason."""
    n = len((reason or "").strip())
    if n < MIN_REASON:
        return f"Write a reason of at least {MIN_REASON} characters ({n} so far)."
    same = next((d for d in (log or {}).get("decisions", []) if d.get("reason") and _norm(d["reason"]) == _norm(reason)),
                None)
    if same:
        return (f"You already gave this exact reason for {same['subject']}. "
                "Write a reason about this item so the log shows why each call was made.")
    return None


def validate_cell_ref(ref: str | None) -> str | None:
    if not _CELL.match((ref or "").strip()):
        return "Name the model cell to fix, like Summary!C7."
    return None


def lock_guesses(holder: str, dilution_pts: float, payout_20m: float, runway: float, at: str | None = None,
                 example_values: bool = False, would_sign: str | None = None) -> dict:
    """example_values: the founder locked the pre-filled examples unchanged (logged so the reveal can say so)."""
    if not 0 <= dilution_pts <= 100:
        raise ValueError("Dilution guess must be between 0 and 100 percentage points.")
    if payout_20m < 0 or runway < 0:
        raise ValueError("Payout and runway guesses cannot be negative.")
    return {"holder": holder, "dilution_pts": float(dilution_pts), "payout_20m": float(payout_20m),
            "runway_months": float(runway), "locked_at": at or now_iso(), "example_values": bool(example_values),
            "would_sign": would_sign}


def add_decision(log: dict, kind: str, subject: str, choice: str, reason: str,
                 extra: dict | None = None, at: str | None = None) -> dict:
    """Return a new log with one decision appended. Raises ValueError with a readable message.

    Deciding the same item again keeps the earlier entry, marked superseded_at."""
    if choice not in CHOICES.get(kind, {}):
        raise ValueError(f"Pick one of: {', '.join(CHOICES.get(kind, {}).values()) or 'nothing (unknown kind)'}.")
    at, reason = at or now_iso(), (reason or "").strip()
    same = [d for d in log.get("decisions", []) if d["kind"] == kind and d["subject"] == subject]
    if (kind, choice) in REASON_REQUIRED:
        err = validate_reason(reason, {"decisions": [d for d in log.get("decisions", []) if d not in same]})
        if err:
            raise ValueError(err)
    extra = dict(extra or {})
    if kind == "conflict" and choice == "deck_right":
        err = validate_cell_ref(extra.get("model_cell_to_fix"))
        if err:
            raise ValueError(err)
    entry = {"kind": kind, "subject": subject, "choice": choice, "choice_label": CHOICES[kind][choice],
             "reason": reason, "at": at, **extra}
    earlier = [{"superseded_at": at, **d} if d in same else d for d in log.get("decisions", [])]
    return {**log, "decisions": [*earlier, entry]}


def current(log: dict) -> list[dict]:
    """The decisions that stand: without the ones the founder changed later."""
    return [d for d in log.get("decisions", []) if "superseded_at" not in d]


def decided(log: dict, kind: str) -> set[str]:
    return {d["subject"] for d in current(log) if d["kind"] == kind}


def _default(o):
    if is_dataclass(o):
        return asdict(o)
    return str(o)


def to_json(log: dict) -> str:
    return json.dumps(log, indent=2, ensure_ascii=False, default=_default)


def guess_gaps(guesses: dict, maths: dict) -> list[dict]:
    """Rows of guess vs maths. maths keys match guesses: dilution_pts, payout_20m, runway_months (None = not computed)."""
    rows = []
    for key, label, unit in (("dilution_pts", "Dilution", "pts"), ("payout_20m", "Payout at 20M exit", "EUR"),
                             ("runway_months", "Runway after the round", "months")):
        g, m = guesses.get(key), maths.get(key)
        gap = None if g is None or m is None else g - m
        rel = None if gap is None or not m else gap / abs(m)
        rows.append({"metric": label, "unit": unit, "guess": g, "maths": m, "gap": gap, "gap_rel": rel})
    return rows


def gap_driver(guess: float, start: float, steps: list[tuple[str, float]]) -> dict:
    """Which term explains most of the gap between a guess and the maths.

    steps: (term, value after adding that term) in order from start; the last value is the maths. Each term's
    share of the gap is the part of its move that lies between the guess and the maths. The term with the
    largest share is the main driver (None when no term's move lies between them)."""
    final = steps[-1][1] if steps else start
    lo, hi = sorted((guess, final))
    parts, prev = [], start
    for term, v in steps:
        a, b = sorted((prev, v))
        parts.append({"term": term, "moves": v - prev, "share_of_gap": max(0.0, min(b, hi) - max(a, lo))})
        prev = v
    best = max(parts, key=lambda p: p["share_of_gap"], default=None)
    if not best or best["share_of_gap"] <= 1e-9:
        return {"driver": None, "share": 0.0, "parts": parts}
    return {"driver": best["term"], "share": best["share_of_gap"], "parts": parts}


def decisions_table(log: dict) -> list[dict]:
    """Every conflict and differing-clause decision: item, the founder's choice, reason and timestamp."""
    kinds = {"conflict": "Deck vs model", "clause": "Clause"}
    return [{"Type": kinds[d["kind"]], "Item": d["subject"], "Your choice": d["choice_label"], "Reason": d["reason"],
             "At (UTC)": d["at"]} for d in current(log) if d["kind"] in kinds]


def _plain(v) -> str:
    """A term value as a founder would read it, not as the code stores it."""
    if v is None:
        return "not found"
    if isinstance(v, bool):
        return "yes" if v else "no"
    return {"safe_post": "post-money SAFE", "safe_pre": "pre-money SAFE", "priced": "priced round"}.get(
        v, str(v).replace("_", " "))


def negotiate_markdown(log: dict) -> str:
    """Markdown list of what the founder marked to negotiate, ask about, or fix. States facts and their own reasons.
    log["open_points"] (added by the web app) names the points with no decision: they are listed, never assumed."""
    ds = current(log)
    sections = [
        ("To negotiate", [d for d in ds if d["kind"] == "clause" and d["choice"] == "negotiate"]),
        ("Counter-proposals to raise", [d for d in ds if d["kind"] == "whatif" and d["choice"] == "propose"]),
        ("Fallback positions", [d for d in ds if d["kind"] == "whatif" and d["choice"] == "keep_in_mind"]),
        ("To ask a lawyer", [d for d in ds if d["kind"] == "clause" and d["choice"] == "ask_lawyer"]),
        ("Deck / model numbers to fix", [d for d in ds if d["kind"] == "conflict"]),
        ("Accepted as written", [d for d in ds if d["kind"] == "clause" and d["choice"] == "accept"]),
    ]
    out = ["# Round Check: negotiate list", "",
           f"Generated {now_iso()}. Your own decisions and reasons, recorded in Round Check.", ""]
    if log.get("guesses") and log.get("maths"):
        out += ["## Calibration: your guesses vs the maths", ""]
        if log["guesses"].get("example_values"):
            out += ["Guesses were the example values, not your own.", ""]
        for r in guess_gaps(log["guesses"], log["maths"]):
            if r["gap"] is None:
                out.append(f"- {r['metric']}: guess {r['guess']:,.1f} {r['unit']}, maths not computed")
                continue
            rel = f" ({abs(r['gap_rel']):.0%} off)" if r["gap_rel"] is not None else ""
            out.append(f"- {r['metric']}: guess {r['guess']:,.1f}, maths {r['maths']:,.1f} {r['unit']}, "
                       f"gap {r['gap']:+,.1f}{rel}")
        out.append("")
    undecided = [p for p in log.get("open_points", []) if p["status"] != "decided"]
    if undecided:
        out += ["## Not decided yet", "", "No decision was made on these points. Nothing here is accepted.", ""]
        for p in undecided:
            cost = (f": EUR {abs(p['impact_20m']):,.0f} {'more' if p['impact_20m'] >= 0 else 'less'} for the founder at "
                    "a EUR 20M exit with the standard term") if p.get("impact_20m") else (
                ": no payout difference at a EUR 20M exit" if p.get("impact_20m") == 0 else "")
            out.append(f"- **{p['subject']}** ({'clause' if p['kind'] == 'clause' else 'deck vs model'}){cost}")
        out.append("")
    if left_out := log.get("not_included"):
        out += ["## Clauses not included in these numbers", "",
                "Round Check found this wording in the term sheet but does not calculate it.", ""]
        out += [f"- {'**' + c['title'] + '** (can change what you are paid)' if c['can_change_payout'] else c['title']}, "
                f"page {c['page']}: \"{c['quote']}\"" for c in left_out]
        out.append("")
    unchecked = [t for t in log.get("terms", []) if t.get("checked_by") == NOT_CHECKED]
    if unchecked:
        out += ["## Terms not checked by the founder", "",
                "Read by the software only. They move no number in this report.", "",
                *[f"- {t.get('label', t['key'])} ({t['document']}): "
                  f"{_plain(t['value'])}" for t in unchecked], ""]
    for title, items in sections:
        out += [f"## {title}", ""]
        if not items:
            out += ["- None", ""]
            continue
        for d in items:
            line = f"- **{d['subject']}** ({d['choice_label']})" + (f": {d['reason']}" if d["reason"] else "")
            if d.get("what_changes"):
                line += f"  \n  Fact: {d['what_changes']}"
            if d.get("effect"):
                line += f"  \n  Round Check maths: {d['effect']}"
            if d.get("cost"):
                line += f"  \n  Against the standard: {d['cost']}"
            if d.get("context"):
                line += f"  \n  Context: {d['context']}"
            if d.get("quote"):
                line += f"  \n  Quote: \"{d['quote']}\""
            if d.get("model_cell_to_fix"):
                line += f"  \n  Model cell to fix: {d['model_cell_to_fix']}"
            out.append(line)
        out.append("")
    out += ["---", "Not legal or financial advice. Round Check shows facts and quotes; you decide.", ""]
    return "\n".join(out)


def parse_cap_table(text: str) -> tuple[list[Holder], dict[str, dict]]:
    """CSV with columns name,cls,shares,invested (aliases holder, class), optional valuation_cap, discount
    for SAFE rows and optional liq_pref_multiple, participating, participation_cap_multiple, seniority (higher is
    paid first). Returns (holders, {safe holder name: {"valuation_cap", "discount"}}). Raises ValueError naming the bad row."""
    alias = {"holder": "name", "class": "cls"}
    rows = [{alias.get(k.strip().lower(), k.strip().lower()): (v or "").strip() for k, v in r.items() if k}
            for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff")))]
    missing = [c for c in ("name", "cls", "shares", "invested") if not rows or c not in rows[0]]
    if missing:
        raise ValueError(f"Cap table CSV is missing the column(s) {', '.join(missing)}. "
                         "The header row needs: name, cls, shares, invested.")
    holders, safes = [], {}
    for i, r in enumerate(rows, start=2):
        if r["cls"] not in HOLDER_CLASSES:
            raise ValueError(f"Row {i}: cls must be one of {', '.join(HOLDER_CLASSES)} (got '{r['cls']}').")
        try:
            nums = {k: float(r[k].replace(",", "")) if r.get(k) else None
                    for k in ("shares", "invested", "valuation_cap", "discount", "liq_pref_multiple",
                              "participation_cap_multiple", "seniority")}
        except ValueError:
            raise ValueError(f"Row {i}: shares, invested, valuation_cap, discount and the preference columns "
                             "must be numbers.") from None
        if not r["name"] or nums["shares"] is None or nums["shares"] < 0 or (nums["invested"] or 0) < 0:
            raise ValueError(f"Row {i}: needs a name label and non-negative numbers.")
        investor = r["cls"] in ("preferred", "safe")  # money in: 1x non-participating unless the CSV says otherwise
        liq = nums["liq_pref_multiple"] if nums["liq_pref_multiple"] is not None else (1.0 if investor else 0.0)
        holders.append(Holder(r["name"], r["cls"], nums["shares"], nums["invested"] or 0.0, liq,
                              r.get("participating", "").lower() in ("true", "yes", "1", "y"),
                              nums["participation_cap_multiple"], nums["seniority"] or 0.0))
        if r["cls"] == "safe" and nums["valuation_cap"]:
            disc = nums["discount"] or 0.0
            safes[r["name"]] = {"valuation_cap": nums["valuation_cap"], "discount": disc / 100 if disc > 1 else disc}
    return holders, safes
