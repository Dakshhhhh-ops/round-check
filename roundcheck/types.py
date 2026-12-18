"""Shared data shapes. Every module imports from here; nobody redefines these."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal, Optional

# ---------- term sheet / SAFE ----------
TERM_KEYS = (
    "instrument",                 # "safe_post" | "safe_pre" | "priced"
    "investment_amount",          # EUR/USD, float
    "valuation_cap",              # SAFE cap, float
    "discount",                   # SAFE discount, 0.20 = 20 %
    "pre_money_valuation",        # priced round
    "option_pool_post_pct",       # pool target as fraction of post-money, 0.10 = 10 %
    "liq_pref_multiple",          # 1.0 = 1x
    "participating",              # bool
    "participation_cap_multiple", # float or None (None = uncapped)
    "anti_dilution",              # "broad_weighted" | "full_ratchet" | "none"
    "pro_rata",                   # bool
    "mfn",                        # bool
    "board_seats_investor",       # int
    "founder_vesting_months",     # int
)


@dataclass
class Term:
    key: str                       # one of TERM_KEYS
    value: object                  # parsed value (float/bool/str/int) or None
    quote: str = ""                # exact text from the document; "" if not found
    page: Optional[int] = None     # 1-based page
    status: Literal["found", "not_found", "confirmed", "edited"] = "found"
    source: Literal["llm", "regex", "founder"] = "llm"
    unit: str = ""                 # money: "EUR" | "USD" | "GBP" | "CHF"; "" = the document does not say
    note: str = ""                 # why this value needs the founder's own check, in plain words; "" = nothing unusual


# ---------- cap table ----------
@dataclass
class Holder:
    name: str                      # label only ("Founder A", "Investor 1") - no real names
    cls: Literal["common", "pool", "preferred", "safe"]
    shares: float
    invested: float = 0.0          # money paid in (preferred / safe)
    liq_pref_multiple: float = 0.0
    participating: bool = False
    participation_cap_multiple: Optional[float] = None
    seniority: float = 0.0         # higher = preference paid earlier; equal = paid together (pari passu)


@dataclass
class RoundResult:
    post: list[Holder]             # post-money cap table
    price_per_share: float
    new_pool_shares: float
    ownership_before: dict[str, float]   # holder name -> fraction
    ownership_after: dict[str, float]
    notes: list[str] = field(default_factory=list)  # plain-English steps of the maths, shown in UI


# ---------- financial model ----------
@dataclass
class Fact:
    metric: str                    # "cash" | "monthly_burn" | "arr" | "mrr" | "runway_months" | "headcount" | "raise_amount"
    value: float
    unit: str                      # "EUR" | "months" | "people"
    cell: str                      # e.g. "Summary!C7" (model) or "" (deck)
    label: str = ""                # row label text found next to the value
    column: str = ""               # column header above the cell, e.g. "Mar 2026"
    currency: str = "unknown"      # "EUR" | "USD" | "GBP" | "unknown"
    candidates: list[dict] = field(default_factory=list)  # every plausible reading, when they disagree or need a yes; plain
    #                                dicts (value, cell, label, column, sheet, currency) so Fact(**asdict(f)) works
    chosen: bool = False           # the founder picked or typed this value

    @property
    def ambiguous(self) -> bool:
        return bool(self.candidates) and not self.chosen


# ---------- deck ----------
@dataclass
class Claim:
    metric: str                    # same vocabulary as Fact.metric
    value: float
    unit: str
    quote: str                     # exact text from deck
    page: int


# ---------- outputs ----------
@dataclass
class Conflict:
    metric: str
    deck_value: Optional[float]
    model_value: Optional[float]
    deck_quote: str
    deck_page: Optional[int]
    model_cell: str
    explanation: str               # how the model value was computed, e.g. "cash 1.1M / burn 100k = 11 months"
    severity: Literal["high", "medium", "low"]
    context: str = ""              # extra arithmetic shown next to the conflict (runway: deck-implied burn)
    basis_differs: bool = False    # deck and model use different inputs (raise amount or burn), not just a typo


@dataclass
class ClauseDiff:
    clause: str                    # e.g. "Liquidation preference"
    standard: str                  # short paraphrase of the standard (YC post-money SAFE / common market term)
    standard_source: str           # URL of the public standard
    found_quote: str               # exact quote from the uploaded doc
    page: Optional[int]
    differs: bool
    what_changes: str              # neutral fact, never advice, e.g. "Investor is paid 2x before common"
    cost: str = ""                 # founder payout/ownership change if the public-standard term were used


@dataclass
class CallLog:
    provider: str
    model: str
    purpose: str
    prompt_tokens: int
    completion_tokens: int
    ok: bool
    error: str = ""
