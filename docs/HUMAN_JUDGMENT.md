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

## Did it change the founder's mind?

The app asks one question twice: **"Would you sign this round as it is?"** First on the guesses page, before any result is shown, then on the report. Both answers are optional and go into the decision log with their times. The report puts them side by side ("You changed your answer, from yes to no") and never says which answer is right.

This makes the effect on a decision measurable, not claimed. `study/summarise.py --logs` counts how many people changed their answer.

**First pilot run, 18 Dec 2026 (n=1, a student, sample company).**

| | Before the numbers | After the report |
|---|---|---|
| Would you sign it as it is? | Yes | No |
| Founder B's payout at a EUR 20M sale | Guessed EUR 2M | EUR 6.68M |
| Runway | Guessed 4 months | 31 months |
| Ownership lost | Guessed 15 points | 12.6 points |

Their reason for the change: the report "highlighted a few key terms and potential red flags that I would want clarified and renegotiated before signing." Of the 9 open points they decided two: ask a lawyer about the option pool, and fix the headcount in both the deck and the model.

**Limits.** This is one person, a student and not a founder, with no real money at stake. The "yes" was recorded by the app; the "no" and its reason were sent by message afterwards, so they are not in the log. They ticked both documents 16 seconds after the terms page opened, which is too fast to have compared every quote. That tick is the weakest checkpoint in this run.

## Past problems behind each checkpoint

These are documented cases. In several, Round Check would not have helped, and the table says so.

| What happened | What was not seen or questioned | Checkpoint, and its limit |
|---|---|---|
| **Get Satisfaction, 2015.** Co-founder Lane Becker said every early investor, every employee and all the founders ["got completely washed out"](https://www.ldv.co/blog/2016/4/17/fireside-chat-with-serial-entrepreneur-author-lane-becker) in the sale to Sprinklr. The company had raised [nearly $21 million](https://web.archive.org/web/20161223192229/http://www.businessinsider.in/The-founder-of-a-startup-that-raised-21-million-says-he-didnt-make-a-dime-when-his-company-was-acquired/articleshow/46909773.cms). This is Becker's own account. | Becker says they knew a late convertible note had "onerous preferences", and learned afterwards that it was 3x. | Payout at each sale price and the cost of an unusual clause show what a 3x preference does. **Limit:** Becker had already left, so Round Check could not have helped with that note. |
| **Trados, sold in 2005 for $60 million.** Management got the first $7.8 million, preferred holders $52.2 million, and [common holders nothing](https://courts.delaware.gov/opinions/download.aspx?ID=193520). The court still found the deal fair. | A $57.9 million preference stood ahead of common, and so did a management plan. Without that plan, common would have received $2.1 million. | Payout at each sale price shows where common reaches zero. **Limit:** a management plan is listed as "not calculated" only if it is in the document. |
| **FanDuel, 2018.** Preferred holders were entitled to the [first $559 million](https://web.archive.org/web/20201205023518/https://www.legalsportsreport.com/38437/fanduel-founders-sue-in-ny-court/). Founders and staff received nothing. In July 2026 a judge [let core claims proceed](https://www.gamblinginsider.com/?p=175362), without deciding if they are true. | The sale price below which common gets zero. | The payout guess and table show that point, if earlier rounds are in the cap table. **Limit:** it cannot judge whether a sale was valued fairly, which is what the lawsuit is about. |
| **Stacked SAFEs, 2017.** Investors writing from direct experience said founders who skip the cap table maths ["end up owning less"](https://techcrunch.com/2017/07/08/why-safe-notes-are-not-safe-for-entrepreneurs/) than they thought. No company is named. | Most of the dilution had already happened when the notes were issued. | The dilution guess is locked first, then compared with the maths, and the main cause is named. |
| **Square, 2015.** Its Series E had a ratchet set at [$18.56 a share](https://techcrunch.com/?p=1233959). The IPO priced at $9, so those investors were due [extra shares](https://fortune.com/2015/11/18/square-prices-ipo/). | The ratchet became public only in the IPO filing. Outsiders had seen just the reported $6 billion valuation. | A full ratchet is shown as an unusual clause, and accepting it needs a written reason. **Limit:** the cost of an IPO ratchet is not calculated. |
| **TIBCO, 2014.** A spreadsheet [counted some shares twice](https://courts.delaware.gov/opinions/download.aspx?ID=231150). Both sides believed the deal was worth about $100 million more than it was. | The error was found only after the agreement was signed. | The conflict step applies the same idea to deck and model. **Limit:** it would not find shares counted twice inside one cap table. |

### What research says about the checkpoints

- **Wrong advice gets followed.** In a pooled analysis of four healthcare studies, wrong computer advice [raised the risk of a wrong decision by 26%](https://pmc.ncbi.nlm.nih.gov/articles/PMC3240751/). So Round Check gives quotes and numbers, not advice.
- **Making people think first can help.** In a test with 199 people, such steps [significantly reduced overreliance](https://arxiv.org/abs/2102.09692) on AI, compared with simple explanations. People liked the most effective designs least.
- **Order matters.** In two experiments, wrong AI support hurt accuracy [most when it came before people's own judgment](https://pmc.ncbi.nlm.nih.gov/articles/PMC10772030/). So the guess comes before the result.
- **Committing to a guess helps memory.** Predicting first [improved memory for highly unexpected facts](https://pmc.ncbi.nlm.nih.gov/articles/PMC9722848/).
- **Evidence against us.** A 2026 study with 300 people found [no evidence that deciding first reduces overreliance](https://arxiv.org/abs/2603.05229).

### What this does not prove

The cases show the problem is real. They do not show that Round Check would have changed any outcome. None of the studies tested founders or term sheets.

## Every checkpoint

1. **Guess lock** (step 1): three numbers, locked with a timestamp, cannot be edited. The boxes start with example values; locking them is still a required click, and the log records `example_values: true` when the founder did not change them. In that case the reveal, the report summary and the negotiate list's calibration section say "guesses were the example values, not your own".
2. **Document tick** (step 2): one tick per document for the values whose quote checked out cleanly and that the founder has not changed. Each value is shown with its quote and page. There is no tick across documents.
3. **Own tick** (step 2): one per term that is uncertain *and* moves a number. Uncertain means a yes/no or category that pattern matching read from a keyword (a nearby "not" can flip it), a value that was not found, or a value the founder edited. The list of terms that move a number comes from what the maths and the cost lines read (`Session.money_keys`), and a test changes every other term and checks that no number moves. On the sample these are the instrument, the participation and the anti-dilution. A document tick never covers them, and the maths does not run without them.
4. **Risky decisions** (open points): accepting a clause that departs from the standard needs a written reason. "Deck is right" needs a reason and the model cell to fix. The other choices take one click.
5. **What-if reading** (step 6a): nothing is calculated until the founder confirms the reading. For a change: "Is this what you meant?". For a goal: "Is this your goal?", with the terms that will not be touched. The goal agent then proposes the smallest changes that reach the goal, and none goes on the founder's list without a click. This step is optional.
6. **Gates**: files, guesses, terms and the maths open in that order, and the server answers `409 step_locked` to anything earlier (`Session.gate()` in `web/backend/flow.py`), so the gates hold even if the browser is bypassed. After the maths, everything is open.

Not checkpoints any more: uncertain terms that move no number, a reason on every decision, the acknowledgement of matching clauses, and deciding everything before the report. They added clicks without protecting a number or a risky choice. Before this redesign the React app took 53 founder actions to reach the report on the sample (18 Dec 2026, [TIME_SAVED.md](TIME_SAVED.md)). The new flow takes 8, or 11 when the founder types their own guesses.

What this gives up: a clearly read but wrong value is covered by one tick per document, so it is caught only if the founder really compares the quotes. And a founder can download a report with nothing decided. That report says so on every open point.

## Guess before reveal

Before any number is computed, the founder locks three guesses: dilution in percentage points, their payout at a 20M exit, and the months of runway the round buys. After the maths runs, the app shows each guess next to the computed value, with the gap. The report and the downloaded negotiate list repeat this as a calibration section: guess, maths and gap per metric.

Why: founders tend to anchor on the headline valuation. If the app showed the answer first, the founder would read it and nod. A locked guess shows them where their own picture of the deal was wrong. A small gap at the 20M exit means their picture was close. A guess near "my percentage times 20M" when the computed payout is much lower means they did not account for the preference and participation. This is calibration: the founder learns which of their instincts to trust on the next term sheet. The guesses are stored before any maths runs, so they cannot be edited after the reveal.

For each guess the reveal shows the guess, the result, the gap and one line naming the term that explains most of the gap. This is computed in code, not by an LLM. The app re-runs the same maths adding one term at a time, headline term first: the new investor's stake, then the earlier SAFE converting, then the option-pool top-up, then the liquidation preference and participation (for runway: the new money, then the cash already in the bank). Each term's share of the gap is the part of its step that lies between the guess and the result; the largest share is named. On the sample with guesses of 8 pts, EUR 7.5M and 18 months, that names the option-pool top-up, the liquidation preference and participation, and the cash already in the bank. The guess, result, gap, main driver and each term's share are saved in the decision log under `guess_gaps`.

Why this trains judgment instead of replacing it: the founder commits to a number first, so the maths has something to correct. A bare answer says little about the next deal. A gap with a named cause says more: "my dilution guess was 4.6 points low, and 2.1 of them are the pool top-up" tells the founder which term to look for first on the next term sheet. The app never says whether the term is acceptable. It points at the term, and the founder decides, among the open points, whether to accept (with a reason), negotiate or ask a lawyer.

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
