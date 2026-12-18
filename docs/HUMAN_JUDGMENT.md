# Human judgment by design

Round Check finds, quotes and computes. The founder decides. **Friction sits where money or uncertainty is.** The founder gets the full answer first. The app asks for a tick where a value is uncertain and moves a number, and for a written reason where the choice is risky: accepting a clause that departs from the standard, or saying the deck is right and the model is wrong. Everything else is one click, or no click. What nobody checked or decided is labelled that way and never treated as accepted.

## Per step

| Step | The agent does | The founder decides | Why |
|---|---|---|---|
| 0. Inputs | Loads the sample or the uploads. Offers "local only (Ollama)" and No-LLM mode. | Which documents to use, and whether text may go to a hosted free model. | Only the founder knows how sensitive the documents are. |
| 1. Guesses | Fills the three boxes with editable example values (10 pts, EUR 5M, 12 months), labelled "change them to your own guess", so the form is never blank. Stores the locked guesses with a timestamp, and whether they were still the examples, before any maths runs. | Their own dilution, payout at a 20M exit, and runway. | See "Guess before reveal" below. |
| 2. Confirm terms | Extracts each term with a quote and page. Marks anything it could not support as not found, and warns when a term the document seems to state was not found. Adds a one-line plain-English explanation to the harder terms. | One tick per document: "I compared these values with their quotes". One own tick for each term that is both uncertain (read from a keyword, not found, or edited) and read by the maths or a clause cost line. | One wrong term (a cap, a participation clause) changes every payout. A misread board-seat count changes none of them, so it does not block; the report labels it "not checked by the founder". |
| 3. Reveal | Runs the maths in plain Python and shows each step. Puts each guess next to its result with the gap, and names the term that explains most of the gap. | What the gap between guess and maths means for them. | The numbers are facts. What they mean depends on the founder's plans. |
| 4. Conflicts (open points) | Lists deck claims more than 5 % from the model, with the deck quote, the model cell and the arithmetic. For runway it also shows the burn the deck's months imply, (cash + raise) / deck months, next to the model's burn, and labels the card "basis differs" when the raise or the burn base differ. | For each conflict: "model is right" or "fix both" (one click), or "deck is right" (must give a reason and name the model cell to fix). Now or later. | Either document can be the wrong one. Only the founder knows which number is current. |
| 5. Clauses (open points) | Shows each clause next to a public standard with its source link, and states what the clause does in neutral words. For a differing clause it re-runs the maths with the standard term and states the change in the founder's payout at each exit (2M, 5M, 10M, 20M, 50M) and in ownership points. | For each differing clause: negotiate or ask a lawyer (one click), or accept (with a reason). Now or later. | Whether a term is worth a fight depends on leverage, the relationship and the alternatives. Software cannot see those. |
| 6a. What if | Turns the founder's question into term changes, each tied to their words, and lists what it could not model. Runs the maths per scenario and a one-change-at-a-time sensitivity table. | Whether the reading is what they meant (one tick before anything runs), and whether a scenario goes on the negotiate list as a proposal or a fallback. | The agent can misread a question. The founder knows which trade-offs they would actually offer. |
| 6. Report | Opens as soon as the maths has run, with no decision made. Starts with a one-screen summary, then lists the open points, costliest clause at a 20M exit first. Undecided points say "not decided yet" in the report, the negotiate list and the log. Writes the negotiate list, the decision log and the call log. | Which points to decide, what to send, and to whom. | The founder owns the conversation with the investor and the lawyer. |

## Every checkpoint

1. **Guess lock** (step 1): three numbers, locked with a timestamp, cannot be edited. The boxes start with example values; locking them is still a required click, and the log records `example_values: true` when the founder did not change them. In that case the reveal, the report summary and the negotiate list's calibration section say "guesses were the example values, not your own".
2. **Document tick** (step 2): one tick per document for the values whose quote checked out cleanly and that the founder has not changed. Each value is shown with its quote and page. There is no tick across documents.
3. **Own tick** (step 2): one per term that is uncertain *and* moves a number. Uncertain means a yes/no or category that pattern matching read from a keyword (a nearby "not" can flip it), a value that was not found, or a value the founder edited. The list of terms that move a number comes from what the maths and the cost lines read (`Session.money_keys`), and a test changes every other term and checks that no number moves. On the sample these are the instrument, the participation and the anti-dilution. A document tick never covers them, and the maths does not run without them.
4. **Risky decisions** (open points): accepting a clause that departs from the standard needs a written reason. "Deck is right" needs a reason and the model cell to fix. The other choices take one click.
5. **What-if reading** (step 6a): the "Run the maths" button stays disabled until the founder ticks "These are the changes I meant". This step is optional.
6. **Gates**: files, guesses, terms and the maths open in that order, and the server answers `409 step_locked` to anything earlier (`Session.gate()` in `web/backend/flow.py`), so the gates hold even if the browser is bypassed. After the maths, everything is open.

Not checkpoints any more: uncertain terms that move no number, a reason on every decision, the acknowledgement of matching clauses, and deciding everything before the report. They added clicks without protecting a number or a risky choice. Before this redesign the React app took 53 founder actions to reach the report on the sample (18 Dec 2026, [TIME_SAVED.md](TIME_SAVED.md)). The new flow takes 8, or 11 when the founder types their own guesses.

What this gives up: a clearly read but wrong value is covered by one tick per document, so it is caught only if the founder really compares the quotes. And a founder can download a report with nothing decided. That report says so on every open point.

## Guess before reveal

Before any number is computed, the founder locks three guesses: dilution in percentage points, their payout at a 20M exit, and the months of runway the round buys. After the maths runs, the app shows each guess next to the computed value, with the gap. The report and the downloaded negotiate list repeat this as a calibration section: guess, maths and gap per metric.

Why: founders tend to anchor on the headline valuation. If the app showed the answer first, the founder would read it and nod. A locked guess shows them where their own picture of the deal was wrong. A small gap at the 20M exit means their picture was close. A guess near "my percentage times 20M" when the computed payout is much lower means they did not account for the preference and participation. This is calibration: the founder learns which of their instincts to trust on the next term sheet. The guesses are stored before any maths runs, so they cannot be edited after the reveal.

For each guess the reveal shows the guess, the result, the gap and one line naming the term that explains most of the gap. This is computed in code, not by an LLM. The app re-runs the same maths adding one term at a time, headline term first: the new investor's stake, then the earlier SAFE converting, then the option-pool top-up, then the liquidation preference and participation (for runway: the new money, then the cash already in the bank). Each term's share of the gap is the part of its step that lies between the guess and the result; the largest share is named. On the sample with guesses of 8 pts, EUR 7.5M and 18 months, that names the option-pool top-up, the liquidation preference and participation, and the cash already in the bank. The guess, result, gap, main driver and each term's share are saved in the decision log under `guess_gaps`.

Why this trains judgment instead of replacing it: the founder commits to a number first, so the maths has something to correct. A bare answer teaches nothing about the next deal. A gap with a named cause does: "my dilution guess was 4.6 points low, and 2.1 of them are the pool top-up" tells the founder which term to look for first on the next term sheet. The app never says whether the term is acceptable. It points at the term, and the founder decides, among the open points, whether to accept (with a reason), negotiate or ask a lawyer.

## No resolve-all

There is no "accept all" or "resolve all" button for conflicts or differing clauses. Each point is decided on its own, and an undecided point stays "not decided yet". A batch button would turn the review into one click, and the review is the point.

## Reasons where the choice is risky

- Accepting a clause that departs from the standard, and "deck is right", need a reason of at least 10 characters. `session.validate_reason` enforces this and shows how many characters were typed.
- For these two, a reason that repeats one already logged for another item (ignoring case and spacing) is refused with a message naming that item.
- "Deck is right" also needs a model cell reference such as `Summary!C7`, so the fix has a place to go.
- Every other choice takes one click and the reason is optional. The app never fills one in; an empty reason is logged as empty.
- A decision can be changed. The earlier one stays in the decision log with the time it was replaced.
- An unknown choice is refused.

`tests/test_api.py` checks that accepting a costly clause without a reason is refused, and that the report opens with zero decisions and marks every point as not decided.

## Neutral wording

Clause cards state facts, for example "Investor is paid 1x its investment (2.0M) before common holders receive anything." The cost line is also a fact, for example "With the standard 1x non-participating preference, Founder A would receive the same at a EUR 2M exit, EUR 324,039 more at a EUR 5M exit, ...". The code contains no "you should" text. The negotiate list repeats the founder's own reasons, when they gave one, not the app's. Every screen and the exported markdown say "Not legal or financial advice".

## What is logged

The decision log (JSON download) holds:

- `created_at`: when the session started.
- `guesses`: holder, the three guesses and `locked_at`.
- `terms`: every term, with value, quote, page, status (`confirmed`, `edited` or `not_found`; a term nobody checked keeps `found` or `not_found`), source (`llm`, `regex`, or `founder` when the founder changed the value or marked it not in the document), `confirmed_at` and `checked_by` (document tick, own tick, typed by the founder, n/a for a priced round, or not checked by the founder).
- `maths`: the computed results.
- `guess_gaps`: per guess, the guess, the maths, the gap, the main driver and each term's share of the gap.
- `document_ticks`: per document tick, the document, the terms it covered and the time.
- `open_points`: every conflict and differing clause, with its impact at a 20M exit when there is one and `decided` or `not decided yet`.
- `decisions`: one entry per decision, with kind, subject, choice, reason, timestamp, and extra fields such as the quote, the neutral "what changes" text, the cost against the standard, the runway context or the model cell to fix. A decision the founder later changed stays, with `superseded_at`.

The call log lists every LLM attempt: provider, model, purpose, prompt and completion tokens, ok or the error. API keys are never logged. When a provider fails and the app falls back (to the next provider or to regex), the reason is shown on screen, for example "openrouter rate-limited (429); used regex".

Nothing is written to disk on the server. The founder downloads the logs; when the browser session ends, the app's copy is gone.
