# Module contract (for parallel builders)

Product: **Round Check**. The founder uploads a term sheet or SAFE, a financial model (XLSX) and a deck (PDF). Before seeing results, the founder writes down guesses for dilution, payout at a 20M exit and runway bought. Then code shows:
- the dilution, including the option-pool top-up;
- payouts at five exit values once the liquidation preference is paid;
- months of runway the round buys at the model's burn;
- deck claims that disagree with the model.

Each clause that differs from a public standard is shown with quotes, and the founder picks accept (with a reason), negotiate or ask a lawyer. The product never gives advice.

Python 3.11+. Data shapes live in `roundcheck/types.py`. Do not change them; ask the orchestrator instead.

| Module | Owner | Public functions |
|---|---|---|
| `roundcheck/maths.py` | maths agent | `convert_post_money_safe(cap: list[Holder], amount, valuation_cap, discount=0.0, round_price=None) -> RoundResult`, `priced_round(cap, pre_money, amount, pool_post_pct, liq_pref_multiple=1.0, participating=False, participation_cap_multiple=None, investor_name="Investor 1") -> RoundResult`, `waterfall(cap: list[Holder], exit_value) -> dict[str, float]`, `waterfall_table(cap, exits: list[float]) -> list[dict]`, `runway_months(cash, net_raise, monthly_burn) -> float`, `dilution(before: dict, after: dict, holder) -> float` |
| `roundcheck/llm.py` | extraction agent | `chat_json(system, user, schema_hint, purpose) -> (dict, CallLog)`. Provider chain: Groq → Gemini (OpenAI-compatible endpoint) → OpenRouter (3 `:free` models) → Ollama local (`qwen3:4b`, env `ROUNDCHECK_OLLAMA_MODEL`; skipped outside local-only unless a 1 s probe answers). Keys come from environment variables or a key the founder pastes under Settings. On-disk answer cache off by default (eval scripts opt in). `CALL_LOG: list[CallLog]` |
| `roundcheck/parse.py` | extraction agent | `pdf_pages(file) -> list[str]`, `docx_pages(file) -> list[str]`, `read_model(xlsx) -> list[Fact]` (label search for cash, burn, ARR/MRR, runway, headcount; returns cell refs) |
| `roundcheck/extract.py` | extraction agent | `extract_terms(pages, use_llm=True) -> list[Term]` (LLM first, regex fallback; every quote must be a verbatim substring of its page or the term becomes not_found), `extract_claims(pages, use_llm=True) -> list[Claim]` (same quote rule) |
| `roundcheck/reconcile.py` | data agent | `reconcile(claims: list[Claim], facts: list[Fact], terms: list[Term]) -> list[Conflict]`. Runway = (cash + net raise) / burn; compare deck runway, ARR/MRR (×12), raise amount, headcount. Tolerances: 5 % |
| `roundcheck/clauses.py` | data agent | `STANDARDS: dict` (short paraphrases of the YC post-money SAFE and common seed terms, with source URLs; no long copied text), `compare(terms: list[Term]) -> list[ClauseDiff]` |
| `roundcheck/whatif.py` | what-if agent | `plan(question, instrument, current, use_llm, call_log, **llm_kwargs) -> Plan` (model plans, `verify` checks key, instrument, range and the question's own words, one repair call, regex fallback), `run(scenarios, compute_fn, base, holder, exits) -> list[dict]`, `sensitivity(...)`, `effect_line(row, holder)`. Never computes a number itself |
| `sample/make_sample.py` | data agent | Builds a synthetic company "Nordlys Robotics SAS" (EUR): `term_sheet.pdf`, `safe.pdf`, `model.xlsx`, `deck.pdf`, `cap_table.csv`, and `gold.json` with planted conflicts and expected maths. Synthetic only; holders are "Founder A", "Founder B", "ESOP", "Angel 1" |
| `web/backend/` | UI agent | FastAPI API ([web/API.md](../web/API.md)); `flow.py` runs the UI flow below and enforces its gates on the server |
| `web/frontend/` | UI agent | React + TypeScript (Vite) frontend for the flow below |

UI flow (React app; the steps and gates live in `web/backend/flow.py`):
0. Choose "Try the sample company" or upload. Optional free keys and a "Local Ollama" mode under Settings.
1. **Your guesses (locked):** dilution %, payout at a 20M exit, runway months. These are stored before anything is computed.
2. **Confirm terms:** one card per term, with the quote, page and an editable value. One tick per document covers its clean values; an uncertain or edited term needs its own tick only if the maths or a cost line reads it. Nothing runs before that.
3. **Reveal:** guess vs maths side by side, ownership before and after, the payout table and chart across exits, runway bought, and the maths steps (`RoundResult.notes`).
4. **Conflicts:** one card per deck-vs-model conflict. Choose "deck is right" (needs a model cell and reason), "model is right" or "fix both" (one click, reason optional). No resolve-all button.
5. **Clauses:** one card per ClauseDiff that differs from the standard: choose accept (reason of at least 10 characters), negotiate or ask a lawyer (one click). Clauses that match the standard are listed for information.
6. **Report:** open as soon as the reveal has run; steps 4 and 5 are optional and their items are its open points, "not decided yet" until the founder decides. The negotiate list as markdown to download, a decision log as JSON, and the call and token log. "Not legal or financial advice" appears on every screen.

Rules for all builders:
- No real personal data. No secrets in code.
- Never write advice text ("you should"); outputs state facts.
- Every function that can fail returns a clear error or not_found. Nothing fails silently.
- Each module ships pytest tests in `tests/test_<module>.py`.
- **Do not run git.** The orchestrator commits.
