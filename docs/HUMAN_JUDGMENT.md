# Human judgment by design

Round Check finds, quotes and computes. The founder decides. Every decision that changes what the founder signs or says to an investor needs a click and a written reason. The app puts that friction only where judgment matters: the terms, the deck-vs-model conflicts and the clauses that differ from a public standard. Clauses that already match the standard get one logged acknowledgement, not one form each.

## Per step

| Step | The agent does | The founder decides | Why |
|---|---|---|---|
| 0. Inputs | Loads the sample or the uploads. Offers "local only (Ollama)" and No-LLM mode. | Which documents to use, and whether text may go to a hosted free model. | Only the founder knows how sensitive the documents are. |
| 1. Guesses | Fills the three boxes with editable example values (10 pts, EUR 5M, 12 months), labelled "change them to your own guess", so the form is never blank. Stores the locked guesses with a timestamp, and whether they were still the examples, before any maths runs. | Their own dilution, payout at a 20M exit, and runway. | See "Guess before reveal" below. |
| 2. Confirm terms | Extracts each term with a quote and page. Marks anything it could not support as not found, and warns when a term the document seems to state was not found. On a priced term sheet, SAFE-only terms (valuation cap, discount, MFN) that the document does not state are shown as one "N/A for a priced round" line instead of three empty cards. Groups the cards (price and amount, preference, governance and rights) and adds a one-line plain-English explanation under liquidation preference, participation, pool top-up, MFN and pro rata. | Confirms or edits every value that was found or could apply. Nothing runs until every group and card is ticked. | Extraction can be wrong. One wrong term (a cap, a participation clause) changes every payout. The founder is holding the document and can check it in seconds. |
| 3. Reveal | Runs the maths in plain Python and shows each step. Puts each guess next to its result with the gap, and names the term that explains most of the gap. | What the gap between guess and maths means for them. | The numbers are facts. What they mean depends on the founder's plans. |
| 4. Conflicts | Lists deck claims more than 5 % from the model, with the deck quote, the model cell and the arithmetic. For runway it also shows the burn the deck's months imply, (cash + raise) / deck months, next to the model's burn, and labels the card "basis differs" when the raise or the burn base differ. | For each conflict: "deck is right" (must name the model cell to fix), "model is right" or "fix both", with a reason. | Either document can be the wrong one. Only the founder knows which number is current. |
| 5. Clauses | Shows each clause next to a public standard with its source link, and states what the clause does in neutral words. For a differing clause it re-runs the maths with the standard term and states the change in the founder's payout at each exit (2M, 5M, 10M, 20M, 50M) and in ownership points. | For each differing clause: accept, negotiate or ask a lawyer, with a reason. For the matching clauses: one acknowledgement tick. | Whether a term is worth a fight depends on leverage, the relationship and the alternatives. Software cannot see those. |
| 6a. What if | Turns the founder's question into term changes, each tied to their words, and lists what it could not model. Runs the maths per scenario and a one-change-at-a-time sensitivity table. | Whether the reading is what they meant (one tick before anything runs), and whether a scenario goes on the negotiate list as a proposal or a fallback, with a reason. | The agent can misread a question. The founder knows which trade-offs they would actually offer. |
| 6. Report | Opens with a one-screen summary (dilution, payout at 20M, runway, number of conflicts, number of differing clauses and their total cost at a 20M exit). Lists every decision with its reason and time. Writes the negotiate list (with a calibration section and the clause costs), the decision log and the call log. | What to send, and to whom. | The founder owns the conversation with the investor and the lawyer. |

## Every checkpoint

1. **Guess lock** (step 1): three numbers, locked with a timestamp, cannot be edited. The boxes start with example values; locking them is still a required click, and the log records `example_values: true` when the founder did not change them. In that case the reveal, the report summary and the negotiate list's calibration section say "guesses were the example values, not your own".
   After the lock, and after the terms are confirmed, the app moves to the next step by itself (those buttons are the step's only job), so those two steps need no extra Next click. The checkpoints themselves are unchanged.
2. **Term check** (step 2): one tick per group of related terms for values whose quote checked out cleanly (the number is in the quote) and that the founder has not changed. Each of these values is still shown with its quote and can be edited. A value the founder edits, a yes/no or category value that regex read from a keyword (a nearby "not" can flip it), and a value that was not found each keep their own tick. A card the extractor could not support also needs a value or "Not in this document". The confirm button stays disabled until every group and card is ticked. The log records, per term, whether a group tick or its own tick covered it.
3. **Conflict decisions** (step 4): one choice and one reason per conflict. "Deck is right" also needs a model cell.
4. **Differing-clause decisions** (step 5): one choice and one reason per clause that differs from the standard.
5. **Matching-clause acknowledgement** (step 5): one tick for all clauses that match the standard. It is logged once with a timestamp and the list of clauses. The Next button stays disabled until it is ticked.
6. **What-if reading** (step 6a): the "Run the maths" button stays disabled until the founder ticks "These are the changes I meant". Adding a scenario to the negotiate list takes a choice and a reason. This step is optional and adds no actions to the count below.
7. **Gates**: Next is disabled on each step until that step's checkpoint is met, and the server refuses any later step with `409 step_locked` (`Session.gate()` in `web/backend/flow.py`), so the gates hold even if the browser is bypassed.

On the sample company the React app takes **53 founder actions** to reach the report (44 clicks and 9 typed reasons, keeping the example guesses; 56 when the founder types their own guesses). Measured in Edge by `python scripts/time_app_run.py --ui` on 18 Dec 2026; see [TIME_SAVED.md](TIME_SAVED.md) for the breakdown. Of these, 22 are checkpoint actions the server records: 1 guess lock, 11 term ticks (4 group, 7 own), 9 decisions and 1 acknowledgement. The rest are the per-card Confirm clicks, the Record decision clicks and 6 clicks that only move on. Earlier, on the removed Streamlit app, changes that took out actions needing no judgment brought the count from 74 to 51 and then to 45. That count used a different rule and cannot be compared with 53.

## Guess before reveal

Before any number is computed, the founder locks three guesses: dilution in percentage points, their payout at a 20M exit, and the months of runway the round buys. After the maths runs, the app shows each guess next to the computed value, with the gap. The report and the downloaded negotiate list repeat this as a calibration section: guess, maths and gap per metric.

Why: founders tend to anchor on the headline valuation. If the app showed the answer first, the founder would read it and nod. A locked guess shows them where their own picture of the deal was wrong. A small gap at the 20M exit means their picture was close. A guess near "my percentage times 20M" when the computed payout is much lower means they did not account for the preference and participation. This is calibration: the founder learns which of their instincts to trust on the next term sheet. The guesses are stored before any maths runs, so they cannot be edited after the reveal.

For each guess the reveal shows the guess, the result, the gap and one line naming the term that explains most of the gap. This is computed in code, not by an LLM. The app re-runs the same maths adding one term at a time, headline term first: the new investor's stake, then the earlier SAFE converting, then the option-pool top-up, then the liquidation preference and participation (for runway: the new money, then the cash already in the bank). Each term's share of the gap is the part of its step that lies between the guess and the result; the largest share is named. On the sample with guesses of 8 pts, EUR 7.5M and 18 months, that names the option-pool top-up, the liquidation preference and participation, and the cash already in the bank. The guess, result, gap, main driver and each term's share are saved in the decision log under `guess_gaps`.

Why this trains judgment instead of replacing it: the founder commits to a number first, so the maths has something to correct. A bare answer teaches nothing about the next deal. A gap with a named cause does: "my dilution guess was 4.6 points low, and 2.1 of them are the pool top-up" tells the founder which term to look for first on the next term sheet. The app never says whether the term is acceptable. It points at the term, and the founder decides on the Clauses step, with a reason, whether to accept, negotiate or ask a lawyer.

## No resolve-all

There is no "accept all" or "resolve all" button for terms, conflicts or differing clauses. Each card needs its own choice and reason. A batch button would turn the review into one click, and the review is the point. The one shared tick is for clauses that already match the public standard: there is nothing to decide there, so the founder confirms they read the list once and that confirmation is logged. Term groups are the only other shared tick: one tick covers only the clean, unedited values in one group of related terms, each still shown with its quote. There is no tick for the whole sheet.

## Reasons are required

- Every conflict and differing-clause decision needs a reason of at least 10 characters. `session.validate_reason` enforces this. A shorter reason is refused with a message showing how many characters were typed.
- A reason that repeats one already logged (ignoring case and spacing) is refused with a message naming the earlier item. Pasting the same text into every card would make the log useless.
- "Deck is right" also needs a model cell reference such as `Summary!C7`, so the fix has a place to go.
- An unknown choice is refused.

`tests/test_api.py` drives the API end to end and checks that a 9-character reason and a duplicate reason are both refused.

## Neutral wording

Clause cards state facts, for example "Investor is paid 1x its investment (2.0M) before common holders receive anything." The cost line is also a fact, for example "With the standard 1x non-participating preference, Founder A would receive the same at a EUR 2M exit, EUR 324,039 more at a EUR 5M exit, ...". The code contains no "you should" text. The negotiate list repeats the founder's own reasons, not the app's. Every screen and the exported markdown say "Not legal or financial advice".

## What is logged

The decision log (JSON download) holds:

- `created_at`: when the session started.
- `guesses`: holder, the three guesses and `locked_at`.
- `terms`: the confirmed terms, with value, quote, page, status (`confirmed`, `edited` or `not_found`), source (`llm`, `regex`, or `founder` when the founder changed the value or marked it not in the document), `confirmed_at` and `checked_by` (a group tick, its own tick, or n/a for a priced round).
- `maths`: the computed results.
- `guess_gaps`: per guess, the guess, the maths, the gap, the main driver and each term's share of the gap.
- `term_group_ticks`: per group tick, the document, the group, the terms it covered and the time.
- `decisions`: one entry per conflict or differing clause, with kind, subject, choice, reason, timestamp, and extra fields such as the quote, the neutral "what changes" text, the cost against the standard, the runway context or the model cell to fix. One entry of kind `ack` records the matching-clauses acknowledgement with its timestamp and the clauses it covers.

The call log lists every LLM attempt: provider, model, purpose, prompt and completion tokens, ok or the error. API keys are never logged. When a provider fails and the app falls back (to the next provider or to regex), the reason is shown on screen, for example "openrouter rate-limited (429); used regex".

Nothing is written to disk on the server. The founder downloads the logs; when the browser session ends, the app's copy is gone.
