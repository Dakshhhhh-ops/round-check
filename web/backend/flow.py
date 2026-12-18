"""The Round Check wizard: one Session object per founder, one method per API endpoint.

Every founder checkpoint is enforced here, on the server; every number comes from roundcheck/. Methods return plain dicts
shaped like web/backend/schemas.py and raise ApiError with a message written for the founder.
"""
from __future__ import annotations

import copy
import io
import logging
import threading
import time
import uuid
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from functools import wraps
from dataclasses import asdict, replace
from pathlib import Path

from roundcheck import clauses as CL
from roundcheck import extract, llm, maths, parse, reconcile
from roundcheck import session as S
from roundcheck import goal as G
from roundcheck import whatif as W
from roundcheck.types import TERM_KEYS, Term

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "sample"
STEPS = ["Files", "Your guesses", "Confirm terms", "Reveal", "Conflicts", "Clauses", "Report"]
EXAMPLE_GOAL = "I want at least €7.3M if we sell for €20M, and the investor won't move on the valuation."  # also in WhatIfPanel.tsx
EXITS = [2e6, 5e6, 10e6, 20e6, 50e6]
OFFER = "Counter-offer: "  # decision subjects of the fixed moves, so they never meet a scenario the founder typed
EXAMPLE_GUESSES = (10.0, 5_000_000.0, 12.0)
EXAMPLE_NOTE = "Your guesses were the example values, not your own, so these gaps say little about your intuition."
FOOTER = "Not legal or financial advice. Round Check shows facts and quotes; you decide."
MAX_MB = 20

TERM_LABELS = {
    "instrument": "Instrument", "investment_amount": "Investment amount (EUR)",
    "valuation_cap": "SAFE valuation cap (EUR)", "discount": "SAFE discount (%)",
    "pre_money_valuation": "Pre-money valuation (EUR)", "option_pool_post_pct": "Option pool target (% of post-money)",
    "liq_pref_multiple": "Liquidation preference (x invested)", "participating": "Participating preferred",
    "participation_cap_multiple": "Participation cap (x invested)", "anti_dilution": "Anti-dilution",
    "pro_rata": "Pro-rata rights", "mfn": "Most-favoured-nation (MFN) clause",
    "senior_to_existing": "New investors are paid before earlier investors",
    "board_seats_investor": "Investor board seats", "founder_vesting_months": "Founder vesting (months)",
}
CHOICE_OPTS = {
    "instrument": {"priced": "Priced round", "safe_post": "Post-money SAFE", "safe_pre": "Pre-money SAFE"},
    "anti_dilution": {"broad_weighted": "Broad-based weighted average", "full_ratchet": "Full ratchet", "none": "None"},
}
SOURCE_LABELS = {"regex": "pattern matching", "llm": "an AI model", "founder": "you"}
BOOL_KEYS = {"participating", "pro_rata", "mfn", "senior_to_existing"}
INT_KEYS = {"board_seats_investor", "founder_vesting_months"}
PCT_KEYS = {"discount", "option_pool_post_pct"}
MULT_KEYS = {"liq_pref_multiple", "participation_cap_multiple"}
SAFE_ONLY = ("valuation_cap", "discount", "mfn")
SAFE_KEYS = ("instrument", "investment_amount", "valuation_cap", "discount", "pro_rata", "mfn")
FILE_TYPES = {"term": (".pdf", ".docx"), "safe": (".pdf", ".docx"), "model": (".xlsx",), "deck": (".pdf",),
              "cap": (".csv",)}
FILE_LABELS = {"term": "Term sheet", "safe": "Existing SAFE", "model": "Financial model", "deck": "Pitch deck",
               "cap": "Cap table"}
METRIC_LABELS = {"cash": "Cash", "monthly_burn": "Monthly burn", "arr": "ARR", "mrr": "MRR",
                 "runway_months": "Runway", "headcount": "Headcount", "raise_amount": "Raise amount"}
GLOSSARY = {
    "liq_pref_multiple": "Liquidation preference: in a sale, the investor gets this multiple of its money back "
                         "before founders and staff get anything.",
    "participating": "Participation: after taking its preference, a participating investor also shares in what is "
                     "left, as if it held ordinary shares too.",
    "option_pool_post_pct": "Pool top-up: options for future hires are created before the new money comes in, so "
                            "only the existing holders are diluted by them.",
    "mfn": "MFN (most favoured nation): if the company later gives another investor better terms, this holder can "
           "take them too.",
    "pro_rata": "Pro rata: the investor's right to buy enough shares in later rounds to keep its percentage.",
}
CLAUSE_KEYS = {"Liquidation preference": "liq_pref_multiple", "Participation": "participating",
               "Option pool": "option_pool_post_pct", "MFN": "mfn", "Pro rata": "pro_rata"}
TERM_GROUPS = {
    "Price and amount": ("instrument", "investment_amount", "valuation_cap", "discount", "pre_money_valuation",
                         "option_pool_post_pct"),
    "Preference": ("liq_pref_multiple", "participating", "participation_cap_multiple", "senior_to_existing"),
    "Governance and rights": ("anti_dilution", "pro_rata", "mfn", "board_seats_investor", "founder_vesting_months"),
}
# What the maths (compute) and the clause cost lines read, by instrument: only these block when uncertain.
# tests/test_api.py changes every other term and checks that no number moves.
MONEY_KEYS = {
    "priced": {"instrument", "investment_amount", "pre_money_valuation", "option_pool_post_pct", "liq_pref_multiple",
               "participating", "anti_dilution"},
    "safe": {"instrument", "investment_amount", "valuation_cap", "discount"},
}
NEEDED = {"priced": ("investment_amount", "pre_money_valuation", "option_pool_post_pct", "liq_pref_multiple"),
          "safe": ("investment_amount", "valuation_cap")}
CAP_TEMPLATE = ("name,cls,shares,invested,valuation_cap,discount\n"
                "Founder A,common,4500000,0,,\nFounder B,common,4500000,0,,\nESOP,pool,1000000,0,,\n"
                "Angel 1,safe,0,250000,6000000,0.2\n")
SEVERITY = {"high": "more than 20 % apart", "medium": "5 to 20 % apart"}
PLAN_SOURCES = {"llm": "AI model", "llm+repair": "AI model, after one self-correction", "regex": "pattern matching"}
UPLOAD_FIX = "Fix the file and upload it again, or try the sample company to see how Round Check works."


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, next_step: str = "", **details):
        super().__init__(message)
        self.status, self.code, self.message, self.next_step, self.details = status, code, message, next_step, details

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "next_step": self.next_step,
                          "details": self.details}}


def needs(msg: str, **details) -> ApiError:
    return ApiError(422, "needs_input", msg, "Go back to Confirm terms, re-open them and type the value from "
                                             "your document.", **details)


def bad(msg: str, next_step: str = "", **details) -> ApiError:
    return ApiError(422, "validation", msg, next_step, **details)


# ---------------------------------------------------------------- small helpers
def eur(x) -> str:
    return "not computed" if x is None else f"€{x:,.0f}"


def _num(v):
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _same(a, b) -> bool:
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return abs(na - nb) < 1e-9
    return a == b


def clean(t: Term) -> bool:
    """Quote verified and the value read from it; a keyword-read yes/no or category keeps its own tick."""
    low = t.source == "regex" and (t.key in BOOL_KEYS or t.key in CHOICE_OPTS)
    return t.status == "found" and bool(t.quote) and t.value is not None and not low and not t.note


def instrument_of(t: dict) -> str:
    """The confirmed instrument, or the one the stated terms imply."""
    return t.get("instrument") or ("safe_post" if t.get("valuation_cap") and not t.get("pre_money_valuation")
                                   else "priced")


def off_by(guess, actual):
    return None if actual is None else abs(guess - actual) / abs(actual) if actual else 0.0


def far_off(rel) -> bool:
    return rel is not None and round(rel, 2) >= 0.2


def input_kind(key: str) -> str:
    return ("choice" if key in CHOICE_OPTS else "bool" if key in BOOL_KEYS else "int" if key in INT_KEYS
            else "pct" if key in PCT_KEYS else "mult" if key in MULT_KEYS else "money")


def coerce_input(key: str, v):
    """A value typed by the founder, checked against the input kind of its term."""
    if v is None:
        return None
    label, kind = TERM_LABELS.get(key, key), input_kind(key)
    if kind == "choice":
        if v not in CHOICE_OPTS[key]:
            raise bad(f"{label}: choose one of {', '.join(CHOICE_OPTS[key].values())}.")
        return v
    if kind == "bool":
        if not isinstance(v, bool):
            raise bad(f"{label}: answer yes or no.")
        return v
    n = _num(v)
    if n is None or n < 0 or (kind == "pct" and n > 1):
        raise bad(f"{label}: type a number{' between 0 and 1 (a fraction: 0.12 = 12 %)' if kind == 'pct' else ' of 0 or more'}.")
    return int(n) if kind == "int" else n


def subjects_for(labels: list[str]) -> list[str]:
    """Decision subjects: a label that appears twice gets ' (2)' and so on, so each item is decided once."""
    return [lb if labels.count(lb) == 1 else f"{lb} ({n + 1})" for n, lb in enumerate(labels)]


_OLLAMA = {"at": 0.0, "up": False}


def ollama_running() -> bool:
    """1 s probe, cached for a minute, so no request waits on a dead localhost port."""
    if time.time() - _OLLAMA["at"] > 60:
        try:
            _OLLAMA["up"] = llm.ollama_up()
        except Exception:  # noqa: BLE001 - advisory
            _OLLAMA["up"] = False
        _OLLAMA["at"] = time.time()
    return _OLLAMA["up"]


# ---------------------------------------------------------------- built-in measurement
# (step, event that opens it, event that completes it). Reveal is "complete" when the founder first opens the open
# points (report, conflicts or clauses), so its minutes are reading time; Report is complete when feedback is sent.
TIMELINE = [("Files", "session_created", "files_read"), ("Your guesses", "guesses_opened", "guesses_locked"),
            ("Confirm terms", "terms_opened", "terms_confirmed"), ("Reveal", "reveal_opened", "points_opened"),
            ("Open points", "points_opened", "points_done"), ("Report", "report_reached", "feedback_sent")]
# what counts as one founder action the server can see
FOUNDER_ACTIONS = ("guesses_locked", "term_document_ticks", "term_own_ticks", "term_values_edited",
                   "term_marked_not_in_document", "decisions_conflict", "decisions_clause", "decisions_whatif",
                   "whatif_questions", "whatif_runs", "model_values_chosen")
RUNWAY_INPUTS = ("cash", "monthly_burn")  # the two that move the runway: never guessed when the model has several
REJECTED = ("validation", "bad_file", "file_too_large", "missing_file")


def iso(t: float | None) -> str | None:
    return None if t is None else datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")


def step(opens: str | None = None, rejected: str | None = None):
    """After a successful call: mark the step as opened (first time only) and record which gates are now passed.
    A refused founder input (bad reason, unticked term, bad file) is counted under `rejected`."""
    def deco(fn):
        @wraps(fn)
        def wrapper(self, *a, **k):
            try:
                out = fn(self, *a, **k)
            except ApiError as e:
                if rejected and e.code in REJECTED:
                    self.actions[rejected] += 1
                raise
            if opens and not (isinstance(out, dict) and out.get("status") == "reading"):
                self.mark(opens)
            self.tick()
            return out
        return wrapper
    return deco


# ---------------------------------------------------------------- AI reads run in the background
SKIP_AFTER = 10   # seconds the founder waits before the UI offers "read without AI"
READ_LIMIT_LOCAL = 240  # the same for Ollama on the founder's own machine, which is slower (llm.TIMEOUT)
READ_LIMIT = 45   # seconds the founder waits at most; then unfinished reads fall back to pattern matching
# what the founder waits for -> the reads behind it
WAITS = {"terms": ("term", "safe"), "deck": ("deck",), "plan": ("plan", "goal")}


class Stopped(Exception):
    """Raised inside a worker before its next AI call once nobody wants the answer any more."""


class CallList(list):
    """The worker's own call log. chat_json appends to it before every call, so this is where a stop takes effect:
    a stopped read sends no more text out and uses no more free quota."""
    stopped = False

    def append(self, item):
        if self.stopped:
            raise Stopped
        super().append(item)


class Read:
    """One document (or what-if question) read by AI in a daemon thread. The worker touches only this object, never the
    session, so a read the session has dropped cannot change anything."""

    def __init__(self, what: str, fn, **kwargs):
        self.what, self.out, self.error, self.cut = what, None, None, ""
        self.calls, self.warnings, self.done = CallList(), kwargs.get("warnings", []), threading.Event()
        threading.Thread(target=self._work, args=(fn, kwargs), daemon=True).start()

    def _work(self, fn, kwargs):
        try:
            self.out = fn(call_log=self.calls, **kwargs)
        except Stopped:
            pass
        except Exception as e:  # noqa: BLE001 - settled as a fallback to pattern matching
            logging.exception("AI reading of the %s failed", self.what)
            self.error = e
        finally:
            self.done.set()

    def stop(self, why: str = "stopped"):
        self.cut, self.calls.stopped = why, True

    def call_log(self) -> list:
        return [replace(c, error="no answer before Round Check stopped waiting") if self.cut and not c.ok and not c.error
                else c for c in list(self.calls)]


# ---------------------------------------------------------------- one founder's session
class Session:
    def __init__(self):
        self.id = str(uuid.uuid4())
        self.lock = threading.Lock()
        self.touched = time.time()
        self.keys: dict[str, str] = {}
        self.mode = "hosted" if self.hosted_providers() else "no_llm"  # no key anywhere: start in No-LLM mode
        self.log = S.new_log()
        self.docs = self.terms = self.safe_doc_terms = self.confirmed = self.safe_doc_confirmed = None
        self.result = self.reveal_view = self.conflicts = self.clauses = None
        self.unchecked: list[str] = []
        self.notices: list[str] = []
        self.safe_caps: dict[str, float] = {}
        self.calls: list = []
        self.claims: list | None = None
        self.reads: dict[str, Read] = {}  # started, not yet taken over into the session
        self.waits: dict[str, float] = {}  # when the founder started waiting for a group in WAITS
        self.clause_cost20: dict[str, float | None] = {}
        self.wi_plan = self.wi_rows = self.wi_goal = None
        self.wi_id, self.wi_question = 0, ""
        self.events: dict[str, float] = {"session_created": time.time()}
        self.actions: Counter = Counter()
        self.feedback: dict | None = None
        self.currency = ""  # of the confirmed terms; "" = the documents do not say
        # kept for web/backend/saved.py: what the founder sent, so a saved file can be replayed
        self.confirm_input: dict | None = None
        self.confirmed_at: str | None = None
        self.reveals: list[tuple] = []  # (decisions made before it, time, what the founder sent) of each reveal
        self.facts_read: list | None = None  # the model as read, before the founder picked another cell
        self.wi_runs: list[tuple] = []  # (decisions made before it, question, plan) of each what-if run
        self.resumed: str | None = None  # when the file this session continues from was saved

    # ---------------------------------------------------------------- measurement
    def mark(self, event: str):
        self.events.setdefault(event, time.time())  # first time only: re-opening a step keeps the first timestamp

    def tick(self):
        for event, done in (("files_read", self.docs), ("guesses_locked", self.log.get("guesses")),
                            ("terms_confirmed", self.confirmed), ("reveal_done", self.result), ("points_done", self.all_decided())):
            if done:
                self.mark(event)

    def measured(self) -> dict:
        ev, steps, prev = {} if self.resumed else self.events, [], None  # a replay's times are not the founder's
        for name, opened, completed in TIMELINE:
            a, b = ev.get(opened, prev), ev.get(completed)
            steps.append({"step": name, "opened_at": iso(a), "completed_at": iso(b),
                          "minutes": round((b - a) / 60, 2) if a is not None and b is not None else None})
            prev = b if b is not None else prev
        start, end = ev.get("files_read"), ev.get("report_reached")
        acts = {k: self.actions[k] for k in sorted(self.actions)}
        return {"clock": "server time, UTC", "started_at": iso(start), "report_reached_at": iso(end),
                "founder_minutes": round((end - start) / 60, 2) if start and end else None,
                "steps": steps, "actions": acts, "founder_actions": sum(self.actions[k] for k in FOUNDER_ACTIONS),
                "mode": self.effective_mode(), "source": self.docs and self.docs["source"],
                "ai_calls": len(self.calls), "resumed": bool(self.resumed),
                "note": "Continued from a saved file, so this is not a timed run. The actions include the ones "
                        "replayed from the file." if self.resumed else
                        "founder_minutes runs from the files being read to the report first opening. It includes "
                        "reading, thinking and any AI wait; it is measured by the server, not self-reported."}

    @step(opens="feedback_sent")
    def set_feedback(self, fb: dict) -> dict:
        self.require(6)
        self.feedback = {**fb, "submitted_at": S.now_iso()}
        return self.feedback

    # ---------------------------------------------------------------- settings
    def note(self, msg: str):
        if msg not in self.notices:
            self.notices.append(msg)

    def hosted_providers(self) -> list[str]:
        return list(dict.fromkeys(n for n, _, _, env in llm.PROVIDERS if env and llm._key(n, env, self.keys)))

    def effective_mode(self) -> str:
        if self.mode == "local" and not ollama_running():  # local is a privacy choice: never fall back to hosted
            self.mode = "no_llm"
            self.note("Ollama stopped running on this computer, so AI is now off. Pattern matching reads the rest, and "
                      "no text goes to an AI service. To use AI again, choose it in Settings.")
        return self.mode

    def llm_kwargs(self) -> dict:
        hosted = self.effective_mode() == "hosted"  # keys leave only in hosted mode, even if the mode just changed
        return {"api_keys": dict(self.keys) if hosted else {}, "local_only": not hosted}

    def use_llm(self) -> bool:
        return self.effective_mode() != "no_llm"

    def reading_mode(self) -> str:
        mode = self.effective_mode()
        if mode == "no_llm":
            return "No-LLM mode: documents are read by pattern matching on this server; no text goes to an AI model."
        if mode == "local":
            return "Local only: documents are read by Ollama on this computer; no text leaves it."
        hosted = self.hosted_providers()
        if hosted:
            return f"Free AI models ({', '.join(hosted)}) read the documents; pattern matching is the fallback."
        return "No AI key is set up, so documents will be read by pattern matching only (the same as No-LLM mode)."

    def settings(self) -> dict:
        mode = self.effective_mode()
        present = {p: bool(llm._key(p, env, self.keys)) for p, env in
                   (("groq", "GROQ_API_KEY"), ("gemini", "GEMINI_API_KEY"), ("openrouter", "OPENROUTER_API_KEY"))}
        return {"mode": mode, "ollama_available": ollama_running(), "keys_present": present,
                "hosted_providers": self.hosted_providers(), "reading_mode": self.reading_mode()}

    def update_settings(self, mode: str | None, keys: dict | None) -> dict:
        before = (self.effective_mode(), dict(self.keys))
        for p, v in (keys or {}).items():
            if v is None:
                continue
            if v.strip():
                self.keys[p] = v.strip()
            else:
                self.keys.pop(p, None)
        if mode == "local" and not ollama_running():
            raise ApiError(422, "mode_unavailable", "Ollama is not running on this computer, so local-only mode is off.",
                           "Start Ollama and try again, or use No-LLM mode.")
        if mode:
            self.mode = mode
        if (self.effective_mode(), self.keys) != before:  # what is being read used the old setting: drop it, start again
            plan = self.reads.get("plan")
            self.stop_reads()
            if plan:
                self.reads["plan"] = plan  # already asked: answered by pattern matching
            self.start_reads()
        return self.settings()

    # ---------------------------------------------------------------- shell
    def gate(self, step: int) -> str | None:
        return {
            0: None if self.docs else "Load the sample or read your files first.",
            1: None if self.log.get("guesses") else "Lock your guesses first.",
            2: None if self.confirmed else "Confirm the terms first.",
            3: None if self.result else "The maths has to run first.",
        }.get(step)  # once the maths has run, conflicts, clauses, what-if and the report are all open

    def unlocked_step(self) -> int:
        return next((i for i in range(6) if self.gate(i)), 6)

    def require(self, step: int):
        at = self.unlocked_step()
        if at < step:
            raise ApiError(409, "step_locked", self.gate(at), f"Finish the {STEPS[at].lower()} step first.",
                           unlocked_step=at)

    def snapshot(self) -> dict:
        at = self.unlocked_step()
        calls = self.calls
        return {"session_id": self.id, "unlocked_step": at, "blocked_reason": self.gate(at) if at < 6 else None,
                "steps": STEPS, "files": self.files_summary(), "settings": self.settings(),
                "notices": list(self.notices),
                "ai_usage": {"calls": len(calls),
                             "tokens": sum(c.prompt_tokens + c.completion_tokens for c in calls),
                             "providers": sorted({c.provider for c in calls if c.ok}) or ["none"], "cost_eur": 0},
                "disclaimer": FOOTER}

    # ---------------------------------------------------------------- extraction with fallback
    def start_reads(self):
        """Read every document not taken over yet, all at once, while the founder does something else."""
        if not self.docs or not self.use_llm():
            return
        d, kw = self.docs, self.llm_kwargs()
        if d["source"] == "sample company" and not kw["local_only"] and not self.resumed:  # a file only claims to be it
            kw["use_cache"] = True  # made-up, never changes: one AI answer serves every visitor and spares the free
            # quota (one sample run uses about a minute of Groq's). Uploaded documents are never cached.
        todo = {"term": ("term sheet", extract.extract_terms, d["term_pages"], self.terms),
                "safe": ("existing SAFE", extract.extract_terms, d["safe_pages"], self.terms),
                "deck": ("deck", extract.extract_claims, d["deck_pages"], self.claims)}
        for kind, (what, fn, pages, have) in todo.items():
            if pages and have is None:
                self.reads[kind] = Read(what, fn, pages=pages, use_llm=True, warnings=[], **kw)

    def stop_reads(self):
        for r in self.reads.values():
            r.stop()
        self.reads, self.waits = {}, {}

    def reading(self, group: str) -> dict | None:
        """What is still being read and for how long the founder has waited; None once there is nothing to wait for.
        The limit needs no timer: the waiting page polls, and the first poll past the limit ends the wait."""
        pending = [r for k in WAITS[group] if (r := self.reads.get(k)) and not r.cut and not r.done.is_set()]
        if not pending:
            return None
        waited = time.monotonic() - self.waits.setdefault(group, time.monotonic())
        limit = READ_LIMIT_LOCAL if self.mode == "local" else READ_LIMIT
        if waited >= limit:
            self.cut(group, f"took longer than {limit} seconds")
            return None
        return {"status": "reading", "what": [r.what for r in pending], "elapsed_seconds": int(waited),
                "can_skip": waited >= SKIP_AFTER, "limit_seconds": limit}

    def cut(self, group: str, why: str):
        """Stop waiting: finished reads are kept, unfinished ones fall back to pattern matching."""
        for k in WAITS[group]:
            if (r := self.reads.get(k)) and not r.done.is_set():
                r.stop(why)

    def read_without_ai(self, group: str):
        self.require(2 if group == "terms" else 4)
        self.cut(group, "was skipped, as you asked")

    def still_reading(self, group: str):
        if self.reading(group):
            raise ApiError(409, "still_reading", "Your documents are still being read.",
                           "Wait a moment, or choose to read without AI.")

    def take(self, kind: str, without_ai):
        """The result of a finished or stopped read, with its calls and notices; without_ai() when AI gave none."""
        r = self.reads.pop(kind, None)
        if r is None:  # No-LLM mode
            return without_ai()
        what, new = r.what, r.call_log()
        self.calls += new
        if r.cut or r.error:
            if r.error and not r.cut:
                self.note(f"AI reading of the {what} failed ({type(r.error).__name__}); Round Check switched to pattern "
                          "matching. Check each value against its quote.")
            else:
                self.note(f"AI reading of the {what} {r.cut}, so Round Check used pattern matching only. "
                          "Check each value against its quote.")
            return without_ai()
        for w in r.warnings:
            if "no LLM answered" not in w:
                self.note(f"Reading the {what}: {w.split(': ', 1)[-1]}")
        for c in [c for c in new if not c.ok and (getattr(c, "note", "") or c.error)]:
            err = getattr(c, "note", "") or c.error
            why = ("rate-limited (429)" if "429" in err else "not reachable" if "connect" in err.lower()
                   else f"failed ({err[:60]})")
            then = "used the next provider" if any(x.ok for x in new) else "used pattern matching"
            self.note(f"Reading the {what}: {c.provider} {why}; {then}.")
        if not any(c.ok for c in new):
            last = new[-1] if new else None
            why = ("no AI provider is set up" if last is None
                   else "Ollama is not running on this computer" if last.provider == "ollama"
                   and "connect" in last.error.lower() else f"{last.provider} returned an error")
            self.note(f"AI reading of the {what} was not available ({why}), so Round Check used pattern matching "
                      "only. Check each value against its quote. To use AI, add a free key or start Ollama.")
        return r.out

    def without_ai(self, fn, pages: list[str], what: str):
        warnings = []
        out = fn(pages, use_llm=False, warnings=warnings)
        for w in warnings:
            self.note(f"Reading the {what}: {w.split(': ', 1)[-1]}")
        return out

    # ---------------------------------------------------------------- step 0: files
    def files_summary(self) -> dict | None:
        d = self.docs
        if not d:
            return None
        return {"source": d["source"], "files": d["files"], "term_pages": len(d["term_pages"]),
                "safe_pages": len(d["safe_pages"]), "model_metrics": len(d["facts"]),
                "deck_pages": len(d["deck_pages"]), "cap_holders": len(d["cap"])}

    def load_sample(self) -> dict:
        names = {"term": "term_sheet.pdf", "safe": "safe.pdf", "model": "model.xlsx", "deck": "deck.pdf",
                 "cap": "cap_table.csv"}
        missing = [n for n in names.values() if not (SAMPLE / n).exists()]
        if missing:
            raise ApiError(400, "bad_file", f"Sample files are missing ({', '.join(missing)}).",
                           "Run `python sample/make_sample.py` once, then try again.")
        return self.read_docs({k: (n, (SAMPLE / n).read_bytes()) for k, n in names.items()}, "sample company")

    @step(rejected="uploads_rejected")
    def read_docs(self, files: dict, source: str) -> dict:
        """files: kind -> (filename, bytes) or None. Parses in memory; the bytes are not kept."""
        if self.docs:
            raise ApiError(409, "already_locked", "Files were already read for this session.",
                           "Start over to use different files.")
        need = [FILE_LABELS[k] for k in ("term", "model", "cap") if not files.get(k)]
        if need:
            raise ApiError(400, "missing_file", "Still needed before Round Check can read your files: "
                           + ", ".join(need) + ".", "The existing SAFE and the deck are optional.", missing=need)
        for kind, v in files.items():
            if not v:
                continue
            name, data = v
            if not name.lower().endswith(FILE_TYPES[kind]):
                raise ApiError(400, "bad_file", f"{name} is not a {' or '.join(e.lstrip('.').upper() for e in FILE_TYPES[kind])} "
                               f"file, which the {FILE_LABELS[kind].lower()} needs.", UPLOAD_FIX, file=name)
            if not data:
                raise ApiError(400, "bad_file", f"{name} is empty (0 bytes).", UPLOAD_FIX, file=name)
            if len(data) > MAX_MB * 1024 * 1024:
                raise ApiError(400, "file_too_large", f"{name} is {len(data) / 1024 / 1024:.0f} MB; the limit is "
                               f"{MAX_MB} MB per file.", "Save a smaller copy (for example without embedded images) "
                               "and upload it again.", file=name, limit_mb=MAX_MB)

        def step(kind, fn):
            name = files[kind][0]
            try:
                return fn(io.BytesIO(files[kind][1]))
            except (ValueError, KeyError) as e:
                raise ApiError(400, "bad_file", f"Could not read {name}: {e}", UPLOAD_FIX, file=name) from None
            except Exception:  # noqa: BLE001
                logging.exception("Could not read %s", name)
                raise ApiError(400, "bad_file", f"Could not read {name}. It may be damaged or password-protected.",
                               f"Open it, save a fresh copy as {Path(name).suffix.upper().lstrip('.')} and upload it "
                               "again. Or try the sample company first.", file=name) from None

        def doc_pages(kind):
            return step(kind, parse.docx_pages if files[kind][0].lower().endswith(".docx") else parse.pdf_pages)

        docs = {"source": source, "files": {k: v[0] for k, v in files.items() if v}}
        docs["term_pages"] = doc_pages("term")
        docs["safe_pages"] = doc_pages("safe") if files.get("safe") else []
        docs["facts"] = step("model", parse.read_model)
        docs["deck_pages"] = step("deck", parse.pdf_pages) if files.get("deck") else []
        docs["cap"], docs["safe_terms"] = step(
            "cap", lambda b: S.parse_cap_table(b.read().decode("utf-8-sig", errors="replace")))
        if not any(h.cls == "common" for h in docs["cap"]):
            raise ApiError(400, "bad_file", "The cap table needs at least one holder with cls 'common' (for example "
                           "Founder A).", "Download the cap-table template to see the layout.")
        if not sum(h.shares for h in docs["cap"]):
            raise ApiError(400, "bad_file", "The cap table has no shares: every row has 0 in the shares column.",
                           "Fill in the shares each holder owns today and upload it again.")
        if not docs["facts"]:
            self.note("No cash, burn or other metrics were found in the model: Round Check looks for labels such as "
                      "'Cash' or 'Monthly burn' with a number to their right. You can type cash and burn on the "
                      "Reveal step instead, and the deck-vs-model check will have less to compare.")
        self.docs = docs
        self.log = {**self.log, "files": docs["files"], "cap_table": [asdict(h) for h in docs["cap"]]}
        self.start_reads()  # overlaps with the guesses step; nothing of it is shown before the guesses are locked
        return self.files_summary()

    # ---------------------------------------------------------------- step 1: guesses
    @step(opens="guesses_opened")
    def guesses_view(self) -> dict:
        self.require(1)
        cap = self.docs["cap"]
        total = sum(h.shares for h in cap)
        commons = list(dict.fromkeys(h.name for h in cap if h.cls == "common"))
        holders = [{"name": n, "ownership_pct": sum(h.shares for h in cap if h.name == n) / total * 100}
                   for n in commons]
        return {"locked": self.locked_guesses(), "holders": holders,
                "default_holder": "Founder A" if "Founder A" in commons else commons[0],
                "example_values": dict(zip(("dilution_pts", "payout_20m", "runway_months"), EXAMPLE_GUESSES))}

    def locked_guesses(self) -> dict | None:
        g = self.log.get("guesses")
        return g and {**g, "example_note": EXAMPLE_NOTE if g.get("example_values") else None}

    @step(rejected="guesses_rejected")
    def lock_guesses(self, holder: str, dil: float, pay: float, run: float, would_sign: str | None = None) -> dict:
        self.require(1)
        if self.log.get("guesses"):
            raise ApiError(409, "already_locked", "Your guesses are already locked and can no longer change.")
        if holder not in {h.name for h in self.docs["cap"] if h.cls == "common"}:
            raise bad(f"{holder} is not a common holder in your cap table.")
        try:
            g = S.lock_guesses(holder, dil, pay, run, example_values=(dil, pay, run) == EXAMPLE_GUESSES,
                               would_sign=would_sign)
        except ValueError as e:
            raise bad(str(e)) from None
        self.log = {**self.log, "guesses": g}
        self.actions["guesses_locked"] += 1
        return self.locked_guesses()

    # ---------------------------------------------------------------- step 2: terms
    def read_terms(self, kind, pages, what, keys) -> list[Term]:
        found = {t.key: t for t in self.take(kind, lambda: self.without_ai(extract.extract_terms, pages, what))}
        return [found.get(k) or Term(k, None, status="not_found", source="regex") for k in keys]

    def take_terms(self):
        if self.docs["safe_pages"]:
            self.safe_doc_terms = self.read_terms("safe", self.docs["safe_pages"], "existing SAFE", SAFE_KEYS)
        self.terms = self.read_terms("term", self.docs["term_pages"], "term sheet", TERM_KEYS)
        if senior := extract.seniority_term(self.docs["term_pages"]):  # shown only when the document says so
            self.terms.append(senior)

    def missing_terms(self, terms: list[Term]) -> list[str]:
        inst = next((t.value for t in terms if t.key == "instrument"), None)
        try:
            return list(extract.expected_missing(terms, inst))
        except Exception:  # noqa: BLE001 - advisory: fall back to the maths' own needs
            logging.exception("expected_missing failed")
            need = NEEDED["safe" if str(inst or "").startswith("safe") else "priced"]
            return [t.key for t in terms if t.status == "not_found" and t.key in need]

    def doc_list(self) -> list[tuple[str, str, list[Term]]]:
        f = self.docs["files"]
        out = [("term", f["term"], self.terms)]
        if self.docs["safe_pages"]:
            out.append(("safe", f["safe"], self.safe_doc_terms))
        return out

    def page(self, doc: str, number: int) -> dict:
        """The text the quotes were checked against, so the founder can read around a quote."""
        self.require(2)
        pages = self.docs[f"{doc}_pages"]
        if not 1 <= number <= len(pages):
            raise ApiError(404, "page_not_found", "That page is not in this document.", "Go back and pick another quote.")
        return {"filename": self.docs["files"].get(doc, ""), "page": number, "pages": len(pages),
                "text": pages[number - 1]}

    @step(opens="terms_opened")
    def terms_view(self) -> dict:
        self.require(2)
        self.mark("terms_opened")  # also while reading: the wait is part of this step
        if self.terms is None:
            if wait := self.reading("terms"):
                return wait
            self.take_terms()
        docs = []
        for kind, name, terms in self.doc_list():
            groups, money = [], self.money_keys(kind, {t.key: t.value for t in terms})
            for gname, keys in TERM_GROUPS.items():
                cards = [{"key": t.key, "label": TERM_LABELS.get(t.key, t.key), "input": input_kind(t.key),
                          "options": [{"value": v, "label": lb} for v, lb in CHOICE_OPTS[t.key].items()]
                          if t.key in CHOICE_OPTS else None,
                          "value": t.value, "quote": t.quote or "", "page": t.page, "status": t.status,
                          "source": t.source, "source_label": SOURCE_LABELS.get(t.source, t.source),
                          "document_tick_ok": clean(t), "moves_numbers": t.key in money,
                          "safe_only": t.key in SAFE_ONLY, "note": t.note, "glossary": GLOSSARY.get(t.key)}
                         for t in terms if t.key in keys]
                if cards:
                    groups.append({"name": gname, "terms": cards})
            title = f"From the {'term sheet' if kind == 'term' else 'existing SAFE'} ({name})"
            docs.append({"doc": kind, "filename": name, "title": title, "groups": groups})
        missing = [k for _, _, ts in self.doc_list() for k in self.missing_terms(ts)]
        rows = None
        if self.confirmed:
            rows = self.term_rows()
        return {"status": "ready", "confirmed": bool(self.confirmed), "missing": list(dict.fromkeys(TERM_LABELS.get(k, k) for k in missing)),
                "documents": docs, "confirmed_terms": rows}

    def term_rows(self) -> list[dict]:
        return [{k: t[k] for k in ("document", "key", "label", "value", "status", "page", "checked_by")}
                for t in self.log["terms"]]

    def money_keys(self, kind: str, v: dict) -> set[str]:
        """Terms of this document that the maths or a clause cost line reads, given its values."""
        if kind == "safe":  # its instrument is only read for a SAFE holder whose cap the cap table does not give
            unknown = any(h.cls == "safe" and h.shares <= 0 and h.name not in self.docs["safe_terms"]
                          for h in self.docs["cap"])
            return {"valuation_cap", "discount"} | ({"instrument"} if unknown else set())
        keys = set(MONEY_KEYS["safe" if instrument_of(v).startswith("safe") else "priced"])
        if not v.get("instrument"):
            keys |= {"valuation_cap", "pre_money_valuation"}  # they decide which instrument is calculated
        if "senior_to_existing" in v and "pre_money_valuation" in keys and any(
                h.cls in ("safe", "preferred") for h in self.docs["cap"]):  # otherwise nobody to be paid before
            keys.add("senior_to_existing")
        if v.get("participating") and "participating" in keys:
            keys.add("participation_cap_multiple")
        return keys

    def confirmed_docs(self) -> list[tuple[str, list[Term]]]:
        f = self.docs["files"]
        return [(f["term"], self.confirmed)] + ([(f["safe"], self.safe_doc_confirmed)] if self.safe_doc_confirmed else [])

    def _review(self, kind: str, terms: list[Term], sub: dict):
        """Check one document's submitted ticks: (values {key: (value, absent)}, checked_by {key: how}, unchecked labels)."""
        given, own = sub.get("values") or {}, set(sub.get("own_ticks") or [])
        values, by, unchecked = {}, {}, []
        for t in terms:
            inp = given.get(t.key)
            val = coerce_input(t.key, inp["value"]) if inp is not None else t.value
            found = t.status != "not_found" and bool(t.quote)
            values[t.key] = (val, bool(inp and inp.get("not_in_document")) and not found)
        v = {k: x[0] for k, x in values.items()}
        money = self.money_keys(kind, v)
        for t in terms:
            val, absent = values[t.key]
            found, same = t.status != "not_found" and bool(t.quote), _same(val, t.value)
            if t.key in SAFE_ONLY and not found and v.get("instrument") == "priced":
                values[t.key] = (None, True)  # a SAFE-only term a priced document does not state
                by[t.key] = "n/a for a priced round"
            elif t.key in own and (val is not None or absent):
                by[t.key] = "own tick"
            elif clean(t) and same and sub.get("document_tick"):
                by[t.key] = "document tick"
            elif t.key in money or (clean(t) and same):
                unchecked.append(TERM_LABELS.get(t.key, t.key))
            else:  # moves no number: never blocks, but the report says nobody checked it
                by[t.key] = S.NOT_CHECKED if same else "typed by the founder"
        return values, by, unchecked

    @step(rejected="term_confirm_rejected")
    def confirm_terms(self, documents: dict) -> dict:
        self.require(2)
        if self.terms is None:
            self.still_reading("terms")
            self.terms_view()
        if self.confirmed:
            raise ApiError(409, "already_locked", "Terms are already confirmed.", "Re-open them to change a value.")
        reviews, unchecked = {}, []
        for kind, name, terms in self.doc_list():
            reviews[kind] = self._review(kind, terms, documents.get(kind) or {})
            unchecked += [f"{lb} ({name})" for lb in reviews[kind][2]]
        if unchecked:
            total = sum(len(ts) for _, _, ts in self.doc_list())
            raise bad(f"{total - len(unchecked)} of {total} terms reviewed: tick each document's values, and each "
                      "uncertain term that changes the numbers.", unchecked=unchecked)

        self.check_currencies({kind: (name, terms, reviews[kind][0]) for kind, name, terms in self.doc_list()})

        def confirm(terms, values, by):
            out = []
            for t in terms:
                val, absent = values[t.key]
                if by[t.key] == S.NOT_CHECKED:
                    out.append(replace(t))  # keeps found / not_found: nobody confirmed it
                elif absent:
                    out.append(replace(t, value=None, status="not_found", source="founder"))
                elif _same(val, t.value):
                    out.append(replace(t, status="confirmed"))
                else:
                    out.append(replace(t, value=val, status="edited", source="founder", unit="", note=""))
            return out

        self.confirmed = confirm(self.terms, *reviews["term"][:2])
        self.safe_doc_confirmed = confirm(self.safe_doc_terms, *reviews["safe"][:2]) if "safe" in reviews else None
        at, files, ticked = S.now_iso(), self.docs["files"], []
        self.confirm_input, self.confirmed_at = documents, at
        for kind, (values, by, _) in reviews.items():
            keys = [k for k, how in by.items() if how == "document tick"]
            if keys:
                ticked.append({"document": files[kind], "terms": keys, "at": at})
            self.actions["term_own_ticks"] += sum(how == "own tick" for how in by.values())
            self.actions["term_marked_not_in_document"] += sum(values[k][1] for k, how in by.items() if how == "own tick")
        self.actions["term_document_ticks"] += len(ticked)
        self.actions["term_values_edited"] += sum(t.status == "edited" for _, ts in self.confirmed_docs() for t in ts)
        self.log = {**self.log, "document_ticks": ticked,
                    "terms": [{**asdict(t), "label": TERM_LABELS.get(t.key, t.key), "document": name,
                               "confirmed_at": None if by[t.key] == S.NOT_CHECKED else at, "checked_by": by[t.key]}
                              for (name, ts), (_, by, _) in zip(self.confirmed_docs(), reviews.values()) for t in ts]}
        return self.terms_view()

    def check_currencies(self, docs: dict):
        """Refuse to add euros to dollars. A value the founder typed is taken as being in the currency of the others."""
        seen = {}
        for kind, (name, terms, values) in docs.items():
            used = self.money_keys(kind, {k: x[0] for k, x in values.items()})
            for t in terms:
                if t.key in extract.MONEY_TERMS and t.key in used and t.unit and _same(values[t.key][0], t.value):
                    seen.setdefault(t.unit, []).append(f"{TERM_LABELS[t.key].split(' (')[0]} ({name})")
        if len(seen) > 1:
            raise bad("These amounts are in different currencies, so they cannot go into one calculation: "
                      + "; ".join(f"{cur}: {', '.join(what)}" for cur, what in seen.items()) + ".",
                      "Change the values of one currency to the other, using the exchange rate in your deal.")
        self.currency = next(iter(seen), "")
        if self.currency not in ("", "EUR"):
            self.note(f"Your documents are in {self.currency}. Round Check writes every amount with a € sign: read it as "
                      f"{self.currency}. Nothing is converted.")

    def reopen_terms(self) -> dict:
        self.require(2)
        self.actions["terms_reopened"] += 1
        self.confirmed = self.safe_doc_confirmed = self.result = self.reveal_view = None
        self.conflicts = self.clauses = self.wi_plan = self.wi_rows = self.wi_goal = None
        for kind in WAITS["plan"]:  # asked about the old terms
            if old := self.reads.pop(kind, None):
                old.stop()
        self.unchecked, self.clause_cost20, self.wi_runs = [], {}, []
        self.reveals, self.facts_read = [], None  # a picked cell stays picked
        self.log = {**self.log, "terms": [], "maths": None, "decisions": []}
        return self.terms_view()

    # ---------------------------------------------------------------- step 3: maths
    def compute(self, over: dict | None = None, safe_over: dict | None = None, drop_safes: bool = False) -> dict:
        t = {**{x.key: x.value for x in self.confirmed}, **(over or {})}
        cap, assumptions = list(self.docs["cap"]), []
        amount = _num(t.get("investment_amount"))
        inst = instrument_of(t)
        if not t.get("instrument"):
            assumptions.append(f"No instrument was confirmed; calculated as: {CHOICE_OPTS['instrument'][inst]}.")

        def need(*keys):
            missing = [TERM_LABELS[k] for k in keys if _num(t.get(k)) is None]
            if missing:
                raise needs(f"The maths needs: {', '.join(missing)}.", missing=missing)

        pending = [] if drop_safes else [h for h in cap if h.cls == "safe" and h.shares <= 0]
        base = [h for h in cap if not (h.cls == "safe" and h.shares <= 0)]
        doc = {**{x.key: x.value for x in self.safe_doc_confirmed or []}, **(safe_over or {})}
        earlier = []
        pre_doc = doc.get("instrument") == "safe_pre"
        safe_terms = self.docs["safe_terms"]
        pre_amounts = ([h.invested for h in pending if pre_doc and h.name not in safe_terms]
                       + ([amount] if inst == "safe_pre" and amount else []))
        for h in pending:
            known = safe_terms.get(h.name)
            scap = (known or {}).get("valuation_cap") or _num(doc.get("valuation_cap")) or self.safe_caps.get(h.name)
            if not scap:
                raise ApiError(422, "needs_input", f"{h.name} holds a SAFE with no shares yet. Enter its valuation cap "
                               "so it can be converted in this round.", "Type the cap from that SAFE document.",
                               safe_cap_holders=[h.name])
            disc = known["discount"] if known else (_num(doc.get("discount")) or 0.0)
            if safe_over and "discount" in safe_over:
                disc = safe_over["discount"]
            if pre_doc and not known:
                scap = maths.effective_post_money_cap(scap, pre_amounts)
                assumptions.append(f"{h.name}'s SAFE is pre-money: approximate. Calculated as post-money with an "
                                   f"effective cap of €{scap:,.0f} (pre-money cap + all pre-money SAFE amounts).")
            earlier.append((h.name, h.invested, scap, disc))
            src = "the cap table" if known else ("the existing SAFE document" if _num(doc.get("valuation_cap"))
                                                 else "the value you typed")
            assumptions.append(f"{h.name}'s SAFE (€{h.invested:,.0f}, cap €{scap:,.0f}"
                               + (f", discount {disc:.0%}" if disc else "") + f", from {src}) converts in this round.")

        if inst.startswith("safe"):
            need("investment_amount", "valuation_cap")
            vcap = float(t["valuation_cap"])
            if inst == "safe_pre":
                vcap = maths.effective_post_money_cap(vcap, pre_amounts)
                assumptions.append(f"Pre-money SAFE: approximate. Calculated as a post-money SAFE with an effective "
                                   f"cap of €{vcap:,.0f} (pre-money cap €{float(t['valuation_cap']):,.0f} + all "
                                   f"pre-money SAFE amounts €{sum(pre_amounts):,.0f}).")
            res = maths.convert_post_money_safes(base, [*earlier, ("New SAFE investor", amount, vcap,
                                                                   _num(t.get("discount")) or 0.0)])
        else:
            need("investment_amount", "pre_money_valuation")
            pre = float(t["pre_money_valuation"])
            pool = _num(t.get("option_pool_post_pct"))
            liq = _num(t.get("liq_pref_multiple"))

            # silent document: the new money is paid together with the most senior earlier investors
            rank = max((h.seniority for h in cap if h.cls in ("safe", "preferred")), default=0.0)
            if t.get("senior_to_existing"):
                rank += 1
                assumptions.append("The new investors are paid before earlier investors, as you confirmed.")
            elif rank:
                assumptions.append("The new investors are paid together with the most senior investors in your cap table. "
                                   "The term sheet does not put them first.")

            def run(round_price):
                conv = maths.convert_post_money_safes(base, earlier, round_price) if earlier else None
                out = maths.priced_round(conv.post if conv else base, pre, amount, pool or 0.0,
                                         1.0 if liq is None else liq, bool(t.get("participating")),
                                         _num(t.get("participation_cap_multiple")), seniority=rank)
                out.notes = (conv.notes if conv else []) + out.notes
                return out

            res = run(None)
            if earlier:
                # The round price depends on how many shares the SAFEs get, and a SAFE converts at the round price
                # when that is below its cap price: repeat until the price settles (YC user guide, Example 1 Q5).
                for _ in range(50):
                    nxt = run(res.price_per_share)
                    done = abs(nxt.price_per_share - res.price_per_share) < 1e-9 * res.price_per_share
                    res = nxt
                    if done:
                        break
            if pool is None:
                assumptions.append("No option-pool target in the document: no pool top-up calculated.")
            if liq is None:
                assumptions.append("No liquidation preference in the document: calculated as 1x non-participating.")
        holder = self.log["guesses"]["holder"]
        table = maths.waterfall_table(res.post, EXITS)
        total = sum(h.shares for h in self.docs["cap"])
        before = {}
        for h in self.docs["cap"]:
            before[h.name] = before.get(h.name, 0.0) + h.shares / total
        return {"instrument": inst, "res": res, "holder": holder, "table": table, "assumptions": assumptions,
                "facts": {f.metric: f for f in self.docs["facts"]}, "amount": amount, "before": before,
                "dilution_pts": maths.dilution(before, res.ownership_after, holder) * 100,
                "payout_20m": next(row for row in table if row["exit"] == 20e6).get(holder, 0.0)}

    def driver_paths(self, r: dict, runway, burn) -> dict:
        no_pref = {"liq_pref_multiple": 0.0, "participating": False, "participation_cap_multiple": None}
        if r["instrument"] == "priced":
            layers = [("the new investor's stake", self.compute({**no_pref, "option_pool_post_pct": 0.0}, drop_safes=True)),
                      ("the earlier SAFE converting", self.compute({**no_pref, "option_pool_post_pct": 0.0})),
                      ("the option-pool top-up", self.compute(no_pref)),
                      ("the liquidation preference and participation", r)]
        else:
            layers = [("the new SAFE", self.compute(drop_safes=True)), ("the earlier SAFE converting", r)]
        own0 = r["before"].get(r["holder"], 0.0)
        out = {"dilution_pts": (0.0, [(n, x["dilution_pts"]) for n, x in layers]),
               "payout_20m": (own0 * 20e6, [(n, x["payout_20m"]) for n, x in layers])}
        if runway is not None:
            out["runway_months"] = (0.0, [("the new money from this round", r["amount"] / burn),
                                          ("the cash already in the bank", runway)])
        return out

    def foreign(self, f) -> bool:
        """Is this cash or burn in another currency than the terms? Then it is asked for, never added up or converted."""
        return f.metric in RUNWAY_INPUTS and bool(self.currency) and f.currency not in ("", "unknown", self.currency)

    def model_values(self) -> list[dict]:
        return [{"metric": f.metric, "value": f.value, "cell": f.cell, "label": f.label, "column": f.column,
                 "currency": f.currency, "chosen_by": "founder",
                 "other_cells": [c["cell"] for c in f.candidates if c["cell"] != f.cell]}
                for f in self.docs["facts"] if f.chosen]

    def choose_model_values(self, typed: dict, cells: dict, at: str):
        """The founder's pick replaces the fact itself, so runway, conflicts and the log all use the same cell."""
        facts, changed = [], []
        for f in self.docs["facts"]:
            cell, value = cells.get(f.metric), typed.get(f.metric)
            new = f
            if f.metric in RUNWAY_INPUTS and (f.candidates or self.foreign(f)):
                if cell:
                    c = next((c for c in f.candidates if c["cell"] == cell), None)
                    if not c:
                        raise bad(f"{cell} is not one of the {METRIC_LABELS[f.metric].lower()} values found in your model.")
                    new = replace(f, chosen=True, **{k: c[k] for k in ("value", "cell", "label", "column", "currency")})
                elif value is not None:
                    new = replace(f, chosen=True, value=float(value), cell="typed by you", column="", currency="unknown")
            facts.append(new)
            if new != f:
                changed.append(METRIC_LABELS[f.metric])
        if not changed:
            return
        self.facts_read = self.facts_read or self.docs["facts"]
        self.docs["facts"], self.conflicts = facts, None
        self.actions["model_values_chosen"] += len(changed)
        stale = (*changed, METRIC_LABELS["runway_months"])  # decided on the number that was just replaced
        self.log = {**self.log, "model_values": self.model_values(), "decisions": [
            {**d, "superseded_at": at} if d["kind"] == "conflict" and d["subject"].startswith(stale)
            and "superseded_at" not in d else d for d in self.log["decisions"]]}

    @step(opens="reveal_opened")
    def reveal(self, safe_caps: dict, cash_typed, burn_typed, cells: dict | None = None) -> dict:
        self.require(3)
        typed = {"cash": cash_typed, "monthly_burn": burn_typed}
        at, made = S.now_iso(), len(self.log["decisions"])
        self.choose_model_values(typed, cells or {}, at)
        self.actions["reveal_runs"] += 1
        self.safe_caps.update({k: float(v) for k, v in (safe_caps or {}).items() if v})
        r = self.compute()
        res, g, f = r["res"], self.log["guesses"], r["facts"]
        other = [m for m in RUNWAY_INPUTS if m in f and not f[m].ambiguous and self.foreign(f[m])]
        cash, burn = ((None if f[m].ambiguous or m in other else f[m].value) if m in f else typed[m] for m in RUNWAY_INPUTS)
        runway = maths.runway_months(cash, r["amount"], burn) if cash is not None and burn else None
        r["runway_months"] = runway
        specs = [("dilution_pts", "Your dilution", "pts", g["dilution_pts"], r["dilution_pts"]),
                 ("payout_20m", "Your payout at a €20M exit", "EUR", g["payout_20m"], r["payout_20m"]),
                 ("runway_months", "Runway after the round", "months", g["runway_months"], runway)]
        try:
            paths = self.driver_paths(r, runway, burn)
        except (ValueError, ApiError):  # attribution is extra: the reveal still shows without it
            logging.exception("Guess-gap attribution failed")
            paths = {}
        gaps, gap_log, gloss = [], [], {}
        for key, label, unit, guess, actual in specs:
            why = S.gap_driver(guess, *paths[key]) if key in paths and actual is not None else None
            rel = off_by(guess, actual)
            gaps.append({"metric": key, "label": label, "unit": unit, "guess": guess, "maths": actual,
                         "gap": None if actual is None else guess - actual, "off_rel": rel, "far_off": far_off(rel),
                         "matches": actual is not None and abs(guess - actual) < 1e-9,
                         "main_driver": why and why["driver"], "driver_share": why["share"] if why else 0.0,
                         "parts": why["parts"] if why else []})
            gap_log.append({"metric": key, "guess": guess, "maths": actual,
                            "gap": None if actual is None else guess - actual,
                            "main_driver": why and why["driver"], "driver_share": why and why["share"],
                            "terms": why and why["parts"]})
            k = next((k for w, k in (("pool", "option_pool_post_pct"), ("preference", "liq_pref_multiple"))
                      if why and why["driver"] and w in why["driver"]), None)
            if k:
                gloss[k] = GLOSSARY[k]
        before = r["before"]
        names = list(dict.fromkeys([*before, *res.ownership_after]))
        doc = (maths.__doc__ or "").split("Modelling choices", 1)
        view = {
            "instrument": r["instrument"], "holder": r["holder"],
            "far_count": sum(x["far_off"] for x in gaps),
            "example_note": EXAMPLE_NOTE if g.get("example_values") else None,
            "gaps": gaps, "assumptions": r["assumptions"],
            "ownership": [{"holder": n, "before_pct": before.get(n, 0) * 100,
                           "after_pct": res.ownership_after.get(n, 0) * 100,
                           "change_pts": (res.ownership_after.get(n, 0) - before.get(n, 0)) * 100} for n in names],
            "waterfall": {"exits": EXITS, "rows": [{"exit": row["exit"],
                                                     "payouts": {k: v for k, v in row.items() if k != "exit"}}
                                                    for row in r["table"]]},
            "runway": {"cash": cash, "monthly_burn": burn, "amount": r["amount"], "months": runway,
                       "new_money_months": r["amount"] / burn if burn and r["amount"] else None,
                       "cells": [f"{METRIC_LABELS[m]}: {f[m].cell}"
                                 + (f" ({f[m].column})" if f[m].column and (f[m].candidates or "÷" in f[m].column) else "")
                                 for m in RUNWAY_INPUTS if m in f and not f[m].ambiguous and m not in other],
                       "missing": [m for m in RUNWAY_INPUTS if m not in f and typed[m] is None],
                       "other_currency": [{"metric": m, "model": f[m].currency, "terms": self.currency} for m in other],
                       "choices": [{"metric": m, "candidates": f[m].candidates,
                                    "chosen_cell": f[m].cell if f[m].chosen else None}
                                   for m in RUNWAY_INPUTS if m in f and f[m].candidates]},
            "price_per_share": res.price_per_share, "new_pool_shares": res.new_pool_shares, "notes": res.notes,
            "modelling_choices": doc[1].split(":", 1)[-1].strip() if len(doc) == 2 else "",
            "glossary": gloss,
        }
        self.result, self.reveal_view = r, view
        sent = {"safe_caps": dict(safe_caps or {}), **typed, **{f"{m}_cell": (cells or {}).get(m) for m in RUNWAY_INPUTS}}
        if not self.reveals or self.reveals[-1][2] != sent:  # opening the page again sends the same
            self.reveals.append((made, at, sent))
        self.clauses = None  # cost lines compare with this result
        self.log = {**self.log, "maths": {
            "instrument": r["instrument"], "holder": r["holder"], "dilution_pts": r["dilution_pts"],
            "payout_20m": r["payout_20m"], "runway_months": runway, "price_per_share": res.price_per_share,
            "new_pool_shares": res.new_pool_shares, "ownership_before": before,
            "ownership_after": res.ownership_after, "waterfall": r["table"], "assumptions": r["assumptions"],
            "notes": res.notes}, "guess_gaps": gap_log}
        return view

    # ---------------------------------------------------------------- decisions
    def decision_for(self, kind: str, subject: str) -> dict | None:
        return next((d for d in S.current(self.log) if d["kind"] == kind and d["subject"] == subject), None)

    @staticmethod
    def choices(kind: str) -> list[dict]:
        return [{"value": k, "label": v, "reason_required": (kind, k) in S.REASON_REQUIRED,
                 "cell_required": k == "deck_right"} for k, v in S.CHOICES[kind].items()]

    def decide(self, kind: str, subjects: list[str], items: list, subject: str, choice: str, reason: str,
               extra) -> dict:
        if subject not in subjects:
            raise bad(f"There is no item called {subject!r} to decide here.", subjects=subjects)
        try:
            self.log = S.add_decision(self.log, kind, subject, choice or "", reason, extra(items[subjects.index(subject)]))
        except ValueError as e:
            self.actions["decisions_rejected"] += 1
            raise bad(str(e)) from None
        self.actions[f"decisions_{kind}"] += 1
        return self.log["decisions"][-1]

    # ---------------------------------------------------------------- step 4: conflicts
    def ensure_conflicts(self):
        if self.conflicts is not None:
            return
        if not self.docs["deck_pages"]:
            self.conflicts = []
            return
        if self.claims is None:
            self.still_reading("deck")
            self.claims = self.take("deck", lambda: self.without_ai(extract.extract_claims, self.docs["deck_pages"], "deck"))
        claims = self.claims
        facts = [f for f in self.docs["facts"] if not (f.metric in RUNWAY_INPUTS and (f.ambiguous or self.foreign(f)))]  # not compared yet
        self.conflicts = reconcile.reconcile(claims, facts, self.confirmed)
        self.unchecked = reconcile.unchecked(claims, facts, self.confirmed)
        self.log = {**self.log, "not_checked": self.unchecked}

    def conflict_subjects(self) -> list[str]:
        return subjects_for([METRIC_LABELS.get(c.metric, c.metric) for c in self.conflicts])

    def all_decided(self) -> bool:
        return (self.conflicts is not None and self.clauses is not None
                and len(S.decided(self.log, "conflict")) >= len(self.conflicts)
                and len(S.decided(self.log, "clause")) >= len(self.differing()))

    @step(opens="points_opened")
    def conflicts_view(self) -> dict:
        self.require(4)
        return self.conflicts_data()

    def conflicts_data(self) -> dict:
        self.ensure_conflicts()
        subs = self.conflict_subjects()
        items = [{"subject": s, "metric": c.metric, "label": METRIC_LABELS.get(c.metric, c.metric),
                  "severity": c.severity, "severity_label": SEVERITY.get(c.severity, "small gap"),
                  "deck_value": c.deck_value, "deck_quote": c.deck_quote or "", "deck_page": c.deck_page,
                  "model_value": c.model_value, "model_cell": c.model_cell or "", "explanation": c.explanation,
                  "context": c.context or "", "basis_differs": bool(c.basis_differs),
                  "decision": self.decision_for("conflict", s)} for s, c in zip(subs, self.conflicts)]
        return {"deck_uploaded": bool(self.docs["deck_pages"]),
                "not_checked": [METRIC_LABELS.get(m, m) for m in self.unchecked],
                "choices": self.choices("conflict"), "items": items,
                "decided": sum(i["decision"] is not None for i in items), "total": len(items)}

    @step()
    def decide_conflict(self, subject, choice, reason, cell) -> dict:
        self.require(4)
        self.ensure_conflicts()
        return self.decide("conflict", self.conflict_subjects(), self.conflicts, subject, choice, reason,
                           lambda c: {"deck_quote": c.deck_quote, "deck_page": c.deck_page, "model_cell": c.model_cell,
                                      "deck_value": c.deck_value, "model_value": c.model_value, "context": c.context,
                                      **({"model_cell_to_fix": cell.strip()} if cell else {})})

    # ---------------------------------------------------------------- step 5: clauses
    def clause_cost(self, c) -> str:
        swap = CL.standard_swap(c.clause)
        r0 = self.result
        if not (c.differs and swap and r0):
            return ""
        over, label = swap
        holder, scenario = r0["holder"], ""
        try:
            if "anti_dilution" in over:  # only visible in a down round: model one next to the other
                if r0["instrument"] != "priced":
                    return ""
                res = r0["res"]
                kw = {"conversion_price": res.price_per_share, "new_amount": r0["amount"]}
                a = maths.down_round(res.post, "Investor 1", method="full_ratchet", **kw)
                b = maths.down_round(res.post, "Investor 1", method="broad_weighted", **kw)
                t0, t1, own0, own1 = (maths.waterfall_table(a.post, EXITS), maths.waterfall_table(b.post, EXITS),
                                      a.ownership_after, b.ownership_after)
                scenario = (f" (scenario: a next round at half this round's price raising another "
                            f"EUR {r0['amount']:,.0f})")
            else:
                r1 = self.compute(None, over) if c.clause.endswith("(existing SAFE)") else self.compute(over)
                t0, t1, own0, own1 = r0["table"], r1["table"], r0["res"].ownership_after, r1["res"].ownership_after
        except (ValueError, ApiError):
            logging.exception("Clause cost for %s could not be computed", c.clause)
            return ""
        deltas = [(x["exit"], y.get(holder, 0.0) - x.get(holder, 0.0)) for x, y in zip(t0, t1)]
        if not scenario:  # the down-round scenario is not this round: kept out of the report's 20M total
            self.clause_cost20[c.clause] = dict(deltas).get(20e6)
        return CL.cost_line(label, holder, deltas, (own1.get(holder, 0.0) - own0.get(holder, 0.0)) * 100, scenario)

    def ensure_clauses(self):
        if self.clauses is None:
            self.clause_cost20 = {}
            self.clauses = [replace(c, cost=self.clause_cost(c)) for c in
                            CL.compare(self.confirmed) + [replace(c, clause=f"{c.clause} (existing SAFE)")
                                                          for c in CL.compare(self.safe_doc_confirmed or [])]]

    def differing(self) -> list:
        return [c for c in self.clauses if c.differs]

    @step(opens="points_opened")
    def clauses_view(self) -> dict:
        self.require(5)
        return self.clauses_data()

    def clauses_data(self) -> dict:
        self.ensure_clauses()
        diff = self.differing()
        subs = subjects_for([c.clause for c in diff])
        gl = lambda c: GLOSSARY.get(CLAUSE_KEYS.get(c.clause.replace(" (existing SAFE)", "")))  # noqa: E731
        items = [{"subject": s, "clause": c.clause, "standard": c.standard, "standard_source": c.standard_source,
                  "found_quote": c.found_quote or "", "page": c.page, "what_changes": c.what_changes,
                  "cost": c.cost, "cost_20m": self.clause_cost20.get(c.clause) if c.cost else None,
                  "glossary": gl(c), "decision": self.decision_for("clause", s)} for s, c in zip(subs, diff)]
        return {"choices": self.choices("clause"),
                "matching": [{"clause": c.clause, "page": c.page, "what_changes": c.what_changes, "glossary": gl(c)}
                             for c in self.clauses if not c.differs],
                "differing": items,
                "decided": sum(i["decision"] is not None for i in items), "total": len(items)}

    @step()
    def decide_clause(self, subject, choice, reason) -> dict:
        self.require(5)
        self.ensure_clauses()
        diff = self.differing()
        return self.decide("clause", subjects_for([c.clause for c in diff]), diff, subject, choice, reason,
                           lambda c: {"quote": c.found_quote, "page": c.page, "what_changes": c.what_changes,
                                      "standard_source": c.standard_source, "differs": c.differs, "cost": c.cost})

    # ---------------------------------------------------------------- step 6a: what-if agent
    def _current(self):
        return {x.key: x.value for x in self.confirmed}, self.result["instrument"], self.result["holder"]

    def plan_view(self) -> dict | None:
        p = self.wi_plan
        if p is None:
            return None
        inst = self.result["instrument"]
        return {"plan_id": self.wi_id, "source": p.source, "source_label": PLAN_SOURCES.get(p.source, p.source),
                "scenarios": [{"name": sc.name, "changes": [{"key": c.key, "value": c.value,
                                                             "description": W.describe(c.key, c.value),
                                                             "from_question": c.from_question} for c in sc.changes]}
                              for sc in p.scenarios],
                "problems": list(p.problems), "goal": self.goal_view(),
                "placeholder": ("What if the cap is 12M with no discount?" if inst.startswith("safe")
                                else "What if participation is capped at 2x, or 1x non-participating?")}

    def whatif_plan(self, question: str) -> dict:
        self.require(6)
        cur, inst, _ = self._current()
        for kind in WAITS["plan"]:
            if old := self.reads.pop(kind, None):
                old.stop()
        self.waits.pop("plan", None)
        self.wi_id, self.wi_plan, self.wi_rows, self.wi_question = self.wi_id + 1, None, None, question
        self.actions["whatif_questions"] += 1
        if self.use_llm():
            self.reads["plan"] = Read("question", W.plan, question=question, instrument=inst, current=cur, use_llm=True,
                                      **self.question_kwargs())
        else:
            self.wi_plan = W.plan(question, inst, cur, use_llm=False)
        state = self.whatif_view()
        return state["reading"] or state["plan"]

    def whatif_view(self) -> dict:
        self.require(6)
        wait = self.reading("plan")
        if not wait and "plan" in self.reads:
            def rules():
                cur, inst, _ = self._current()
                p = W.plan(self.wi_question, inst, cur, use_llm=False)
                p.problems.insert(0, "Your question was read by pattern matching, not by AI.")
                return p
            self.wi_plan = self.take("plan", rules)
        if not wait and "goal" in self.reads:
            self.goal_done(self.take("goal", lambda: self.seek(use_llm=False, **{k: list(v) for k, v in self.wi_work.items()})))
        return {"plan": self.plan_view(), "results": self.results_view(), "reading": wait}

    def goal_view(self) -> dict | None:
        p = self.wi_plan
        if p is None or p.goal is None:
            return None
        g, holder = p.goal, self.result["holder"]
        out = {"text": G.describe_goal(g, holder), "metric": g.metric, "target": g.target, "exit": g.exit,
               "exit_assumed": g.exit_assumed, "keep": [W.LEVERS[k][0] for k in g.keep], "search": None}
        if p.found_by:
            found = self.wi_goal
            out["search"] = {"found_by": p.found_by, "start": found["start"], "already": found["start"] >= g.target * (1 - G.TOLERANCE),
                             "reached": bool(p.scenarios), "best": found["best"],
                             "steps": [asdict(x) for x in p.steps],
                             "runway_now": (self.reveal_view.get("runway") or {}).get("months"),
                             "runway": [self.runway_with({c.key: c.value for c in sc.changes}) for sc in p.scenarios],
                             "values": [self.bench().value({c.key: c.value for c in sc.changes}) for sc in p.scenarios]}
        return out

    def bench(self) -> G.Bench:
        cur, inst, holder = self._current()
        return G.Bench(self.wi_plan.goal, self.compute, inst, cur, holder)

    def question_kwargs(self) -> dict:
        """The example goal on the sample company costs the free quota once, then every visitor gets the same answer."""
        kw = self.llm_kwargs()
        if self.docs["source"] == "sample company" and not kw["local_only"] and not self.resumed and self.wi_question == EXAMPLE_GOAL:
            kw["use_cache"] = True
        return kw

    def runway_with(self, over: dict) -> float | None:
        """Months the money lasts when a package raises another amount; None when it does not or when burn is unknown."""
        r = (self.reveal_view or {}).get("runway") or {}
        amount = over.get("investment_amount")
        if amount is None or r.get("cash") is None or not r.get("monthly_burn"):
            return None
        return maths.runway_months(r["cash"], amount, r["monthly_burn"])

    def seek(self, use_llm: bool, call_log=None, **llm_kwargs) -> dict:
        cur, inst, holder = self._current()
        return G.seek(self.wi_plan.goal, self.compute, inst, cur, holder, use_llm=use_llm, call_log=call_log, **llm_kwargs)

    def goal_done(self, found: dict):
        """The packages become ordinary what-if scenarios, so the table, the decisions and the saved file treat them alike."""
        bench = self.bench()
        self.wi_goal = found
        self.wi_plan = replace(self.wi_plan, steps=found["steps"], found_by=found["source"], scenarios=[
            W.Scenario("; ".join(bench.text(over)), [W.Change(k, v, "") for k, v in over.items()]) for over in found["packages"]])
        self.calculate()

    def calculate(self):
        self.wi_rows = W.run(self.wi_plan.scenarios, self.compute, self.result, self.result["holder"], EXITS)
        self.wi_runs.append((len(self.log["decisions"]), self.wi_question, self.wi_plan))

    def results_view(self) -> dict | None:
        if self.wi_rows is None:
            return None
        holder = self.result["holder"]
        rows = []
        for r in self.wi_rows:
            ok = "error" not in r
            rows.append({"name": r["name"], "changes": r["changes"],
                         "ownership": r.get("ownership"), "ownership_delta_pts": r.get("ownership_delta_pts"),
                         "payout_deltas": [{"exit": e, "delta": d} for e, d in r.get("payout_deltas", {}).items()],
                         "effect": W.effect_line(r, holder), "error": None if ok else r["error"],
                         "decision": self.decision_for("whatif", r["name"]) if ok else None})
        return {"holder": holder, "base_ownership": self.result["res"].ownership_after.get(holder, 0.0),
                "exits": EXITS, "rows": rows}

    def whatif_run(self, plan_id: int, confirmed: bool) -> dict:
        self.require(6)
        if self.wi_plan is None or plan_id != self.wi_id:
            raise ApiError(409, "stale_plan", "This plan is not the latest one.", "Read the latest plan and confirm it.")
        if not confirmed:
            raise bad("Tick 'These are the changes I meant' first.")
        if self.wi_plan.goal:
            if self.wi_plan.found_by or self.reading("plan"):  # pressed twice: one search is enough
                return self.results_view() or self.reading("plan")
            self.actions["whatif_runs"] += 1
            if not self.use_llm() or self.bench().reached({}):  # nothing to search for
                self.goal_done(self.seek(use_llm=False))
                return self.results_view()
            self.waits.pop("plan", None)
            # a frozen copy: the worker must not see later changes to this session, nor make any
            self.wi_work = {"steps": [], "tried": []}
            self.reads["goal"] = Read("goal", copy.copy(self).seek, use_llm=True, **self.wi_work, **self.question_kwargs())
            return self.whatif_view()["reading"] or self.results_view()
        if not self.wi_plan.scenarios:
            raise bad("The plan has no scenario to calculate.", "Ask the question again with a term change.")
        self.calculate()
        self.actions["whatif_runs"] += 1
        return self.results_view()

    def whatif_decide(self, subject, choice, reason) -> dict:
        self.require(6)
        good = [r for r in self.wi_rows or [] if "error" not in r]
        subjects = subjects_for([r["name"] for r in good])
        holder = self.result["holder"]
        question = self.wi_question
        if subject.startswith(OFFER) and subject not in subjects:
            good, question = self.offers(), ""
            subjects = [OFFER + r["name"] for r in good]
        return self.decide("whatif", subjects, good, subject, choice, reason,
                           lambda r: {"changes": r["changes"], "effect": W.effect_line(r, holder),
                                      "question": question})

    def offers(self) -> list[dict]:
        """The fixed moves, biggest effect at a 20M sale first, with the payout change at every EXITS price."""
        cur, inst, holder = self._current()
        return W.sensitivity(self.compute, self.result, inst, cur, holder, 20e6, EXITS)

    def sensitivity(self) -> dict:
        self.require(6)
        holder, res = self.result["holder"], self.result["res"]
        # 50 equal steps, up to at least 5x the company value after this round; every step size has 20M on the grid
        value = (res.price_per_share or 0) * sum(h.shares for h in res.post)
        top = next((t for t in (50e6, 100e6, 250e6, 500e6) if t >= 5 * value), 1000e6)
        exits = [top / 50 * i for i in range(51)]

        def curve(r):
            return [row.get(holder, 0.0) for row in maths.waterfall_table(r["res"].post, exits)]
        return {"holder": holder, "exit": 20e6, "exits": exits, "base": curve(self.result),
                "rows": [{"name": r["name"], "subject": OFFER + r["name"], "payout_delta": r["payout_deltas"][20e6],
                          "ownership_delta_pts": r["ownership_delta_pts"], "payouts": curve(self.compute(r["over"])),
                          "decision": self.decision_for("whatif", OFFER + r["name"])} for r in self.offers()]}

    # ---------------------------------------------------------------- step 6: report
    def open_points(self) -> list[dict]:
        """Every conflict and differing clause in one list: costed clauses first, by size of the 20M-exit impact."""
        def points(kind, view, items):
            return [{"kind": kind, "subject": i["subject"], "impact_20m": i.get("cost_20m"),
                     "status": "decided" if i["decision"] else "not decided yet", "choices": view["choices"],
                     "conflict": None, "clause": None, kind: i} for i in items]
        con, cla = self.conflicts_data(), self.clauses_data()
        out = points("conflict", con, con["items"]) + points("clause", cla, cla["differing"])
        return sorted(out, key=lambda p: (p["impact_20m"] is None, -abs(p["impact_20m"] or 0)))

    def export_log(self) -> dict:
        points = self.open_points()  # first: it may read the deck and add to the log
        return {**self.log, "open_points": [{k: p[k] for k in ("kind", "subject", "impact_20m", "status")}
                                            for p in points]}

    @step(opens="report_reached")
    def set_sign(self, answer: str) -> dict:
        """The question from the guesses step, asked again now that the founder has seen the results."""
        self.require(6)
        self.log = {**self.log, "sign_after": {"answer": answer, "at": S.now_iso()}}
        return self.log["sign_after"]

    def report(self) -> dict:
        self.require(6)
        if self.claims is None and (wait := self.reading("deck")):
            return wait
        points = self.open_points()
        self.log = {**self.log, "not_included": extract.not_included(self.docs["term_pages"], self.confirmed)}
        self.mark("points_opened")
        self.mark("report_reached")  # before measured() below, so the first report already has founder_minutes
        m, g = self.log.get("maths") or {}, self.log["guesses"]
        differing = [c.clause for c in self.clauses or [] if c.differs]
        costed = {k: self.clause_cost20[k] for k in differing if self.clause_cost20.get(k) is not None}
        drivers = {x["metric"]: x.get("main_driver") for x in self.log.get("guess_gaps") or []}
        rows = S.guess_gaps(g, m)
        return {
            "status": "ready", "holder": g["holder"],
            "summary": {"dilution_pts": m.get("dilution_pts"), "payout_20m": m.get("payout_20m"),
                        "runway_months": m.get("runway_months"), "conflicts": len(self.conflicts or []),
                        "differing_clauses": len(differing),
                        "standard_terms_delta_20m": sum(costed.values()) if costed else None,
                        "costed_clauses": len(costed), "not_costed": [k for k in differing if k not in costed],
                        "example_note": EXAMPLE_NOTE if g.get("example_values") else None},
            "guess_gaps": [{**r, "main_driver": drivers.get(k)}
                           for r, k in zip(rows, ("dilution_pts", "payout_20m", "runway_months"))],
            "open_points": points,
            "not_included": self.log["not_included"],
            "unchecked_terms": [t for t in self.term_rows() if t["checked_by"] == S.NOT_CHECKED],
            "decisions": [{"type": d["Type"], "item": d["Item"], "choice": d["Your choice"], "reason": d["Reason"],
                           "at": d["At (UTC)"]} for d in S.decisions_table(self.log)],
            "negotiate_markdown": S.negotiate_markdown(self.export_log()),
            "ai_calls": [asdict(c) for c in self.calls],
            "decision_count": len(S.current(self.log)),
            "measured": self.measured(),
            "sign_before": g.get("would_sign"), "sign_after": self.log.get("sign_after"),
            "feedback": self.feedback,
        }

    def negotiate_md(self) -> str:
        self.require(6)
        return S.negotiate_markdown(self.export_log())

    def log_json(self) -> str:
        self.require(6)
        self.mark("report_reached")
        return S.to_json({**self.export_log(), "measured": self.measured(), "feedback": self.feedback,
                          "ai_calls": [asdict(c) for c in self.calls], "notices": self.notices,
                          "disclaimer": FOOTER, "exported_at": S.now_iso()})


# ---------------------------------------------------------------- session store
class Store:
    """shortcut: in-memory, single worker, lost on restart; move to Redis if this ever runs on more than one worker."""
    MAX, IDLE, QUIET = 500, 2 * 3600, 10 * 60

    def __init__(self):
        self.items: OrderedDict[str, Session] = OrderedDict()
        self.lock = threading.Lock()

    def create(self) -> Session:
        s = Session()
        with self.lock:
            self._make_room()
            self.items[s.id] = s
        return s

    def get(self, sid: str) -> Session:
        with self.lock:
            self._evict()
            s = self.items.get(sid)
            if s is None:
                raise ApiError(404, "session_not_found", "This session has expired or does not exist.",
                               "Start again with the sample company or your files. If you have a saved "
                               "file, choose “Continue from a saved file”.")
            self.items.move_to_end(sid)
            s.touched = time.time()
            return s

    def drop(self, sid: str):
        with self.lock:
            s = self.items.pop(sid, None)
        if s:
            s.stop_reads()

    def _evict(self):
        now = time.time()
        for sid in [k for k, s in self.items.items() if now - s.touched > self.IDLE]:
            self.items.pop(sid).stop_reads()

    def _make_room(self):
        """Full: drop a visit that never opened a file, then a sample nobody touched for 10 minutes, oldest first.
        A founder's own files are never dropped for a new visitor."""
        self._evict()
        if len(self.items) < self.MAX:
            return
        now = time.time()
        sid = next((k for k, s in self.items.items() if not s.docs), None) or next(
            (k for k, s in self.items.items() if s.docs["source"] == "sample company" and now - s.touched > self.QUIET), None)
        if sid is None:
            raise ApiError(503, "busy", "Round Check is full right now.", "Try again in a few minutes. If you have work open, it is safe.")
        self.items.pop(sid).stop_reads()
