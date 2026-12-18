"""Pydantic v2 request/response models for the Round Check HTTP API. Mirrors web/API.md one to one."""
from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

TermValue = Union[bool, int, float, str, None]  # bool first: pydantic would coerce True to 1.0 otherwise
Mode = Literal["no_llm", "hosted", "local"]
DocKind = Literal["term", "safe"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in a request field is a 422, not silently ignored


# ---------------------------------------------------------------- errors
class ErrorBody(Model):
    code: Literal["not_found", "bad_file", "file_too_large", "missing_file", "session_not_found", "step_locked", "still_reading",
                  "already_locked", "stale_plan", "validation", "needs_input", "mode_unavailable", "internal"]
    message: str
    next_step: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(Model):
    error: ErrorBody


class Reading(Model):
    """Returned with 200 in place of the result while AI still reads. Ask again in about a second."""
    status: Literal["reading"]
    what: list[str]
    elapsed_seconds: int
    can_skip: bool
    limit_seconds: int


class ReadWithoutAi(Model):
    what: Literal["terms", "deck", "plan"]


class HealthResponse(Model):
    status: Literal["ok"] = "ok"
    version: str


class Option(Model):
    value: Union[bool, str]
    label: str


class Choice(Option):
    """One decision button. One click is enough unless reason_required (risky direction)."""
    reason_required: bool = False
    cell_required: bool = False  # "deck is right": model_cell_to_fix must be sent


# ---------------------------------------------------------------- session / settings
class FilesSummary(Model):
    source: Literal["sample company", "your files"]
    files: dict[Literal["term", "safe", "model", "deck", "cap"], str]
    term_pages: int
    safe_pages: int
    model_metrics: int
    deck_pages: int
    cap_holders: int


class KeysPresent(Model):
    groq: bool = False
    gemini: bool = False
    openrouter: bool = False


class Settings(Model):
    mode: Mode
    ollama_available: bool
    keys_present: KeysPresent
    hosted_providers: list[str]
    reading_mode: str


class KeysUpdate(Model):
    """str sets the key for this session, "" clears it, None leaves it as is. Never echoed back."""
    groq: Optional[str] = None
    gemini: Optional[str] = None
    openrouter: Optional[str] = None


class SettingsUpdate(Model):
    mode: Optional[Mode] = None
    keys: Optional[KeysUpdate] = None


class AiUsage(Model):
    calls: int
    tokens: int
    providers: list[str]
    cost_eur: float = 0


class SessionSnapshot(Model):
    session_id: str
    unlocked_step: int = Field(ge=0, le=6)
    blocked_reason: Optional[str]
    steps: list[str]
    files: Optional[FilesSummary]
    settings: Settings
    notices: list[str]
    ai_usage: AiUsage
    disclaimer: str


# ---------------------------------------------------------------- step 1: guesses
class HolderOwnership(Model):
    name: str
    ownership_pct: float


class GuessValues(Model):
    dilution_pts: float = Field(ge=0, le=100)
    payout_20m: float = Field(ge=0)
    runway_months: float = Field(ge=0)


Sign = Literal["yes", "no", "not_sure"]


class GuessesLock(GuessValues):
    holder: str
    would_sign: Optional[Sign] = None  # "would you sign this round as it is?", before any result is shown


class LockedGuesses(GuessesLock):
    locked_at: str
    example_values: bool
    example_note: Optional[str] = None


class GuessesView(Model):
    locked: Optional[LockedGuesses]
    holders: list[HolderOwnership]
    default_holder: str
    example_values: GuessValues


# ---------------------------------------------------------------- step 2: terms
class TermCard(Model):
    key: str
    label: str
    input: Literal["choice", "bool", "int", "pct", "mult", "money"]
    options: Optional[list[Option]] = None
    value: TermValue
    quote: str
    page: Optional[int]
    status: Literal["found", "not_found", "confirmed", "edited"]
    source: Literal["llm", "regex", "founder"]
    source_label: str
    document_tick_ok: bool
    moves_numbers: bool
    safe_only: bool
    note: str = ""  # why this value needs its own check
    glossary: Optional[str] = None


class TermGroup(Model):
    name: Literal["Price and amount", "Preference", "Governance and rights"]
    terms: list[TermCard]


class TermDocument(Model):
    doc: DocKind
    filename: str
    title: str
    groups: list[TermGroup]


class ConfirmedTermRow(Model):
    document: str
    key: str
    label: str
    value: TermValue
    status: Literal["found", "not_found", "confirmed", "edited"]
    page: Optional[int]
    checked_by: str


class TermsView(Model):
    status: Literal["ready"] = "ready"
    confirmed: bool
    missing: list[str]
    documents: list[TermDocument]
    confirmed_terms: Optional[list[ConfirmedTermRow]] = None


class TermInput(Model):
    value: TermValue = None
    not_in_document: bool = False


class DocumentConfirm(Model):
    values: dict[str, TermInput]
    document_tick: bool = False
    own_ticks: list[str] = Field(default_factory=list)


class TermsConfirm(Model):
    documents: dict[DocKind, DocumentConfirm]


# ---------------------------------------------------------------- step 3: reveal
class RevealRequest(Model):
    safe_caps: dict[str, float] = Field(default_factory=dict)
    cash: Optional[float] = Field(default=None, ge=0)
    monthly_burn: Optional[float] = Field(default=None, ge=0)
    cash_cell: Optional[str] = None  # one of runway.choices[].candidates[].cell
    monthly_burn_cell: Optional[str] = None


class GapPart(Model):
    term: str
    moves: float
    share_of_gap: float


class Gap(Model):
    metric: Literal["dilution_pts", "payout_20m", "runway_months"]
    label: str
    unit: Literal["pts", "EUR", "months"]
    guess: float
    maths: Optional[float]
    gap: Optional[float]
    off_rel: Optional[float]
    far_off: bool
    matches: bool
    main_driver: Optional[str]
    driver_share: float = 0.0
    parts: list[GapPart] = Field(default_factory=list)


class OwnershipRow(Model):
    holder: str
    before_pct: float
    after_pct: float
    change_pts: float


class WaterfallRow(Model):
    exit: float
    payouts: dict[str, float]


class Waterfall(Model):
    exits: list[float]
    rows: list[WaterfallRow]


class ModelCandidate(Model):
    value: float
    cell: str
    label: str
    column: str
    sheet: str
    currency: Literal["EUR", "USD", "GBP", "unknown"]


class ModelChoice(Model):
    """A value the model states more than once: the founder picks a cell or types another number."""
    metric: Literal["cash", "monthly_burn"]
    candidates: list[ModelCandidate]
    chosen_cell: Optional[str]


class OtherCurrency(Model):
    metric: Literal["cash", "monthly_burn"]
    model: str
    terms: str


class Runway(Model):
    cash: Optional[float]
    monthly_burn: Optional[float]
    amount: Optional[float]
    months: Optional[float]
    new_money_months: Optional[float]
    cells: list[str]
    missing: list[Literal["cash", "monthly_burn"]]
    choices: list[ModelChoice] = Field(default_factory=list)
    other_currency: list[OtherCurrency] = Field(default_factory=list)  # the founder types the converted amount


class RevealResponse(Model):
    instrument: Literal["priced", "safe_post", "safe_pre"]
    holder: str
    far_count: int
    example_note: Optional[str]
    gaps: list[Gap]
    assumptions: list[str]
    ownership: list[OwnershipRow]
    waterfall: Waterfall
    runway: Runway
    price_per_share: Optional[float]
    new_pool_shares: float
    notes: list[str]
    modelling_choices: str
    glossary: dict[str, str]


# ---------------------------------------------------------------- decisions (steps 4, 5, 6a)
class Decision(Model):
    model_config = ConfigDict(extra="allow")  # carries the item's facts (quote, page, cost...) as in the log
    kind: Literal["conflict", "clause", "whatif"]
    subject: str
    choice: Optional[str] = None
    choice_label: Optional[str] = None
    reason: Optional[str] = None
    at: str


class ConflictItem(Model):
    subject: str
    metric: str
    label: str
    severity: Literal["high", "medium", "low"]
    severity_label: str
    deck_value: Optional[float]
    deck_quote: str
    deck_page: Optional[int]
    model_value: Optional[float]
    model_cell: str
    explanation: str
    context: str
    basis_differs: bool
    decision: Optional[Decision]


class ConflictsView(Model):
    deck_uploaded: bool
    not_checked: list[str]
    choices: list[Choice]
    items: list[ConflictItem]
    decided: int
    total: int


class ConflictDecide(Model):
    subject: str
    choice: Literal["deck_right", "model_right", "fix_both"]
    reason: str = ""
    model_cell_to_fix: Optional[str] = None


class MatchingClause(Model):
    clause: str
    page: Optional[int]
    what_changes: str
    glossary: Optional[str] = None


class DifferingClause(Model):
    subject: str
    clause: str
    standard: str
    standard_source: str
    found_quote: str
    page: Optional[int]
    what_changes: str
    cost: str
    cost_20m: Optional[float]
    glossary: Optional[str] = None
    decision: Optional[Decision]


class ClausesView(Model):
    choices: list[Choice]
    matching: list[MatchingClause]
    differing: list[DifferingClause]
    decided: int
    total: int


class ClauseDecide(Model):
    subject: str
    choice: Literal["accept", "negotiate", "ask_lawyer"]
    reason: str = ""


# ---------------------------------------------------------------- step 6a: what-if agent
class WhatIfAsk(Model):
    question: str = Field(min_length=1, max_length=600)


class PlanChange(Model):
    key: str
    value: TermValue
    description: str
    from_question: str


class PlanScenario(Model):
    name: str
    changes: list[PlanChange]


class GoalTry(Model):
    changes: list[str]
    value: Optional[float] = None  # EUR at the goal's sale price, or a fraction for an ownership goal
    reached: bool = False
    refused: str = ""  # why code did not run it


class GoalStep(Model):
    why: str
    tries: list[GoalTry]


class GoalBest(Model):
    changes: list[str]
    value: float


class GoalSearch(Model):
    found_by: Literal["agent", "fixed"]
    start: float
    already: bool
    reached: bool
    best: Optional[GoalBest]  # the closest it got, when nothing reaches the goal
    steps: list[GoalStep]
    values: list[float]  # one per scenario
    runway: list[Optional[float]] = Field(default_factory=list)  # months, where a scenario raises another amount
    runway_now: Optional[float] = None


class GoalView(Model):
    text: str
    metric: Literal["payout", "ownership"]
    target: float
    exit: Optional[float]
    exit_assumed: bool
    keep: list[str]
    search: Optional[GoalSearch]


class WhatIfPlan(Model):
    plan_id: int
    source: Literal["llm", "llm+repair", "regex"]
    source_label: str
    scenarios: list[PlanScenario]
    problems: list[str]
    goal: Optional[GoalView] = None
    placeholder: str


class WhatIfRun(Model):
    plan_id: int
    confirmed: bool


class PayoutDelta(Model):
    exit: float
    delta: float


class WhatIfRow(Model):
    name: str
    changes: list[str]
    ownership: Optional[float] = None
    ownership_delta_pts: Optional[float] = None
    payout_deltas: list[PayoutDelta] = Field(default_factory=list)
    effect: str = ""
    error: Optional[str] = None
    decision: Optional[Decision] = None


class WhatIfResults(Model):
    holder: str
    base_ownership: float
    exits: list[float]
    rows: list[WhatIfRow]


class WhatIfState(Model):
    plan: Optional[WhatIfPlan]
    results: Optional[WhatIfResults]
    reading: Optional[Reading] = None


class WhatIfDecide(Model):
    subject: str
    choice: Literal["propose", "keep_in_mind", "drop"]
    reason: str = ""


class SensitivityRow(Model):
    name: str
    subject: str  # send this to /whatif/decide
    payout_delta: float
    ownership_delta_pts: float
    payouts: list[float]  # one per SensitivityView.exits
    decision: Optional[Decision]


class SensitivityView(Model):
    holder: str
    exit: float
    exits: list[float]
    base: list[float]
    rows: list[SensitivityRow]


class DocumentPage(Model):
    filename: str
    page: int
    pages: int
    text: str


# ---------------------------------------------------------------- step 6: report
class ReportSummary(Model):
    dilution_pts: Optional[float]
    payout_20m: Optional[float]
    runway_months: Optional[float]
    conflicts: int
    differing_clauses: int
    standard_terms_delta_20m: Optional[float]
    costed_clauses: int
    not_costed: list[str]
    example_note: Optional[str]


class ReportGap(Model):
    metric: str
    unit: str
    guess: Optional[float]
    maths: Optional[float]
    gap: Optional[float]
    gap_rel: Optional[float]
    main_driver: Optional[str] = None


class OpenPoint(Model):
    """One conflict or differing clause. Exactly one of conflict / clause is set, by kind."""
    kind: Literal["conflict", "clause"]
    subject: str
    impact_20m: Optional[float]
    status: Literal["decided", "not decided yet"]
    choices: list[Choice]
    conflict: Optional[ConflictItem] = None
    clause: Optional[DifferingClause] = None


class DecisionRow(Model):
    type: Literal["Deck vs model", "Clause"]
    item: str
    choice: str
    reason: str
    at: str


class AiCall(Model):
    provider: str
    model: str
    purpose: str
    prompt_tokens: int
    completion_tokens: int
    ok: bool
    error: str = ""


class MeasuredStep(Model):
    step: str
    opened_at: Optional[str]
    completed_at: Optional[str]
    minutes: Optional[float]


class Measured(Model):
    clock: str
    started_at: Optional[str]
    report_reached_at: Optional[str]
    founder_minutes: Optional[float]
    steps: list[MeasuredStep]
    actions: dict[str, int]
    founder_actions: int
    mode: Mode
    source: Optional[str]
    ai_calls: int
    resumed: bool  # continued from a saved file: no times are reported
    note: str


class FeedbackIn(Model):
    manual_minutes_estimate: Optional[float] = Field(default=None, ge=0, le=10_000)
    changed_a_decision: Literal["yes", "no", "not_sure"]
    would_pay_eur_per_round: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    role: Literal["founder", "ex_founder", "student", "other"]
    comment: str = Field(default="", max_length=500)


class SignIn(Model):
    answer: Sign


class SignAnswer(SignIn):
    at: str


class Feedback(FeedbackIn):
    submitted_at: str


class LeftOutClause(Model):
    title: str
    quote: str
    page: int
    can_change_payout: bool


class ReportView(Model):
    status: Literal["ready"] = "ready"
    holder: str
    summary: ReportSummary
    guess_gaps: list[ReportGap]
    open_points: list[OpenPoint]
    not_included: list[LeftOutClause]
    unchecked_terms: list[ConfirmedTermRow]
    decisions: list[DecisionRow]
    negotiate_markdown: str
    ai_calls: list[AiCall]
    decision_count: int
    measured: Measured
    sign_before: Optional[Sign] = None
    sign_after: Optional[SignAnswer] = None
    feedback: Optional[Feedback] = None
