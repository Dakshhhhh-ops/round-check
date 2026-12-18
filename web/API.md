# Round Check HTTP API (v1)

FastAPI backend for the React frontend. Same container serves `/api/*` and the built React app at `/`.
All logic lives in `roundcheck/`; the backend runs the wizard on top of it and enforces every founder checkpoint.
Pydantic models for every body below: `web/backend/schemas.py` (names in brackets). Implementation: `web/backend/main.py` (routes) and `web/backend/flow.py` (the wizard). Tests: `tests/test_api.py`.

## Conventions

- **Sessions.** `POST /api/sessions` returns a `session_id` (random UUID4). Every other call is under
  `/api/sessions/{sid}/...`. State lives in a Python dict in server memory, one entry per session.
  `shortcut: in-memory, single uvicorn worker, lost on restart, capped at 500 sessions (visits without files make room first, then quiet sample runs, never a founder's own files; else `503 busy`) and 2 h idle; move to Redis if this ever runs on more than one worker.`
  Uploaded bytes are parsed and dropped; only parsed pages/facts are kept.
- **Units.** Values are in the units of `roundcheck.types.TERM_KEYS`: money in EUR, percentages as fractions
  (`0.12` = 12 %), multiples as numbers (`1.0` = 1x), booleans, ints. The frontend formats them.
  Exit values are numbers (`20000000`), never strings like "€20M".
- **Steps and gates.** The wizard has 7 steps (index 0-6): files, guesses, terms, reveal, conflicts, clauses,
  report. Only steps 0-3 have a gate. Once the maths has run
  (reveal), conflicts, clauses, what-if and the report are all open (`unlocked_step` = 6) with zero decisions made.
  The frontend holds the current step; the server says how far the founder may go (`unlocked_step`) and
  why the next step is blocked (`blocked_reason`, e.g. "Lock your guesses first."). Every step endpoint also
  re-checks its own gate and answers `409 step_locked` when called early.
- **Notices.** Plain-English warnings collected during the session (AI fallback, prompt-injection text removed,
  model without metrics...). Returned in `GET /api/sessions/{sid}` (`notices`). The frontend refetches the session
  after every mutating call and shows new notices.
- **AI reads run in the background.** In hosted/local mode the server starts reading the term sheet, the SAFE and the
  deck, all at once, as soon as the files are accepted. No request waits for an AI model. While a result is not there
  yet, `GET .../terms`, `GET .../report` and `POST .../whatif/plan` answer `200` with [Reading] in place of the result:
  `{"status": "reading", "what": ["term sheet", "existing SAFE"], "elapsed_seconds": 12, "can_skip": true, "limit_seconds": 45}`.
  Ask again about once a second; the result itself has `"status": "ready"` (terms and report). `what` holds
  `term sheet`, `existing SAFE`, `deck` or `question`. `elapsed_seconds` counts from the first time this result was asked
  for. `can_skip` turns true after 10 s: offer "Don't wait, read without AI" (`POST .../read-without-ai`). The first
  request after 45 s of waiting (240 s in local mode) ends the wait by itself: finished documents keep their AI values, unfinished ones are
  read by pattern matching, and a notice says so. A stopped read makes no further AI call. No-LLM mode never reads in
  the background and never answers `reading`.
- **Disclaimer.** Every page shows: "Not legal or financial advice. Round Check shows facts and quotes; you decide."
  (also returned as `disclaimer` in the session snapshot).

## Errors [ErrorResponse]

Every non-2xx response has the same shape. `message` is written for the founder and never contains a traceback;
`next_step` tells them what to do. The server log keeps the traceback.

```json
{"error": {"code": "file_too_large",
           "message": "deck.pdf is 34 MB; the limit is 20 MB per file.",
           "next_step": "Save a smaller copy (for example without embedded images) and upload it again.",
           "details": {"file": "deck.pdf", "limit_mb": 20}}}
```

| HTTP | code | when |
|---|---|---|
| 400 | `bad_file` | empty file, wrong extension, unreadable / password-protected PDF, bad XLSX, cap-table CSV errors (row-level message from `session.parse_cap_table`), cap table with no `common` holder or 0 shares, a saved file that is damaged, from another version or does not replay |
| 400 | `file_too_large` | any file over 20 MB, a saved file included |
| 400 | `missing_file` | term sheet, model or cap table missing from the upload |
| 404 | `not_found` | unknown `/api/...` path |
| 404 | `session_not_found` | unknown or expired session id. next_step: "Start again with the sample company or your files. If you have a saved file, choose “Continue from a saved file”." |
| 409 | `step_locked` | step called before its gate opens; `message` is the gate text, e.g. "Lock your guesses first." |
| 409 | `still_reading` | confirming terms, deciding a conflict, `/conflicts` or a report download while that read is running |
| 409 | `already_locked` | files already read / guesses already locked / terms already confirmed |
| 409 | `stale_plan` | what-if run with a `plan_id` that is not the latest plan |
| 422 | `validation` | a required reason is missing, too short or reused (text from `session.validate_reason`), bad cell ref ("Name the model cell to fix, like Summary!C7."), unknown choice, guess out of range, term that still needs a tick (`details.unchecked`: labels with the file name), plan not confirmed or with no scenario, unknown decision subject |
| 422 | `validation` | the documents use different currencies (nothing is converted); `message` names each amount and its currency |
| 422 | `needs_input` | the maths needs a value: missing term ("The maths needs: Pre-money valuation (EUR). Go back to Confirm terms, re-open them and type the value from your document.") or a SAFE cap (`details.safe_cap_holders`) |
| 422 | `mode_unavailable` | `local` mode requested while Ollama is not running |
| 500 | `internal` | anything else: "Something went wrong on this step (KeyError). Your guesses and decisions are kept. Try again, switch on No-LLM mode, or start over with the sample." |

## Endpoints

### Health

`GET /api/health` → `200` [HealthResponse]
```json
{"status": "ok", "version": "1.0.0"}
```

### Session

`POST /api/sessions` (no body) → `201` [SessionSnapshot]. New session; mode defaults to `no_llm` when no hosted
key is configured on the server (environment variables), else `hosted`.

`GET /api/sessions/{sid}` → `200` [SessionSnapshot]
```json
{"session_id": "3f0c9a52-6a1e-4d6b-9a57-1f2b0c7e8d11",
 "unlocked_step": 3,
 "blocked_reason": "The maths has to run first.",
 "steps": ["Files", "Your guesses", "Confirm terms", "Reveal", "Conflicts", "Clauses", "Report"],
 "files": {"source": "sample company",
           "files": {"term": "term_sheet.pdf", "safe": "safe.pdf", "model": "model.xlsx", "deck": "deck.pdf", "cap": "cap_table.csv"},
           "term_pages": 3, "safe_pages": 1, "model_metrics": 6, "deck_pages": 8, "cap_holders": 4},
 "settings": {"mode": "no_llm", "ollama_available": false,
              "keys_present": {"groq": false, "gemini": false, "openrouter": false},
              "hosted_providers": [],
              "reading_mode": "No-LLM mode: documents are read by pattern matching on this server; no text goes to an AI model."},
 "notices": [],
 "ai_usage": {"calls": 0, "tokens": 0, "providers": ["none"], "cost_eur": 0},
 "disclaimer": "Not legal or financial advice. Round Check shows facts and quotes; you decide."}
```
`files` is `null` before step 0 is done. `unlocked_step` = highest step index the founder may open
(the first step whose gate is closed, or 6).

`POST /api/sessions/{sid}/sign` `{"answer": "yes"|"no"|"not_sure"}` → `201` `{"answer", "at"}`. Optional, on the report: "would you sign it
as it is?", asked again after the numbers. The first answer is the optional `would_sign` of `POST /guesses`. Both are in the report
(`sign_before`, `sign_after`) and in `log.json`.

`DELETE /api/sessions/{sid}` → `204`. "Start over" / "Use different files": drops everything; the frontend then
creates a new session.

### Save and finish later (`web/backend/saved.py`)

`GET /api/sessions/{sid}/save` → `application/json` attachment `round-check-saved.json`. `409 step_locked` before files
are loaded. `422 validation` when the file would be over 20 MB. AI answers that have already arrived are included; a read
that is still running, and a what-if question that was never calculated, are not.
```json
{"format": "round-check-save", "version": 1, "saved_at": "...", "created_at": "...", "mode": "no_llm",
 "docs": {"source": "your files", "files": {"term": "term_sheet.pdf", "...": "..."}, "term_pages": ["text of page 1", "..."],
          "safe_pages": [], "deck_pages": [], "facts": ["Fact"], "cap": ["Holder"], "safe_terms": {}},
 "terms": ["Term as read"], "safe_doc_terms": null, "claims": null, "ai_calls": [], "notices": [],
 "guesses": {"holder": "Founder A", "dilution_pts": 8, "payout_20m": 7500000, "runway_months": 18, "locked_at": "..."},
 "confirmed": {"documents": {"...": "body of POST /terms/confirm"}, "confirmed_at": "..."},
 "reveal": {"safe_caps": {}, "cash": null, "monthly_burn": null},
 "decisions": [{"kind": "clause", "subject": "Participation", "choice": "negotiate", "reason": "", "at": "...", "model_cell_to_fix": null}],
 "whatif": [{"after": 1, "question": "...", "plan": {"scenarios": ["..."], "problems": [], "source": "regex"}}],
 "feedback": null}
```
**The file contains the text of the founder's documents: keep it private.** It never holds an API key or the session id,
and no calculated result. `terms`, `claims`, `guesses`, `confirmed` and `reveal` are `null` until that step is done.

`POST /api/sessions/{sid}/resume` (`multipart/form-data`, field `file`, max 20 MB) → `200` [SessionSnapshot]; go to
`unlocked_step`. Only in a session without files (`409 already_locked` otherwise). The file is untrusted: it is validated,
then replayed through the same methods as the normal steps, so every gate applies and every number is calculated again.
The original `locked_at`, `confirmed_at` and decision times are kept. Anything wrong is `400 bad_file` (or
`file_too_large`) and the session stays empty and usable; nothing is half-restored. Nothing the file already holds is
read by AI again. A session saved with hosted AI off stays off after resuming.

### Settings (sidebar)

`PUT /api/sessions/{sid}/settings` [SettingsUpdate] → `200` [Settings]
```json
{"mode": "hosted", "keys": {"groq": "gsk_...", "gemini": null}}
```
- `mode`: `no_llm` | `hosted` (free hosted providers: Groq, Gemini, OpenRouter free models, Ollama as last fallback) |
  `local` (Ollama only, nothing leaves the machine). `local` is refused with `422 mode_unavailable` unless
  `llm.ollama_up()` is true; if Ollama stops later, the server switches to `no_llm` with a notice, never to `hosted`.
- `keys`: optional; a string sets the key for this session only, `""` clears it, `null`/absent leaves it unchanged.
  Keys are kept in memory for this session only, never logged, never returned: the response only says
  `keys_present`. Keys also come from env vars `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`.
- Response = `settings` object of the snapshot above. `hosted_providers` lists providers that have a key
  (names only, e.g. `["groq"]`).
- Changing the mode or a key while documents are being read drops that read and starts it again with the new setting
  (none in `no_llm`). Values already shown stay as they are.

The cap-table CSV may have an optional `seniority` column (a number; higher is paid first, empty = 0, equal = pari passu).

`GET /api/cap-template.csv` → `text/csv` attachment `cap_table_template.csv` (`CAP_TEMPLATE` in `flow.py`).

### Step 0: files

`POST /api/sessions/{sid}/sample` (no body) → `200` [FilesSummary]. Loads the 5 sample files from `sample/`
(read-only). `400 bad_file` with "Sample files are missing (...). Run `python sample/make_sample.py` once" if absent.

`POST /api/sessions/{sid}/files` — `multipart/form-data`, fields `term` (pdf/docx, required), `model` (xlsx,
required), `cap` (csv, required), `safe` (pdf/docx, optional: an existing SAFE that converts in this round),
`deck` (pdf, optional). Max 20 MB each, checked per file before parsing; a wrong extension is `400 bad_file` ("x.txt is not a PDF or DOCX file, which the term sheet needs."). → `200` [FilesSummary]
```json
{"source": "your files",
 "files": {"term": "term_sheet.pdf", "model": "model.xlsx", "cap": "cap_table.csv", "safe": "safe.pdf", "deck": "deck.pdf"},
 "term_pages": 3, "safe_pages": 1, "model_metrics": 6, "deck_pages": 8, "cap_holders": 4}
```
Both calls fail with `409 already_locked` if files were already read (start over instead). On success, the cap
table is written to the decision log; if the model had no metrics, a notice explains that cash and burn can be
typed on the Reveal step.

### Step 1: guesses (locked before any maths is shown)

`GET /api/sessions/{sid}/guesses` → `200` [GuessesView]. Before locking: the form data. After: the locked guesses.
```json
{"locked": null,
 "holders": [{"name": "Founder A", "ownership_pct": 45.0}, {"name": "Founder B", "ownership_pct": 45.0}],
 "default_holder": "Founder A",
 "example_values": {"dilution_pts": 10.0, "payout_20m": 5000000.0, "runway_months": 12.0}}
```
`holders` = cap-table holders with `cls == "common"`; ownership is fully diluted from the uploaded cap table.

`POST /api/sessions/{sid}/guesses` [GuessesLock] → `201` [LockedGuesses]
```json
{"holder": "Founder A", "dilution_pts": 10.0, "payout_20m": 5000000.0, "runway_months": 12.0}
```
```json
{"holder": "Founder A", "dilution_pts": 10.0, "payout_20m": 5000000.0, "runway_months": 12.0,
 "locked_at": "2026-12-18T09:14:03+00:00", "example_values": true,
 "example_note": "Your guesses were the example values, not your own, so these gaps say little about your intuition."}
```
`example_values` is computed by the server (all three equal the examples), not sent by the client.
Second call → `409 already_locked`. `holder` must be a common holder (`422`). Range checks from `session.lock_guesses`.

### Step 2: confirm terms (each value checked against its verbatim quote)

`GET /api/sessions/{sid}/terms` → `200` [TermsView | Reading]. `409 step_locked` until the guesses are locked, even if
the reading is finished. Later calls return the cached result. Prompt-injection text found in a page is cut before reading and
reported as a notice ("Term sheet: page 2: removed text that reads like an instruction to an AI, not a term (...).
Check this page yourself.").
```json
{"status": "ready", "confirmed": false,
 "missing": [],
 "documents": [
  {"doc": "term", "filename": "term_sheet.pdf", "title": "From the term sheet (term_sheet.pdf)",
   "groups": [
    {"name": "Price and amount", "terms": [
      {"key": "investment_amount", "label": "Investment amount (EUR)", "input": "money", "options": null,
       "value": 2000000.0, "quote": "Amount Raised: The Investors will invest EUR 2,000,000 in aggregate.",
       "page": 1, "status": "found", "source": "regex", "source_label": "pattern matching",
       "document_tick_ok": true, "moves_numbers": true, "safe_only": false, "glossary": null},
      {"key": "valuation_cap", "label": "SAFE valuation cap (EUR)", "input": "money", "options": null,
       "value": null, "quote": "", "page": null, "status": "not_found", "source": "regex",
       "source_label": "pattern matching", "document_tick_ok": false, "moves_numbers": false, "safe_only": true, "glossary": null}]},
    {"name": "Preference", "terms": [
      {"key": "participating", "label": "Participating preferred", "input": "bool", "options": null,
       "value": true, "quote": "After that, the Preferred participates with the Ordinary Shares on an as-converted basis.",
       "page": 2, "status": "found", "source": "regex", "source_label": "pattern matching",
       "document_tick_ok": false, "moves_numbers": true, "safe_only": false,
       "glossary": "Participation: after taking its preference, a participating investor also shares in what is left, as if it held ordinary shares too."}]}]},
  {"doc": "safe", "filename": "safe.pdf", "title": "From the existing SAFE (safe.pdf)", "groups": ["..."]}],
 "confirmed_terms": null}
```
- `input`: `choice` (with `options` `[{"value": "priced", "label": "Priced round"}, ...]`), `bool`, `int`, `pct`
  (fraction), `mult`, `money`.
- `document_tick_ok` = `flow.clean()`: status found, quote present, value present, and not a yes/no or category
  that pattern matching inferred from a keyword. These terms, if left unchanged, are covered by that document's one
  tick: "I compared these N values with their quotes".
- `moves_numbers`: the maths or a clause cost line reads this term. **A card needs its own tick only when
  `moves_numbers && (!document_tick_ok || the founder edited it)`.** An uncertain card that moves no number (pro rata,
  MFN, board seats, vesting...) never blocks; show it as "not checked" and let the founder tick it if they want.
  `moves_numbers` is computed for the extracted values. If the founder changes `instrument` or `participating`, the
  server works it out again on confirm: use `details.unchecked` from the 422 to show what is still open.
- `note`: why a value found by the reader still needs the founder's eye (a pool stated on the pre-money and restated
  post-money, a currency other than the euro), else `""`. A card with a note never gets the document tick.
- `senior_to_existing` appears only when the term sheet says it and the cap table has earlier investors.
- `groups` is only a layout for the cards; there is no tick per group.
- `safe_only` (valuation cap, discount, MFN): when the instrument the founder sets is `priced` and the term was not
  found, the frontend shows it as "N/A for a priced round" and does not need a tick.
- `missing`: labels of terms the document seems to state but extraction did not find (`extract.expected_missing`).
- The existing-SAFE document only shows `SAFE_KEYS` (instrument, amount, cap, discount, pro rata, MFN).
- After confirming, `confirmed: true` and `confirmed_terms` = rows `{document, key, label, value, status, page, checked_by}`.

`POST /api/sessions/{sid}/read-without-ai` [ReadWithoutAi] → `204`. Body `{"what": "terms" | "deck" | "plan"}`: stop waiting
for that group, then GET again. Does nothing when nothing is being read.

`POST /api/sessions/{sid}/terms/confirm` [TermsConfirm] → `200` [TermsView with confirmed=true]
```json
{"documents": {
  "term": {"values": {"instrument": {"value": "priced"}, "investment_amount": {"value": 2000000.0},
                      "valuation_cap": {"value": null, "not_in_document": false},
                      "participating": {"value": true}, "mfn": {"value": null, "not_in_document": true},
                      "...": {}},
           "document_tick": true,
           "own_ticks": ["instrument", "participating", "anti_dilution"]},
  "safe": {"values": {"...": {}}, "document_tick": true, "own_ticks": []}}}
```
Server rules: friction sits where money or uncertainty is. `422 validation` with `details.unchecked` (labels) and
"N of M terms reviewed: ..." until every blocking term is covered. Per term, `checked_by` (in the rows and the log) is:

| `checked_by` | when |
|---|---|
| `document tick` | clean, unchanged value and that document's `document_tick` is true |
| `own tick` | key is in `own_ticks` and has a value or `not_in_document: true` |
| `n/a for a priced round` | `safe_only`, not found, instrument is `priced` |
| `typed by the founder` | changed value that moves no number, no tick |
| `not checked by the founder` | uncertain, unchanged, moves no number, no tick: not blocking, listed in the report |

Blocking: a clean term with neither the document tick nor its own tick, and an uncertain or edited term with
`moves_numbers` and no own tick. A document tick never covers an uncertain or edited value, and there is no tick
across documents. `status` becomes `confirmed` (unchanged), `edited` (source becomes `founder`) or `not_found`; a term
nobody checked keeps its `found` / `not_found` status.

`POST /api/sessions/{sid}/terms/reopen` → `200` [TermsView]. Clears the confirmed terms, the maths, conflicts,
clauses, what-if and **all decisions**. Extracted values are kept.

### Step 3: reveal (guess vs maths)

`POST /api/sessions/{sid}/reveal` [RevealRequest] → `200` [RevealResponse]. Runs the round maths on the confirmed
terms (deterministic, no AI). Body is optional:
```json
{"safe_caps": {"Angel 1": 6000000}, "cash": null, "monthly_burn": null, "cash_cell": null, "monthly_burn_cell": null}
```
- `safe_caps`: only needed for a cap-table SAFE holder with 0 shares whose cap is neither in the cap table nor in an
  existing SAFE document; otherwise `422 needs_input` with `details.safe_cap_holders: ["Angel 1"]`.
- `cash` / `monthly_burn`: only used when the model did not contain them, or has more than one value for them (below);
  without them runway is `null` (`runway.missing: ["cash"]`).
- **More than one value in the model.** When rows or columns disagree and the model does not say which column is today,
  `runway.choices` lists every plausible cell and runway stays `null` until the founder picks. Send `cash_cell` /
  `monthly_burn_cell` with a candidate's `cell`, or type another number in `cash` / `monthly_burn`. `422 validation` for a
  cell that is not a candidate. The pick is kept in the session, replaces the model value everywhere (runway,
  deck vs model) and is written to the log (`model_values`); until then that value is left out of the deck-vs-model check.
  Picking again is allowed and marks earlier decisions on Cash, Monthly burn or Runway conflicts as superseded.
  ```json
  {"metric": "cash", "chosen_cell": null, "candidates": [
    {"value": 1100000.0, "cell": "Summary!B2", "label": "Cash", "column": "Jan", "sheet": "Summary", "currency": "EUR"}, "..."]}
  ```
- Re-posting re-runs the maths and overwrites the reveal; it does not touch decisions.

Response (sample company, priced round, Angel 1 SAFE converting, No-LLM):
```json
{"instrument": "priced", "holder": "Founder A",
 "far_count": 3, "example_note": "Your guesses were the example values, not your own, so these gaps say little about your intuition.",
 "gaps": [
  {"metric": "dilution_pts", "label": "Your dilution", "unit": "pts", "guess": 10.0, "maths": 12.57,
   "gap": -2.57, "off_rel": 0.2, "far_off": true, "matches": false,
   "main_driver": "the option-pool top-up", "driver_share": 2.07,
   "parts": [{"term": "the new investor's stake", "moves": 9.0, "share_of_gap": 0.0}, "..."]},
  {"metric": "payout_20m", "label": "Your payout at a €20M exit", "unit": "EUR", "guess": 5000000.0,
   "maths": 6677419.0, "gap": -1677419.0, "off_rel": 0.25, "far_off": true, "matches": false,
   "main_driver": null, "driver_share": 0.0, "parts": ["..."]},
  {"metric": "runway_months", "label": "Runway after the round", "unit": "months", "guess": 12.0, "maths": 31.0,
   "gap": -19.0, "off_rel": 0.61, "far_off": true, "matches": false,
   "main_driver": "the cash already in the bank", "driver_share": 11.0, "parts": ["..."]}],
 "assumptions": ["Angel 1's SAFE (€250,000, cap €6,000,000, discount 20%, from the cap table) converts in this round."],
 "ownership": [
  {"holder": "Founder A", "before_pct": 45.0, "after_pct": 32.43, "change_pts": -12.57},
  {"holder": "Founder B", "before_pct": 45.0, "after_pct": 32.43, "change_pts": -12.57},
  {"holder": "ESOP", "before_pct": 10.0, "after_pct": 12.0, "change_pts": 2.0},
  {"holder": "Angel 1", "before_pct": 0.0, "after_pct": 3.13, "change_pts": 3.13},
  {"holder": "Investor 1", "before_pct": 0.0, "after_pct": 20.0, "change_pts": 20.0}],
 "waterfall": {"exits": [2000000, 5000000, 10000000, 20000000, 50000000],
   "rows": [
    {"exit": 2000000, "payouts": {"Founder A": 0, "Founder B": 0, "ESOP": 0, "Angel 1": 222222, "Investor 1": 1777778}},
    {"exit": 20000000, "payouts": {"Founder A": 6677419, "Founder B": 6677419, "ESOP": 0, "Angel 1": 645161, "Investor 1": 6000000}},
    "..."]},
 "runway": {"cash": 1100000.0, "monthly_burn": 100000.0, "amount": 2000000.0, "months": 31.0,
            "new_money_months": 20.0, "cells": ["Cash: Summary!B2", "Monthly burn: Summary!B3"], "missing": [], "choices": [], "other_currency": []},
 "price_per_share": 0.7207, "new_pool_shares": 664962,
 "notes": ["Investor stake = 2,000,000 / (8,000,000 + 2,000,000) = 20.00 % of post-money.", "..."],
 "modelling_choices": "text after 'Modelling choices' in the maths module docstring",
 "glossary": {"option_pool_post_pct": "Pool top-up: options for future hires are created before the new money comes in, so only the existing holders are diluted by them."}}
```
`runway.other_currency`: `{metric, model, terms}` for cash or burn read in another currency than the terms. It is left out of the
runway until the founder types the converted amount (`cash` / `monthly_burn` in the request). Nothing is converted.
`off_rel` = |guess - maths| / |maths|; `far_off` = `round(off_rel, 2) >= 0.2`. Driver attribution failing never
fails the reveal (drivers become `null`). The response is also written to the log (`maths`, `guess_gaps`).

### Step 4: conflicts (deck vs model)

`GET /api/sessions/{sid}/conflicts` → `200` [ConflictsView]. Reconciles the deck claims
with the model; cached after. `409 still_reading` while the deck is being read. Optional page: the same items are in the report's `open_points`. No deck → `deck_uploaded: false`, `items: []`.
```json
{"deck_uploaded": true, "not_checked": [],
 "choices": [{"value": "deck_right", "label": "Deck is right", "reason_required": true, "cell_required": true},
             {"value": "model_right", "label": "Model is right", "reason_required": false, "cell_required": false},
             {"value": "fix_both", "label": "Both need fixing", "reason_required": false, "cell_required": false}],
 "items": [
  {"subject": "Runway", "metric": "runway_months", "label": "Runway", "severity": "high",
   "severity_label": "more than 20 % apart",
   "deck_value": 18.0, "deck_quote": "Raising €2.5M for 18 months of runway", "deck_page": 8,
   "model_value": 31.0, "model_cell": "Summary!B2,Summary!B3",
   "explanation": "Deck p.8 says 18 (...). Model: (cash 1,100,000 (Summary!B2) + net raise 2,000,000 (term sheet p.1)) / burn 100,000 (Summary!B3) = 31.0 months. Difference 41.9%.",
   "context": "Deck-implied monthly burn: (cash 1,200,000 + raise 2,500,000) / 18 months = 205,556; ...",
   "basis_differs": true, "decision": null},
  {"subject": "ARR", "metric": "arr", "label": "ARR", "severity": "high", "severity_label": "more than 20 % apart",
   "deck_value": 600000.0, "deck_quote": "ARR of €600k", "deck_page": 4, "model_value": 456000.0,
   "model_cell": "Summary!B5", "explanation": "...", "context": "", "basis_differs": false,
   "decision": {"subject": "ARR", "choice": "model_right", "choice_label": "Model is right",
                "reason": "The deck used a forecast, the model has booked ARR.", "at": "2026-12-18T09:20:11+00:00"}}],
 "decided": 1, "total": 5}
```
`subject` = metric label, suffixed " (2)" etc. when two items share a label (same rule as `decision_cards`).

`POST /api/sessions/{sid}/conflicts/decide` [ConflictDecide] → `201` [Decision]. One item per call, no decide-all.
```json
{"subject": "Runway", "choice": "deck_right", "reason": "The model still uses last quarter's burn.", "model_cell_to_fix": "Summary!B3"}
```
Choices in both decide endpoints carry `reason_required` and `cell_required`:

| Choice | Reason | Model cell |
|---|---|---|
| conflict `deck_right` | required (10+ characters, not a copy of another item's reason) | required (`Summary!C7`) |
| clause `accept` (the clause departs from the standard) | required, same rule | - |
| every other choice, what-if included | optional: send `""` or leave it out; stored as `""` | - |

Never prefill a reason. Deciding the same item again replaces the decision (`201`): the earlier entry stays in
`log.json` with `superseded_at`, and everything else shows only the latest. Unknown subject → `422`.
The decision stores deck quote/page, model cell, both values and context.

### Step 5: clauses vs public standards

`GET /api/sessions/{sid}/clauses` → `200` [ClausesView]. Optional page, same items as `open_points`. Needs the reveal (step 3) done: cost lines re-run the same
maths with the public-standard term swapped in. Existing-SAFE clauses carry the suffix " (existing SAFE)".
```json
{"choices": [{"value": "accept", "label": "Accept", "reason_required": true, "cell_required": false},
             {"value": "negotiate", "label": "Negotiate", "reason_required": false, "cell_required": false},
             {"value": "ask_lawyer", "label": "Ask a lawyer", "reason_required": false, "cell_required": false}],
 "matching": [
  {"clause": "Liquidation preference", "page": 2, "what_changes": "Investor is paid 1x its investment (2.0M) before common holders receive anything.",
   "glossary": "Liquidation preference: in a sale, the investor gets this multiple of its money back before founders and staff get anything."}],
 "differing": [
  {"subject": "Participation", "clause": "Participation",
   "standard": "Standard preferred is non-participating. ...",
   "standard_source": "https://feld.com/archives/2005/01/term-sheet-liquidation-preference/",
   "found_quote": "After that, the Preferred participates with the Ordinary Shares on an as-converted basis.",
   "page": 2, "what_changes": "Investor receives its 2.0M back and also shares in the remainder until it has received 6.0M (3x); ...",
   "cost": "With the standard 1x non-participating preference, Founder A would receive the same at a EUR 2M exit, EUR 324,039 more at a EUR 5M exit, EUR 737,118 more at a EUR 10M exit, EUR 693,758 more at a EUR 20M exit and the same at a EUR 50M exit; Founder A's ownership: unchanged.",
   "cost_20m": 693758.0, "glossary": "Participation: ...", "decision": null}],
 "decided": 0, "total": 2}
```
`cost` is `""` and `cost_20m` `null` when not modelled. The anti-dilution cost is a down-round scenario and its
`cost_20m` is always `null` (kept out of the report total).

`matching` clauses are for information only: there is nothing to acknowledge.

`POST /api/sessions/{sid}/clauses/decide` [ClauseDecide] → `201` [Decision]
```json
{"subject": "Participation", "choice": "negotiate", "reason": "Capped participation costs us 694k at a 20M exit."}
```
Reason rule: see the table under conflicts. Stores quote, page, what_changes, source, cost.

### Step 6a: what-if negotiation agent (on the report step)

`POST /api/sessions/{sid}/whatif/plan` [WhatIfAsk] → `200` [WhatIfPlan | Reading]. After `reading`, poll
`GET .../whatif`. A new question stops an unanswered one. The model (or pattern matching in No-LLM
mode) only turns the question into term changes; every change quotes the founder's own words. No numbers yet.
```json
{"question": "What if participation is capped at 2x, or 1x non-participating?"}
```
```json
{"plan_id": 1, "source": "regex", "source_label": "pattern matching",
 "scenarios": [
  {"name": "What if participation is capped at 2x,", "changes": [
    {"key": "participation_cap_multiple", "value": 2.0, "description": "Participation cap: 2x", "from_question": "participation is capped at 2x"}]},
  {"name": "1x non-participating?", "changes": [
    {"key": "participating", "value": false, "description": "No participation", "from_question": "non-participating"},
    {"key": "participation_cap_multiple", "value": null, "description": "Participation cap: none (uncapped)", "from_question": "non-participating"},
    {"key": "liq_pref_multiple", "value": 1.0, "description": "Liquidation preference: 1x", "from_question": "1x non-participating"}]}],
 "problems": [],
 "placeholder": "What if participation is capped at 2x, or 1x non-participating?"}
```
`source`: `llm` | `llm+repair` | `regex` (labels "AI model", "AI model, after one self-correction", "pattern
matching"). A new plan replaces the old one and clears its results.

`POST /api/sessions/{sid}/whatif/run` [WhatIfRun] → `200` [WhatIfResults]. The founder must confirm the plan first.
```json
{"plan_id": 1, "confirmed": true}
```
`confirmed` must be `true` (`422` "Tick 'These are the changes I meant' first."); `plan_id` must be the latest
(`409 stale_plan`). Runs the reveal maths once per scenario.
```json
{"holder": "Founder A", "base_ownership": 0.3243, "exits": [2000000, 5000000, 10000000, 20000000, 50000000],
 "rows": [
  {"name": "1x non-participating?", "changes": ["No participation", "Liquidation preference: 1x"],
   "ownership": 0.3243, "ownership_delta_pts": 0.0,
   "payout_deltas": [{"exit": 2000000, "delta": 0.0}, {"exit": 5000000, "delta": 324038.88}, {"exit": 20000000, "delta": 693757.86}, "..."],
   "effect": "No participation; ... Founder A: ownership 32.4% (+0.00 pts); payout EUR +0 at a EUR 2M exit, ...",
   "error": null, "decision": null}]}
```
**Goals.** A question can also state a result: "I want at least €7.3M if we sell for €20M, and the investor won't move on the
valuation." The plan then has no scenarios but a `goal`:
```json
{"text": "Founder A takes home at least €7,300,000 if the company sells for €20,000,000", "metric": "payout", "target": 7300000,
 "exit": 20000000, "exit_assumed": false, "keep": ["Pre-money valuation"], "search": null}
```
`metric`: `payout` (EUR at `exit`) | `ownership` (a fraction after the round, `exit` null). `exit_assumed`: no sale price was given, so
€20M is used. `POST /whatif/run` confirms it and starts the search: `200` [WhatIfResults | Reading]; after `reading`, poll
`GET .../whatif`. Then `results` holds one row per package and `goal.search` is
`{"found_by": "agent"|"fixed", "start", "already", "reached", "best", "steps": [{"why", "tries": [{"changes", "value", "reached", "refused"}]}],
"values", "runway", "runway_now"}`. Every number in it comes from code.

A scenario that cannot be calculated has `error` set and the others still run.

`GET /api/sessions/{sid}/whatif` → `200` [WhatIfState]: `{"plan": WhatIfPlan|null, "results": WhatIfResults|null, "reading": Reading|null}`
(so a page reload keeps the agent's state).

`POST /api/sessions/{sid}/whatif/decide` [WhatIfDecide] → `201` [Decision]. Optional: add a computed scenario to the
negotiate list. `choice`: `propose` | `keep_in_mind` | `drop` (take it off the list again); the reason is optional. `subject` is a
scenario name, or the `subject` of a row from `/whatif/sensitivity`. Stores changes, effect line and question.
```json
{"subject": "1x non-participating?", "choice": "propose", "reason": "Standard seed terms; the 5-10M exits matter most."}
```

`GET /api/sessions/{sid}/whatif/sensitivity` → `200` [SensitivityView]. One fixed move per term at a €20M exit,
sorted by impact, with the holder's payout at 51 sale prices (`exits`) under the current terms (`base`) and under the
changed term (`payouts`). Facts, not advice.
```json
{"holder": "Founder A", "exit": 20000000, "exits": [0, 1000000, "..."], "base": [0.0, 0.0, "..."],
 "rows": [{"name": "Non-participating", "subject": "Counter-offer: Non-participating", "payout_delta": 693757.86,
           "ownership_delta_pts": 0.0, "payouts": [0.0, 0.0, "..."], "decision": null}, "..."]}
```

`GET /api/sessions/{sid}/documents/{doc}/pages/{number}` → `200` [DocumentPage]. `doc`: `term` | `safe` | `deck`. The page
text the quotes were checked against, open once the guesses are locked. The browser marks the quote itself, so no document
text is ever part of a URL. Errors: `404 page_not_found`.
```json
{"filename": "term_sheet.pdf", "page": 1, "pages": 1, "text": "..."}
```

### Step 6: report

`GET /api/sessions/{sid}/report` → `200` [ReportView | Reading]. Opens as soon as the reveal has run; no decision is
needed. Answers `reading` while the deck is being read.
```json
{"status": "ready", "holder": "Founder A",
 "summary": {"dilution_pts": 12.57, "payout_20m": 6677419.0, "runway_months": 31.0,
             "conflicts": 5, "differing_clauses": 2,
             "standard_terms_delta_20m": 693758.0, "costed_clauses": 1, "not_costed": ["Option pool"],
             "example_note": "Your guesses were the example values, not your own, so these gaps say little about your intuition."},
 "guess_gaps": [{"metric": "Dilution", "unit": "pts", "guess": 10.0, "maths": 12.57, "gap": -2.57, "gap_rel": -0.2045,
                 "main_driver": "the option-pool top-up"}, "..."],
 "open_points": [
   {"kind": "clause", "subject": "Participation", "impact_20m": 693758.0, "status": "not decided yet",
    "choices": ["as in GET /clauses"], "conflict": null, "clause": {"...": "one item of GET /clauses differing"}},
   {"kind": "conflict", "subject": "Runway", "impact_20m": null, "status": "decided",
    "choices": ["as in GET /conflicts"], "conflict": {"...": "one item of GET /conflicts, with its decision"}, "clause": null}],
 "unchecked_terms": [{"document": "term_sheet.pdf", "key": "pro_rata", "label": "Pro-rata rights", "value": true,
                      "status": "found", "page": 2, "checked_by": "not checked by the founder"}],
 "decisions": [{"type": "Clause", "item": "Participation", "choice": "Negotiate",
                "reason": "Capped participation costs us 694k at a 20M exit.", "at": "2026-12-18T09:31:40+00:00"}],
 "negotiate_markdown": "# Round Check: negotiate list\n\nGenerated ...",
 "ai_calls": [{"provider": "groq", "model": "openai/gpt-oss-120b", "purpose": "terms", "prompt_tokens": 2310,
               "completion_tokens": 402, "ok": true, "error": ""}],
 "decision_count": 8,
 "not_included": [{"title": "Cumulative dividends", "quote": "...", "page": 2, "can_change_payout": true}],
 "measured": {"clock": "server time, UTC", "started_at": "2026-12-18T09:12:40+00:00",
              "report_reached_at": "2026-12-18T09:31:55+00:00", "founder_minutes": 19.25,
              "steps": [{"step": "Files", "opened_at": "2026-12-18T09:12:01+00:00", "completed_at": "2026-12-18T09:12:40+00:00", "minutes": 0.65},
                        {"step": "Your guesses", "opened_at": "...", "completed_at": "...", "minutes": 1.9}, "..."],
              "actions": {"guesses_locked": 1, "term_document_ticks": 2, "term_own_ticks": 3, "term_values_edited": 0,
                          "decisions_conflict": 5, "decisions_clause": 4, "decisions_rejected": 1,
                          "reveal_runs": 1, "whatif_questions": 1, "whatif_runs": 1},
              "founder_actions": 17, "mode": "no_llm", "source": "sample company", "ai_calls": 0, "resumed": false,
              "note": "founder_minutes runs from the files being read to the report first opening. ..."},
 "feedback": null}
```

`open_points` merges every conflict and every differing clause. Clauses with a cost at the €20M exit come first, largest
absolute `impact_20m` first (+ = the founder would get this much more with the standard term), then the conflicts, then
clauses without a cost. Post a choice to `/conflicts/decide` or `/clauses/decide` by `kind`, then refetch the report. An
undecided point is never treated as accepted: it says "not decided yet" here, in the markdown ("Not decided yet") and in
`log.json`.
`not_included`: term-sheet clauses the maths does not use, found with fixed patterns (`extract.not_included`).
`can_change_payout: true` = it could move the numbers above; the UI lists those first and the markdown names them all.
`unchecked_terms`: terms with `checked_by` = "not checked by the founder" that have a value or were not found.

`measured` is the built-in timer. The server stamps each step the first time it is opened and the first time it is
done. Steps: Files, Your guesses, Confirm terms, Reveal (done when the report, conflicts or clauses are first opened, so
its minutes are reading time), Open points (done when every point has a decision; `null` while some are open) and
Report (done when feedback is sent). A step opened without a GET starts at the previous step's end.
`founder_minutes` = report first opened − files read: the time to a complete answer, not to every decision. `actions`
counts what the server sees, refused inputs included (`decisions_rejected`, `term_confirm_rejected`, `uploads_rejected`,
`guesses_rejected`). `founder_actions` is the sum of guesses_locked, term ticks/edits/not-in-document marks, decisions,
what-if questions and runs, and values picked from the model. After `POST /resume`, `resumed` is true, every time is `null` (the server cannot know how long
the founder worked) and `actions` includes the replayed ones. Nothing here leaves the session: there is no server-side aggregation.
`decisions` = `session.decisions_table` (the latest decision per conflict or clause). What-if entries are in the markdown
and the log.
`ai_calls` is empty in No-LLM mode ("No AI calls were made in this session: values were read by pattern matching.").

`POST /api/sessions/{sid}/feedback` [FeedbackIn] → `201` [Feedback]. Optional, after the report (`409 step_locked`
before). Five questions for the founder; stored in this session and its `log.json` only, never aggregated on the server.
Sending again replaces the earlier answer.
```json
{"manual_minutes_estimate": 90, "changed_a_decision": "not_sure", "would_pay_eur_per_round": null,
 "role": "student", "comment": ""}
```
`changed_a_decision`: `yes` | `no` | `not_sure`; `role`: `founder` | `ex_founder` | `student` | `other`; `comment` at most
500 characters (ask for no names); numbers ≥ 0 or null. Response adds `submitted_at`.

`GET /api/sessions/{sid}/report/negotiate.md` → `text/markdown` attachment `round-check-negotiate-list.md`
(`session.negotiate_markdown`).

`GET /api/sessions/{sid}/report/log.json` → `application/json` attachment `round-check-decision-log.json`: the full log
(`created_at, files, cap_table, guesses, terms, document_ticks, maths, guess_gaps, not_checked, decisions`), `open_points`
(`kind, subject, impact_20m, status`) plus
`measured`, `feedback`, `ai_calls`, `notices`, `disclaimer`, `exported_at`, serialised with `session.to_json`. Never contains API keys.

## Human-judgment guarantees (server-enforced, not just UI)

| Guarantee | Where |
|---|---|
| Guesses locked before any maths is shown; never editable | `POST /guesses` 409 on repeat; `/reveal` 409 until locked |
| Example guesses flagged if kept | server sets `example_values`; reveal, report and markdown show the note |
| A tick where money or uncertainty is: every uncertain term that moves a number; one tick per document for its clean values | `POST /terms/confirm` coverage rule |
| No approve-all anywhere | no tick across documents; one decision per request; undecided points stay "not decided yet" |
| Terms nobody checked are labelled | `checked_by` in the log, `unchecked_terms` in the report, a section in the markdown |
| Written reason for the risky direction (accept a departing clause, deck is right), not reused | `session.add_decision` → `validate_reason` |
| Deck-is-right needs the model cell to fix | `validate_cell_ref` |
| Changing a decision keeps the earlier one in the log | `superseded_at` in `log.json` |
| What-if plan confirmed by the founder before maths runs | `POST /whatif/run` needs `confirmed: true` + latest `plan_id` |
| AI never produces a number | maths only in `roundcheck.maths` via `compute`; what-if plan only proposes changes |
| No-LLM default without a key; Ollama only when running | session creation; `PUT /settings` |
| Plain-English errors, size limit, injection warnings | error shape; 20 MB check; notices |
| Keys never returned or logged | `keys_present` only |
