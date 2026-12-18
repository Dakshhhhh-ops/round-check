// Typed client for web/API.md. Types mirror web/backend/schemas.py one to one.

export type Mode = "no_llm" | "hosted" | "local";
export type DocKind = "term" | "safe";
export type TermValue = boolean | number | string | null;
export type Option = { value: boolean | string; label: string };
export type Choice = { value: string; label: string; reason_required: boolean; cell_required: boolean };

export type FilesSummary = {
  source: "sample company" | "your files";
  files: Partial<Record<"term" | "safe" | "model" | "deck" | "cap", string>>;
  term_pages: number; safe_pages: number; model_metrics: number; deck_pages: number; cap_holders: number;
};
export type Settings = {
  mode: Mode; ollama_available: boolean;
  keys_present: { groq: boolean; gemini: boolean; openrouter: boolean };
  hosted_providers: string[]; reading_mode: string;
};
export type SettingsUpdate = { mode?: Mode; keys?: Partial<Record<"groq" | "gemini" | "openrouter", string | null>> };
export type Snapshot = {
  session_id: string; unlocked_step: number; blocked_reason: string | null; steps: string[];
  files: FilesSummary | null; settings: Settings; notices: string[];
  ai_usage: { calls: number; tokens: number; providers: string[]; cost_eur: number };
  disclaimer: string;
};

export type GuessValues = { dilution_pts: number; payout_20m: number; runway_months: number };
export type GuessesLock = GuessValues & { holder: string; would_sign?: Sign | null };
export type LockedGuesses = GuessesLock & { locked_at: string; example_values: boolean; example_note?: string | null };
export type GuessesView = { locked: LockedGuesses | null; holders: { name: string; ownership_pct: number }[]; default_holder: string; example_values: GuessValues };

export type TermStatus = "found" | "not_found" | "confirmed" | "edited";
export type TermCard = {
  key: string; label: string; input: "choice" | "bool" | "int" | "pct" | "mult" | "money"; options?: Option[] | null;
  value: TermValue; quote: string; page: number | null; status: TermStatus; source: "llm" | "regex" | "founder";
  source_label: string; document_tick_ok: boolean; moves_numbers: boolean; safe_only: boolean; note?: string; glossary?: string | null;
};
export type TermDocument = { doc: DocKind; filename: string; title: string; groups: { name: string; terms: TermCard[] }[] };
/** Sent instead of the result while AI still reads; ask again in about a second. */
export type Reading = { status: "reading"; what: string[]; elapsed_seconds: number; can_skip: boolean; limit_seconds: number };
export type TermsView = {
  status: "ready";
  confirmed: boolean; missing: string[]; documents: TermDocument[];
  confirmed_terms?: ConfirmedTerm[] | null;
};
export type ConfirmedTerm = { document: string; key: string; label: string; value: TermValue; status: TermStatus; page: number | null; checked_by: string };
export type TermInput = { value: TermValue; not_in_document?: boolean };
export type TermsConfirm = { documents: Partial<Record<DocKind, { values: Record<string, TermInput>; document_tick: boolean; own_ticks: string[] }>> };

export type Gap = {
  metric: "dilution_pts" | "payout_20m" | "runway_months"; label: string; unit: "pts" | "EUR" | "months";
  guess: number; maths: number | null; gap: number | null; off_rel: number | null; far_off: boolean; matches: boolean;
  main_driver: string | null; driver_share: number; parts: { term: string; moves: number; share_of_gap: number }[];
};
export type RevealRequest = { safe_caps?: Record<string, number>; cash?: number | null; monthly_burn?: number | null; cash_cell?: string | null; monthly_burn_cell?: string | null };
export type RunwayInput = "cash" | "monthly_burn";
/** A value the model states more than once: the founder picks a cell or types another number. */
export type ModelChoice = {
  metric: RunwayInput; chosen_cell: string | null;
  candidates: { value: number; cell: string; label: string; column: string; sheet: string; currency: "EUR" | "USD" | "GBP" | "unknown" }[];
};
export type RevealResponse = {
  instrument: "priced" | "safe_post" | "safe_pre"; holder: string; far_count: number; example_note: string | null;
  gaps: Gap[]; assumptions: string[];
  ownership: { holder: string; before_pct: number; after_pct: number; change_pts: number }[];
  waterfall: { exits: number[]; rows: { exit: number; payouts: Record<string, number> }[] };
  runway: { cash: number | null; monthly_burn: number | null; amount: number | null; months: number | null; new_money_months: number | null; cells: string[]; missing: RunwayInput[]; choices: ModelChoice[]; other_currency: { metric: RunwayInput; model: string; terms: string }[] };
  price_per_share: number | null; new_pool_shares: number; notes: string[]; modelling_choices: string; glossary: Record<string, string>;
};

export type Decision = { kind: "conflict" | "clause" | "whatif"; subject: string; choice?: string | null; choice_label?: string | null; reason?: string | null; at: string };
export type ConflictItem = {
  subject: string; metric: string; label: string; severity: "high" | "medium" | "low"; severity_label: string;
  deck_value: number | null; deck_quote: string; deck_page: number | null; model_value: number | null; model_cell: string;
  explanation: string; context: string; basis_differs: boolean; decision: Decision | null;
};
export type ConflictsView = { deck_uploaded: boolean; not_checked: string[]; choices: Choice[]; items: ConflictItem[]; decided: number; total: number };
export type ConflictDecide = { subject: string; choice: "deck_right" | "model_right" | "fix_both"; reason?: string; model_cell_to_fix?: string | null };
export type DifferingClause = {
  subject: string; clause: string; standard: string; standard_source: string; found_quote: string; page: number | null;
  what_changes: string; cost: string; cost_20m: number | null; glossary?: string | null; decision: Decision | null;
};
export type ClausesView = {
  choices: Choice[]; matching: { clause: string; page: number | null; what_changes: string; glossary?: string | null }[];
  differing: DifferingClause[]; decided: number; total: number;
};
export type ClauseDecide = { subject: string; choice: "accept" | "negotiate" | "ask_lawyer"; reason?: string };

export type WhatIfPlan = {
  plan_id: number; source: "llm" | "llm+repair" | "regex"; source_label: string;
  scenarios: { name: string; changes: { key: string; value: TermValue; description: string; from_question: string }[] }[];
  problems: string[]; placeholder: string; goal?: GoalView | null;
};
/** A goal the founder gave. search is null until the founder has confirmed it; every number in it comes from code. */
export type GoalView = {
  text: string; metric: "payout" | "ownership"; target: number; exit: number | null; exit_assumed: boolean; keep: string[];
  search: {
    found_by: "agent" | "fixed"; start: number; already: boolean; reached: boolean; best: { changes: string[]; value: number } | null;
    steps: { why: string; tries: { changes: string[]; value: number | null; reached: boolean; refused: string }[] }[]; values: number[];
    runway: (number | null)[]; runway_now: number | null;
  } | null;
};
export type WhatIfRow = {
  name: string; changes: string[]; ownership?: number | null; ownership_delta_pts?: number | null;
  payout_deltas: { exit: number; delta: number }[]; effect: string; error?: string | null; decision?: Decision | null;
};
export type WhatIfResults = { holder: string; base_ownership: number; exits: number[]; rows: WhatIfRow[] };
export type WhatIfState = { plan: WhatIfPlan | null; results: WhatIfResults | null; reading: Reading | null };
export type WhatIfDecide = { subject: string; choice: "propose" | "keep_in_mind" | "drop"; reason?: string };
export type SensitivityView = {
  holder: string; exit: number; exits: number[]; base: number[];
  rows: { name: string; subject: string; payout_delta: number; ownership_delta_pts: number; payouts: number[]; decision: Decision | null }[];
};
export type SourceDoc = DocKind | "deck";
export type DocumentPage = { filename: string; page: number; pages: number; text: string };

export type AiCall = { provider: string; model: string; purpose: string; prompt_tokens: number; completion_tokens: number; ok: boolean; error: string };
export type Sign = "yes" | "no" | "not_sure";
export type ReportView = {
  status: "ready";
  holder: string;
  summary: {
    dilution_pts: number | null; payout_20m: number | null; runway_months: number | null; conflicts: number; differing_clauses: number;
    standard_terms_delta_20m: number | null; costed_clauses: number; not_costed: string[]; example_note: string | null;
  };
  guess_gaps: { metric: string; unit: string; guess: number | null; maths: number | null; gap: number | null; gap_rel: number | null; main_driver?: string | null }[];
  not_included: { title: string; quote: string; page: number; can_change_payout: boolean }[];
  open_points: OpenPoint[]; unchecked_terms: ConfirmedTerm[];
  decisions: { type: "Deck vs model" | "Clause"; item: string; choice: string; reason: string; at: string }[];
  negotiate_markdown: string; ai_calls: AiCall[]; decision_count: number;
  measured: Measured; sign_before?: Sign | null; sign_after?: { answer: Sign; at: string } | null; feedback?: Feedback | null;
};
export type Measured = {
  clock: string; started_at: string | null; report_reached_at: string | null; founder_minutes: number | null;
  steps: { step: string; opened_at: string | null; completed_at: string | null; minutes: number | null }[];
  actions: Record<string, number>; founder_actions: number; mode: Mode; source: string | null; ai_calls: number; resumed: boolean; note: string;
};
export type FeedbackIn = {
  manual_minutes_estimate: number | null; changed_a_decision: "yes" | "no" | "not_sure";
  would_pay_eur_per_round: number | null; role: "founder" | "ex_founder" | "student" | "other"; comment: string;
};
export type Feedback = FeedbackIn & { submitted_at: string };

/** One deck-vs-model conflict or one clause that differs from the standard; exactly one of the two is set, by kind. */
export type OpenPoint = {
  kind: "conflict" | "clause"; subject: string; impact_20m: number | null; status: "decided" | "not decided yet";
  choices: Choice[]; conflict: ConflictItem | null; clause: DifferingClause | null;
};

/** Every failure the founder sees: a plain message plus what to do next. */
export class ApiError extends Error {
  constructor(public code: string, message: string, public next_step: string, public status: number, public details: Record<string, unknown> = {}) {
    super(message);
  }
}

const SID = "roundcheck.sid";
export const session = {
  get: () => sessionStorage.getItem(SID),
  set: (id: string) => sessionStorage.setItem(SID, id),
  clear: () => sessionStorage.removeItem(SID),
};

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: body === undefined || body instanceof FormData ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("network", "Could not reach the Round Check server.", "Check your connection or that the server is running, then try again.", 0);
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const e = data?.error;
    if (e?.message) throw new ApiError(e.code, e.message, e.next_step ?? "", res.status, e.details ?? {});
    throw new ApiError("internal", `The server answered with an error (${res.status}).`, "Try again, or start over with the sample company.", res.status);
  }
  return data as T;
}

const s = (path = "") => `/sessions/${session.get()}${path}`;

export const api = {
  createSession: () => request<Snapshot>("POST", "/sessions"),
  snapshot: () => request<Snapshot>("GET", s()),
  deleteSession: () => request<void>("DELETE", s()),
  settings: (u: SettingsUpdate) => request<Settings>("PUT", s("/settings"), u),
  sample: () => request<FilesSummary>("POST", s("/sample")),
  files: (form: FormData) => request<FilesSummary>("POST", s("/files"), form),
  resume: (file: File) => { const form = new FormData(); form.append("file", file); return request<Snapshot>("POST", s("/resume"), form); },
  guesses: () => request<GuessesView>("GET", s("/guesses")),
  lockGuesses: (g: GuessesLock) => request<LockedGuesses>("POST", s("/guesses"), g),
  readWithoutAi: (what: "terms" | "deck" | "plan") => request<void>("POST", s("/read-without-ai"), { what }),
  page: (doc: SourceDoc, page: number) => request<DocumentPage>("GET", s(`/documents/${doc}/pages/${page}`)),
  terms: () => request<TermsView | Reading>("GET", s("/terms")),
  confirmTerms: (c: TermsConfirm) => request<TermsView>("POST", s("/terms/confirm"), c),
  reopenTerms: () => request<TermsView>("POST", s("/terms/reopen")),
  reveal: (r: RevealRequest = {}) => request<RevealResponse>("POST", s("/reveal"), r),
  conflicts: () => request<ConflictsView>("GET", s("/conflicts")),
  decideConflict: (d: ConflictDecide) => request<Decision>("POST", s("/conflicts/decide"), d),
  clauses: () => request<ClausesView>("GET", s("/clauses")),
  decideClause: (d: ClauseDecide) => request<Decision>("POST", s("/clauses/decide"), d),
  whatif: () => request<WhatIfState>("GET", s("/whatif")),
  plan: (question: string) => request<WhatIfPlan | Reading>("POST", s("/whatif/plan"), { question }),
  run: (plan_id: number) => request<WhatIfResults | Reading>("POST", s("/whatif/run"), { plan_id, confirmed: true }),
  decideWhatIf: (d: WhatIfDecide) => request<Decision>("POST", s("/whatif/decide"), d),
  sensitivity: () => request<SensitivityView>("GET", s("/whatif/sensitivity")),
  report: () => request<ReportView | Reading>("GET", s("/report")),
  sign: (answer: Sign) => request<{ answer: Sign; at: string }>("POST", s("/sign"), { answer }),
  feedback: (f: FeedbackIn) => request<Feedback>("POST", s("/feedback"), f),
  saveUrl: () => `/api${s("/save")}`,
  downloadUrl: (name: "negotiate.md" | "log.json") => `/api${s(`/report/${name}`)}`,
};
