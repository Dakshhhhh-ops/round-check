"""Save and finish later: one JSON file the founder keeps, and the way back in.

The file holds inputs only (document text, guesses, ticks, choices). resume() replays them through the same Session methods
a founder uses, so every gate applies again and every number is calculated by the current code. The file is untrusted.
"""
from __future__ import annotations

import json
import logging
import math
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError

from roundcheck import extract
from roundcheck import session as S
from roundcheck import goal as G
from roundcheck import whatif as W
from roundcheck.types import TERM_KEYS, CallLog, Claim, Fact, Holder, Term
from web.backend import schemas as M
from web.backend.flow import BOOL_KEYS, CHOICE_OPTS, MAX_MB, SAFE_KEYS, TERM_LABELS, ApiError, Session

FORMAT, VERSION = "round-check-save", 1
MAX_BYTES = MAX_MB * 1024 * 1024


def _stamp(v: str) -> str:
    if datetime.fromisoformat(v).tzinfo is None:
        raise ValueError("time without a timezone")
    return v


Stamp = Annotated[str, Field(max_length=40), AfterValidator(_stamp)]


# ---------------------------------------------------------------- the file. Dataclasses are used as they are, so a new
# field with a default in roundcheck/types.py is saved by itself and may be missing from an older file.
class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SafeTerms(_Part):
    valuation_cap: float = Field(gt=0)
    discount: float = Field(ge=0, lt=1)


class Docs(_Part):
    source: Literal["sample company", "your files"]
    files: dict[Literal["term", "safe", "model", "deck", "cap"], str]
    term_pages: list[str] = Field(min_length=1)
    safe_pages: list[str]
    deck_pages: list[str]
    facts: list[Fact]
    cap: list[Holder]
    safe_terms: dict[str, SafeTerms]


class Guesses(M.GuessesLock):
    locked_at: Stamp


class Confirmed(M.TermsConfirm):
    confirmed_at: Stamp


class Decided(_Part):
    kind: Literal["conflict", "clause", "whatif"]
    subject: str
    choice: str
    reason: str
    at: Stamp
    model_cell_to_fix: Optional[str] = None


class Reveal(M.RevealRequest):
    """after: how many decisions had been made before it. Picking another model cell can replace some of them."""
    after: int = Field(ge=0)
    at: Stamp


class WhatIf(_Part):
    """A calculated what-if question. after: how many decisions had been made before it."""
    after: int = Field(ge=0)
    question: str = Field(max_length=600)
    plan: W.Plan


class SavedSign(M.SignIn):
    at: Stamp


class SavedFeedback(M.FeedbackIn):
    submitted_at: Stamp


class Saved(_Part):
    format: Literal["round-check-save"] = FORMAT
    version: Literal[1] = VERSION
    saved_at: Stamp
    created_at: Stamp
    mode: M.Mode
    docs: Docs
    terms: Optional[list[Term]]  # as read from the documents; None: not read yet
    safe_doc_terms: Optional[list[Term]]
    claims: Optional[list[Claim]]
    ai_calls: list[CallLog]
    notices: list[str]
    guesses: Optional[Guesses] = None
    confirmed: Optional[Confirmed] = None
    reveals: list[Reveal] = Field(default_factory=list, max_length=500)
    decisions: list[Decided] = Field(default_factory=list, max_length=500)  # each one is recalculated on resume
    whatif: list[WhatIf] = Field(default_factory=list, max_length=501)
    sign_after: Optional[SavedSign] = None
    feedback: Optional[SavedFeedback] = None


# ---------------------------------------------------------------- save
def _take_finished_reads(s: Session):
    """Keep AI answers that have arrived but were not opened yet, so resuming does not ask for them again."""
    done = lambda *kinds: any(k in s.reads for k in kinds) and all(  # noqa: E731
        s.reads[k].cut or s.reads[k].done.is_set() for k in kinds if k in s.reads)
    if s.terms is None and done("term", "safe"):
        s.take_terms()
    if s.claims is None and done("deck"):
        s.claims = s.take("deck", lambda: s.without_ai(extract.extract_claims, s.docs["deck_pages"], "deck"))


def save(s: Session) -> str:
    s.require(1)
    _take_finished_reads(s)
    log, made = s.log, s.log["decisions"]
    # an earlier question matters only if something was decided before the next one; the last one is still on screen
    ends = [n for n, _, _ in s.wi_runs[1:]] + [math.inf]
    runs = [{"after": n, "question": q, "plan": p} for (n, q, p), end in zip(s.wi_runs, ends) if n < end]
    g, docs = log["guesses"], {**s.docs, "facts": s.facts_read or s.docs["facts"]}
    text = Saved(
        saved_at=S.now_iso(), created_at=log["created_at"], mode=s.mode, docs=docs, terms=s.terms,
        safe_doc_terms=s.safe_doc_terms, claims=s.claims, ai_calls=s.calls, notices=s.notices,
        guesses=g and {k: g[k] for k in Guesses.model_fields},
        confirmed={"documents": s.confirm_input, "confirmed_at": s.confirmed_at} if s.confirmed else None,
        reveals=[{"after": n, "at": at, **sent} for n, at, sent in s.reveals],
        decisions=[{k: d[k] for k in Decided.model_fields if k in d} for d in made], whatif=runs,
        sign_after=log.get("sign_after"), feedback=s.feedback).model_dump_json(indent=1)
    if len(text.encode()) > MAX_BYTES:
        raise ApiError(422, "validation", f"Your documents hold too much text to save (the limit is {MAX_MB} MB).",
                       "Finish in this session, or download your list and the full record from the report.")
    return text


# ---------------------------------------------------------------- resume
def unusable(why: str) -> ApiError:
    return ApiError(400, "bad_file", f"This saved file cannot be used. {why}",
                    "Nothing was loaded. Choose another saved file, or start again with your documents.")


def _refuse(v):
    raise ValueError(f"{v} is not a number")


def _float(v: str) -> float:
    return float(v) if math.isfinite(float(v)) else _refuse(v)


def parse(data: bytes) -> Saved:
    if len(data) > MAX_BYTES:
        raise ApiError(400, "file_too_large", f"This saved file is over the limit of {MAX_MB} MB.",
                       "Choose the file you downloaded from Round Check.", limit_mb=MAX_MB)
    try:
        raw = json.loads(data, parse_constant=_refuse, parse_float=_float)
    except (ValueError, RecursionError):  # UnicodeDecodeError is a ValueError
        raise unusable("It is damaged or is not a Round Check file.") from None
    if not isinstance(raw, dict) or raw.get("format") != FORMAT:
        raise unusable("It was not made by “Save and finish later”.")
    if raw.get("version") != VERSION:
        raise unusable("It was made by a different version of Round Check.")
    try:
        f = Saved.model_validate(raw)
    except (ValidationError, RecursionError):
        raise unusable("Some of its contents are damaged.") from None
    if why := _problem(f):
        raise unusable(why)
    return f


def _problem(f: Saved) -> str | None:
    """What the upload and the document reader guarantee for a normal session, checked again for a file."""
    d = f.docs
    if not {"term", "model", "cap"} <= set(d.files) or any(
            bool(pages) != (kind in d.files) for kind, pages in (("safe", d.safe_pages), ("deck", d.deck_pages))):
        return "Its list of documents does not match its text."
    if any(not h.name or h.shares < 0 or h.invested < 0 for h in d.cap):
        return "Its cap table has a row without a name or with a negative number."
    for c in (c for x in d.facts for c in x.candidates):
        try:
            M.ModelCandidate.model_validate(c)
        except ValidationError:
            return "One of its model values cannot be read."
    if not any(h.cls == "common" for h in d.cap) or not sum(h.shares for h in d.cap):
        return "Its cap table needs shares and at least one common holder."
    for t in [*(f.terms or []), *(f.safe_doc_terms or [])]:
        number = isinstance(t.value, (int, float)) and not isinstance(t.value, bool)
        if t.key not in TERM_LABELS or not (t.value is None or (
                isinstance(t.value, bool) if t.key in BOOL_KEYS else t.value in CHOICE_OPTS[t.key].keys()
                if t.key in CHOICE_OPTS and isinstance(t.value, str) else number and t.key not in CHOICE_OPTS)):
            return "One of its terms has a value Round Check cannot read."
    if f.terms is not None and bool(d.safe_pages) != (f.safe_doc_terms is not None):
        return "Its terms do not match its documents."
    return None


def _all_keys(terms: list[Term], keys) -> list[Term]:
    found = {t.key: t for t in terms}
    return [found.pop(k, None) or Term(k, None, status="not_found", source="regex") for k in keys] + list(found.values())


def _replay(s: Session, f: Saved):
    s.docs = f.docs.model_dump(exclude={"facts", "cap"}) | {"facts": f.docs.facts, "cap": f.docs.cap}
    s.log = {**s.log, "created_at": f.created_at, "files": s.docs["files"], "cap_table": [asdict(h) for h in f.docs.cap]}
    s.terms = None if f.terms is None else _all_keys(f.terms, TERM_KEYS)
    s.safe_doc_terms = None if f.safe_doc_terms is None else _all_keys(f.safe_doc_terms, SAFE_KEYS)
    s.claims, s.calls, s.notices = f.claims, f.ai_calls, f.notices
    if g := f.guesses:
        s.lock_guesses(g.holder, g.dilution_pts, g.payout_20m, g.runway_months, g.would_sign)
        s.log["guesses"]["locked_at"] = g.locked_at
    if c := f.confirmed:
        s.confirm_terms({k: v.model_dump() for k, v in c.documents.items()})
        s.confirmed_at = c.confirmed_at
        s.log["document_ticks"] = [{**t, "at": c.confirmed_at} for t in s.log["document_ticks"]]
        s.log["terms"] = [{**t, "confirmed_at": t["confirmed_at"] and c.confirmed_at} for t in s.log["terms"]]
    if any(x.chosen for x in f.docs.facts):
        s.log["model_values"] = s.model_values()
    last = len(f.decisions)
    if any(x.after > last for x in [*f.whatif, *f.reveals]):
        raise unusable("Its what-if questions or model values do not match its decisions.")
    for n in range(last + 1):
        for r in f.reveals:
            if r.after == n:
                before = s.log["decisions"]
                s.reveal(r.safe_caps, r.cash, r.monthly_burn, {"cash": r.cash_cell, "monthly_burn": r.monthly_burn_cell})
                _restamp(s, before, r.at)
        for w in f.whatif:
            if w.after == n:
                _replay_whatif(s, w)
        if n < last:
            _replay_decision(s, f.decisions[n])
    if f.sign_after:
        s.set_sign(f.sign_after.answer)
        s.log["sign_after"]["at"] = f.sign_after.at
    if f.feedback:
        s.set_feedback(f.feedback.model_dump(exclude={"submitted_at"}))
        s.feedback["submitted_at"] = f.feedback.submitted_at


def _replay_whatif(s: Session, w: WhatIf):
    s.require(6)
    cur, inst, _ = s._current()
    if w.plan.goal:
        return _replay_goal(s, w, cur, inst)
    plan = W.verify({"scenarios": [asdict(x) for x in w.plan.scenarios]}, w.question, inst, cur)
    if plan.scenarios != w.plan.scenarios:
        raise unusable("One of its what-if questions does not match its changes.")
    s.wi_id, s.wi_question, s.wi_plan = s.wi_id + 1, w.question, w.plan
    s.actions["whatif_questions"] += 1
    s.whatif_run(s.wi_id, True)


def _replay_goal(s: Session, w: WhatIf, cur: dict, inst: str):
    """The agent's steps are kept as a record; the goal, its packages and every number are checked by code again."""
    g, holder = w.plan.goal, s.result["holder"]
    keep = [{"key": k, "from_question": w.question} for k in g.keep]
    goal = G.verify_goal({"metric": g.metric, "target": g.target, "exit": g.exit, "from_question": g.quote, "keep": keep},
                         w.question, W.FOR_INSTRUMENT["safe" if inst.startswith("safe") else "priced"])
    bench = G.Bench(goal, s.compute, inst, cur, holder)
    packages = [bench.clean([asdict(c) for c in sc.changes]) for sc in w.plan.scenarios]
    if goal != g or not w.plan.found_by or len(packages) > G.MAX_PACKAGES or not all(map(bench.reached, packages)):
        raise unusable("One of its goals does not match its changes.")
    fixed = G.seek(goal, s.compute, inst, cur, holder, use_llm=False) if not packages else {"best": None}
    s.wi_id, s.wi_question, s.wi_plan = s.wi_id + 1, w.question, W.Plan(problems=w.plan.problems, source=w.plan.source, goal=goal)
    s.actions["whatif_questions"] += 1
    s.actions["whatif_runs"] += 1
    s.goal_done({"packages": packages, "steps": w.plan.steps, "source": w.plan.found_by, "start": bench.start,
                 "best": fixed["best"]})


def _restamp(s: Session, before: list[dict], at: str):
    """What this step replaced was just stamped with the time of the replay."""
    now = s.log["decisions"]
    s.log["decisions"] = [{**x, "superseded_at": at} if x != old else x for x, old in zip(now, before)] + now[len(before):]


def _replay_decision(s: Session, d: Decided):
    before = s.log["decisions"]
    if d.kind == "conflict":
        s.decide_conflict(d.subject, d.choice, d.reason, d.model_cell_to_fix)
    elif d.kind == "clause":
        s.decide_clause(d.subject, d.choice, d.reason)
    else:
        s.whatif_decide(d.subject, d.choice, d.reason)
    _restamp(s, before, d.at)
    s.log["decisions"][-1] = {**s.log["decisions"][-1], "at": d.at}


def resume(s: Session, data: bytes) -> dict:
    if s.docs:
        raise ApiError(409, "already_locked", "Files were already read for this session.",
                       "Choose Start over in the menu, then continue from your saved file.")
    f = parse(data)
    new = Session()  # replayed on the side: s changes only once everything worked
    new.mode, new.resumed = "no_llm", f.saved_at
    try:
        _replay(new, f)
    except ApiError as e:
        raise e if e.code == "bad_file" else unusable(e.message) from None
    except Exception:  # noqa: BLE001 - whatever an edited file breaks, the founder gets a plain answer
        logging.exception("A saved file could not be replayed")
        raise unusable("Some of its contents are damaged.") from None
    # a founder who turned hosted AI off must not have it switched on by resuming
    new.mode = s.mode if f.mode == "hosted" else f.mode
    s.__dict__.update({k: v for k, v in new.__dict__.items() if k not in ("id", "lock", "touched", "keys")})
    s.start_reads()  # only what the file says was never read
    return s.snapshot()
