# Architecture

Round Check is a React frontend and a FastAPI backend over eight small Python modules in `roundcheck/` (plus the shared types in `types.py`). An LLM does two jobs: extraction, and turning a what-if question into term changes. Everything that produces a number you act on is plain Python, and founder checkpoints sit between the steps.

## Stack

| Layer | Where | What it does |
|---|---|---|
| Frontend | `web/frontend` (React, TypeScript, Vite) | The 5-step flow, the report with its open points, the payout table, and **How it works**. It holds no business rules: it shows what the API returns and sends the founder's choices. |
| API | `web/backend/main.py` (FastAPI), contract in [web/API.md](../web/API.md), models in `web/backend/schemas.py` | Routes, errors as `{error: {code, message, next_step}}` with no traceback, serves the built frontend at `/` in the same container. |
| Wizard | `web/backend/flow.py` | One `Session` per founder, kept in memory. Enforces every gate on the server: no reveal before guesses are locked, a tick for every uncertain term that moves a number, one decision per item with a written reason for the risky choices, the what-if plan confirmed before the maths runs. |
| Logic | `roundcheck/` | Parsing, extraction, maths, reconciliation, clauses, what-if, decision log. Unchanged by the move to React. |

One Docker image builds the frontend (node stage) and runs `uvicorn web.backend.main:app` on `$PORT` (default 7860). Sessions live in one process's memory, so it runs one worker; see [DEPLOY.md](DEPLOY.md).

## Steps: who does what, and how it is checked

| Step | Module | Done by | How it is checked |
|---|---|---|---|
| Lock guesses | `flow.Session.lock_guesses`, `session.lock_guesses` | plain code: stores three numbers with a timestamp | `tests/test_session.py` (`test_lock_guesses`); founder checkpoint: every later step answers `409 step_locked` until the guesses are locked (`tests/test_api.py`, `test_gates_cannot_be_skipped`) |
| Read files | `parse.pdf_pages`, `parse.docx_pages`, `parse.read_model` | plain code: pdfplumber, python-docx, openpyxl label search with cell refs. Text a reader cannot see (white, pale on white, under 3 pt, or marked hidden in Word) is dropped. Annual, half-year and quarterly burn is divided into months | `tests/test_parse.py` (incl. `test_pdf_hidden_text_dropped`, `test_pdf_without_text_raises`), `tests/test_sample.py` |
| Injection guard | `extract.strip_injections` | regex: cuts sentences addressed to an AI reader ("ignore previous instructions", "note to any AI") before the LLM or regex sees the page, and warns the founder | `tests/test_extract.py` (`test_instruction_like_sentences_are_cut_before_any_reader`); held-out set 3 (`--label injection-guard` result files) |
| Extract terms | `extract.extract_terms` | **LLM**, 1 call per term sheet or SAFE, plus at most 1 `follow-up` call; regex fills keys the LLM left out | held-out sets 2, 3 and 4 (`scripts/eval_heldout.py`), sample answer key (`scripts/eval_sample.py`), `tests/test_extract.py` (follow-up tests) |
| Extract deck claims | `extract.extract_claims` | **LLM**, 1 call per deck; regex fallback | same eval sets (deck claims), `tests/test_extract.py` |
| Quote and value check | `extract._accept_term`, `_accept_claim`, `_locate`, `_cell_line`, `_check_term`, `_check_claim` | plain code: quote must be on a page word for word (at least 8 characters), the value must be readable from the quote. A shorter quote (a bare table cell such as "12%", "1x", "No") passes only as a whole token on a line that also names the key; the value is checked on the cell and the founder sees the whole row as the quote | `tests/test_extract.py` (`test_llm_hallucinated_quote_rejected`, `test_llm_value_checked_against_quote`, `test_short_quote_rejected`); eval files count rejected quotes and values |
| Confirm terms | `flow.Session.confirm_terms` | founder: one tick per document for clean, unedited values; an uncertain, edited or not-found value keeps its own tick if the maths or a cost line reads it (`Session.money_keys`); the rest is labelled "not checked by the founder" | founder checkpoint (gate 1); `tests/test_api.py` (`test_document_tick_does_not_cover_uncertain_money_terms`, `test_only_terms_marked_moves_numbers_move_a_number`) |
| Maths | `maths.py` | plain code: SAFE conversion, priced round with pool top-up, waterfall, runway | `tests/test_maths.py`; `sample/gold.json` (5 maths checks in `scripts/eval_sample.py`, `tests/test_sample.py`) |
| Guess-gap driver | `session.gap_driver` | plain code: re-runs the maths one term at a time and names the term whose step covers most of the guess-to-maths gap | `tests/test_session.py` (`test_gap_driver_names_the_term_between_guess_and_maths`, `test_guess_gaps`) |
| Reconcile deck vs model | `reconcile.py` | plain code: runway = (cash + net raise) / burn; ARR or MRR x 12; 5 % tolerance, over 20 % is high | `tests/test_reconcile.py`; sample: 5 planted conflicts in `sample/gold.json`; an open point per conflict: one click; "deck is right" needs a reason and a model cell |
| Clause compare and EUR cost | `clauses.py`, `clauses.cost_line` | plain code: fixed rules against paraphrased public standards; the standard term is re-run through `maths.py` at each exit | `tests/test_clauses.py`, `tests/test_maths.py` (`test_cost_*`); an open point per differing clause: one click; accepting it needs a reason |
| What-if plan, verify, repair | `whatif.plan`, `whatif.verify`, `whatif.regex_plan` | **LLM** (`whatif_plan`, at most 1 `whatif_repair` call), checked by code: known key, right instrument, in range, words copied from the question. Regex planner with no LLM | `tests/test_whatif.py` (`test_verify_drops_ungrounded_unknown_and_out_of_range_changes`, `test_model_plan_gets_one_repair_round`); founder checkpoint: "These are the changes I meant" before anything runs |
| Goal agent | `goal.seek`, `goal.Bench`, `goal.verify_goal` | **LLM** (`goal_step`, at most 4 calls) picks the experiments. Plain code checks the goal's numbers against the founder's words, refuses ruled-out terms, calculates each result with the same maths as the reveal, finds the smallest change that works and drops what is not needed. Fixed search with no LLM | `tests/test_goal.py`; `scripts/eval_goals.py`; founder checkpoint: "Is this your goal?" before anything runs |
| What-if maths | `whatif.run`, `whatif.sensitivity` | plain code: one `compute()` call per scenario, the same maths as the reveal; the fixed counter-offers are also priced at 51 sale prices for the slider | `tests/test_whatif.py` (`test_run_uses_the_maths_and_reports_deltas`, `test_sensitivity_*`) |
| Decisions and report | `session.add_decision`, `session.decisions_table`, `session.negotiate_markdown` | plain code: reason rules for the risky choices (10+ characters, no duplicates), changed decisions kept in the log, undecided points listed, markdown and JSON export | `tests/test_session.py`, `tests/test_api.py` (`test_risky_choices_need_a_reason_the_rest_take_one_click`, `test_report_opens_with_zero_decisions_and_says_so`, `test_full_sample_flow`) |

The LLM only turns document text, or the founder's question or goal, into structured fields, and picks which term changes to try. It never computes a number, never compares, and never writes anything shown as a recommendation.

## Flow

```mermaid
flowchart TD
    subgraph IN[Inputs]
        TS[Term sheet or SAFE<br/>PDF / DOCX]
        XL[Financial model<br/>XLSX]
        DK[Deck<br/>PDF]
        CT[Cap table<br/>CSV]
    end

    G0[/"Founder locks guesses<br/>dilution, payout at 20M, runway"/]

    TS --> P1[parse.pdf_pages / docx_pages<br/>text per page]
    DK --> P1
    XL --> P2[parse.read_model<br/>label search, cell refs]

    P1 --> INJ[extract.strip_injections<br/>cut sentences addressed to an AI]
    INJ --> X[extract.extract_terms / extract_claims<br/>LLM: one JSON call per document]
    X --> Q{Quote found word for word<br/>on a page? Value in quote?}
    Q -- yes --> T[Term / Claim with quote + page]
    Q -- no --> RP
    Q -- yes --> MISS{Keys this instrument<br/>normally states missing?}
    MISS -- yes --> RP[ONE follow-up call per document<br/>purpose follow-up: only dropped, missing<br/>or maths-critical keys, relevant pages]
    RP --> Q2{Same quote + value check}
    Q2 -- yes --> T
    Q2 -- no --> R[regex re-reads the quote<br/>or the term is not_found]
    R --> T

    G0 --> G1
    T --> G1[/"GATE: founder ticks each document's clean values<br/>and each uncertain term that moves a number<br/>(quote + page shown)"/]

    G1 --> M[maths.py<br/>SAFE conversion, priced round,<br/>pool top-up, waterfall, runway]
    CT --> M
    G1 --> RC[reconcile.py<br/>deck vs model, 5 % tolerance]
    P2 --> RC
    G1 --> CC[clauses.py<br/>compare with public standards]

    M --> REV[Reveal: guess vs maths,<br/>payout table and chart, maths steps]
    REV --> OUT[Report: summary, open points,<br/>negotiate list .md, decision log .json, call + token log]
    RC --> OUT
    CC --> OUT
    OUT --> G2[/"Open points: founder decides each conflict<br/>and clause, now or later; undecided ones<br/>say not decided yet"/]
    G2 --> OUT
```

Plain-text version for screen readers: inputs are parsed into page text and model cells. Sentences that address an AI reader are cut from the page text. One LLM call per document extracts terms (term sheet or SAFE) and claims (deck), each with a quote. Quotes not found word for word are dropped. For terms, one follow-up call re-asks only for keys that were dropped or that this kind of document normally states but came back missing; its answers go through the same check. The founder ticks each document's clean values and each uncertain term that moves a number (the gate). Pure Python then runs the maths, the deck-vs-model reconciliation and the clause comparison. The app then writes the full report. It lists every conflict and differing clause as an open point, which the founder can decide at once or later. No decision is assumed. In the deployed app the gates are checked by the backend (`web/backend/flow.py`), not only by the screens.

## Errors and fallbacks

**Provider chain** (`llm.chat_json`). Providers are tried in this order: Groq, then Gemini, then OpenRouter, then local Ollama. OpenRouter is a list of two `:free` models (`llm.OPENROUTER_MODELS`), tried in order. A hosted provider without a key is skipped. An HTTP error (a 429 rate limit, a 404 such as "This model is unavailable for free", a 5xx) or a timeout moves to the next entry. A 429 with a `Retry-After` of 10 s or less is waited out once first. A 401/403 skips that provider's remaining models, because the key is bad for all of them. An answer that is not valid JSON gets one repair retry on the same model; JSON wrapped in prose ("Here is the JSON: {...}") is cut to its outermost object first, so it needs no retry. Timeouts are per provider (`llm.TIMEOUT`: Groq 30 s, Gemini 45 s, OpenRouter 60 s; Ollama 60 s as a fallback, 240 s local-only), so one document waits at most the sum of the chain, then falls to regex. A PDF with no text layer is refused in `parse.pdf_pages` with "This PDF has no text layer (scanned image?)" before any call. Every attempt goes into `CALL_LOG` with provider, model, purpose, token counts, `ok` and the error text. When an answer comes after failures, its entry's `error` field says what it fell back from, for example `fell back after openrouter:nvidia/...:free 429`. Keys are never logged. "Local only" skips every hosted provider. If all providers fail, `LLMUnavailable` is raised.

**Ollama probe and timeouts.** Outside local-only mode, Ollama is the last fallback. Before calling it, `llm.ollama_up()` sends `GET http://127.0.0.1:11434/api/version` with a 1 s timeout, and Ollama is skipped if that fails. The skip is logged as an `ollama` entry ("no connection"), so the app can say Ollama is not running. The probe uses `127.0.0.1`, not `localhost`, because on the dev laptop `localhost` tried IPv6 `::1` first and hung. It uses `/api/version` and not `/api/tags` because `/api/tags` took 0.9–5 s on a running but idle server (measured with curl on 15 Dec 2026), and `/api/version` took 0.005 s. The Ollama call timeout is 60 s when Ollama is a fallback behind hosted providers, and 240 s in local-only mode. `ROUNDCHECK_OLLAMA_TIMEOUT` overrides the local-only value. The model is `ROUNDCHECK_OLLAMA_MODEL`, default `qwen3:4b`.

**Follow-up call** (`extract._repair_terms`). After the first `extract_terms` call, every answer goes through the quote and value check. Keys that need a second look are collected:
- the quote is not on any page word for word (dropped)
- the value cannot be read from the quote, or the quote reads a different value (dropped or re-read)
- a key the maths needs is missing after LLM + regex. For a priced round that is `investment_amount` and `pre_money_valuation`. For a SAFE it is `investment_amount` and `valuation_cap`.
- a key this instrument normally states is missing after LLM + regex (`extract.EXPECTED_KEYS`). Priced: `investment_amount`, `pre_money_valuation`, `liq_pref_multiple`, `participating`, `option_pool_post_pct`, `anti_dilution`, `board_seats_investor`. SAFE: `investment_amount`, `valuation_cap`, `discount`, `mfn`, `pro_rata`.

If any key is flagged, one more call is sent (purpose `follow-up`, logged as its own entry in the call log). It asks only for the flagged keys, with the reason for each, and sends only the pages the model cited or that contain a keyword for a flagged key (all pages when a key's keywords match no page). Its answers pass the same `_accept_term` gate, so a follow-up value needs a verbatim quote too; an answer for a key that was not asked is ignored. **Stop condition:** at most one follow-up call per document, so a term sheet costs at most 2 calls, whatever the follow-up returns. If it fails, the first answers are kept and a warning is added. Deck claims have no follow-up.

**Short quotes and table cells** (added 17 Dec). Free models often quote a table cell alone ("$28M", "12%", "1x"). Under 8 characters such a quote would match almost any page, so on its own it proves nothing. `_cell_line` accepts it only when (a) it is a whole token on a line of the page (so "$2" never matches inside "$24M", "1" never inside "1.5x") and (b) the same line, outside the cell, contains a word that names the key (`extract.KEY_LABELS`, the same keyword lists the follow-up already used, e.g. `pre[- ]?money|valuation` for the pre-money valuation; `CLAIM_LABELS` for deck metrics). The value is then checked against the cell alone (yes/no words for booleans, "none" for anti-dilution, numbers within 1 %), and the stored quote is the whole row. In a multi-column table the row holds every column, so the founder sees "Pre-money $24M $28M" and can tell which one was taken.

**Value check, other additions (17 Dec).** Number words count as numbers in a quote ("One times", "deux sièges"; not French "un/une", which are also the article). For vesting, "3 years" supports 36 months. A board count of 0 needs a negated seat ("will not take a seat"). For booleans no regex reads, the quote must name the key and contain a negation exactly when the value is false ("Participation: No."). None of these accept a value the quoted text does not state.

**Follow-up context (17 Dec).** For each key it asks again, the follow-up now lists up to three lines (table rows) that name the key ("lines that name it: p1: 'Pre-money $24M $28M'"), and tells the model a bare cell is fine when its row names the key.

**Background reading in the app** (`flow.Read`, added 18 Dec). When the files are accepted, the backend starts one daemon thread per document (term sheet, SAFE, deck), so reading overlaps with the guesses step. A thread writes only to its own `Read` object; the session takes the result over on a later request, so a dropped read cannot change anything. The guesses gate still holds: nothing read is shown before they are locked. The founder waits at most 45 s on a screen and can choose "read without AI" after 10 s; unfinished documents then fall back to regex with a notice. Start over, a mode change or a new key drops the running read, and a dropped read makes no further AI call. The what-if plan works the same way. Measured on 18 Dec 2026 with the free OpenRouter model on the sample, with 20 s spent on the guesses: 11.2 s and 3.1 s of waiting on the terms screen in two scripted runs (`eval/results_ai_wait_2026-12-18.json`). Tests: `tests/test_background_read.py`.

**Parallel reading in the eval scripts** (`extract.extract_many`, added 17 Dec). Documents of one analysis (term sheet, SAFE, deck) are independent, so `extract_many({"name": ("terms" | "claims", pages)}, ...)` reads them in a thread pool of `extract.MAX_WORKERS = 2` (free tiers: OpenRouter `:free` allows about 20 requests a minute, so 2 calls in flight stay far below it). Each worker writes to its own call log and warnings list; they are merged into the caller's `call_log` / `warnings` in input order after all finish, so no list is shared between threads and the log reads like a sequential run. Inside one document the first call and the follow-up stay sequential (the follow-up depends on the first answer). A worker's exception is re-raised to the caller. `scripts/eval_sample.py --workers N` measures it.

`extract.expected_missing(terms, instrument)` returns the normally-stated keys that are still missing after all of this, so the term-confirm step can tell the founder to check them.

**Cache policy.** The on-disk answer cache is off by default, because a cached answer is document text written to disk. It is on only with `use_cache=True` or `ROUNDCHECK_CACHE=1` (the eval scripts' `--cache` flag). The app sets `use_cache=True` only for the documents of the made-up sample company in hosted mode. `ROUNDCHECK_NO_CACHE=1` always turns it off. Entries go to `ROUNDCHECK_CACHE_DIR`, default `<tmp>/roundcheck-llm-cache`. A test checks that a default `chat_json` call writes no file.

**Regex fallback** (`extract.py`). If `LLMUnavailable` is raised, or the LLM leaves a term out, regex patterns fill the gap. Regex terms carry `source="regex"` and their own verbatim quote. That quote is the whole line holding the match, cut to its sentence, so the founder can see context such as "not applicable" next to "MFN". It is still a slice of the page text.

**Warnings.** `extract_terms` and `extract_claims` accept `warnings=[]` and append notes (text cut, no LLM answered, follow-up call failed). They still write `extract.LAST_WARNINGS` for older callers.

**Quote check.** An LLM quote that is not on any page (after whitespace is normalised) is dropped. A numeric value that does not appear in its own quote is re-read from the quote by regex. If that also fails, the term becomes `not_found`. For deck claims, a metric whose LLM quote was verified but whose value failed the check is not refilled by regex, so a bad value is not swapped for a different guess.

**Refuse paths.** These stop with a readable message, not a silent wrong number:

- A PDF with no text layer (a scan): `ValueError`, "OCR is not supported".
- An empty DOCX: `ValueError`.
- A SAFE with amount ≥ cap, a discount outside 0–1, or a SAFE holder with no as-converted shares in a priced round: `ValueError`.
- A pool target plus investor stake ≥ 100 %, or a non-positive pre-money, amount or burn: `ValueError`.
- A waterfall that cannot pay out the whole exit: `ValueError`.
- A deck claim with no matching model cell or term is not compared. `reconcile.unchecked` lists it so the app can say so.
- An upload that is empty, of the wrong type, over 20 MB or unreadable: `400` from the API with a plain message and a next step (`tests/test_api.py`, `test_bad_uploads_get_plain_messages`).
- A decision without a valid choice, accepting a non-standard clause or "deck is right" with a reason under 10 characters, or "deck is right" without a model cell like `Summary!C7`: `ValueError` from `session.add_decision`.

## Data shapes

All shared types are in `roundcheck/types.py`: `Term`, `Holder`, `RoundResult`, `Fact`, `Claim`, `Conflict`, `ClauseDiff` and `CallLog`. The module contract is in [CONTRACT.md](CONTRACT.md).
