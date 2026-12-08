# Human judgment by design

Round Check finds, quotes and computes. The founder decides. Every decision that changes what the founder signs or says to an investor needs a click and a written reason.

## Per step

| Step | The agent does | The founder decides | Why |
|---|---|---|---|
| 0. Inputs | Loads the sample or the uploads. Offers "local only (Ollama)". | Which documents to use, and whether text may go to a hosted free model. | Only the founder knows how sensitive the documents are. |
| 1. Guesses | Nothing. It stores the guesses with a timestamp before any maths runs. | Their own dilution, payout at a 20M exit, and runway. | See "Guess before reveal" below. |
| 2. Confirm terms | Extracts each term with a quote and page. Marks anything it could not support as not found. | Confirms or edits every value. Nothing runs until all are confirmed. | Extraction can be wrong. One wrong term (a cap, a participation clause) changes every payout. The founder is holding the document and can check it in seconds. |
| 3. Reveal | Runs the maths in plain Python and shows each step. Puts the guesses next to the results. | What the gap between guess and maths means for them. | The numbers are facts. What they mean depends on the founder's plans. |
| 4. Conflicts | Lists deck claims more than 5 % from the model, with the deck quote, the model cell and the arithmetic. | For each conflict: "deck is right" (must name the model cell to fix), "model is right" or "fix both", with a reason. | Either document can be the wrong one. Only the founder knows which number is current. |
| 5. Clauses | Shows each clause next to a public standard with its source link, and states what the clause does in neutral words. | For each clause: accept, negotiate or ask a lawyer, with a reason of at least 10 characters. | Whether a term is worth a fight depends on leverage, the relationship and the alternatives. Software cannot see those. |
| 6. Report | Writes the negotiate list, the decision log and the call log. | What to send, and to whom. | The founder owns the conversation with the investor and the lawyer. |

## Guess before reveal

Before any number is computed, the founder locks three guesses: dilution in percentage points, their payout at a 20M exit, and the months of runway the round buys. After the maths runs, the app shows each guess next to the computed value, with the gap.

Why: founders tend to anchor on the headline valuation. If the app showed the answer first, the founder would read it and nod. A locked guess shows them where their own picture of the deal was wrong. A small gap at the 20M exit means their picture was close. A guess near "my percentage times 20M" when the computed payout is much lower means they did not account for the preference and participation. This is calibration: the founder learns which of their instincts to trust on the next term sheet. The guesses are stored before any maths runs, so they cannot be edited after the reveal.

## No resolve-all

There is no "accept all" or "resolve all" button for conflicts or clauses. Each card needs its own choice and reason. A batch button would turn the review into one click, and the review is the point.

## Reasons are required

- Every conflict and clause decision needs a reason of at least 10 characters. `session.validate_reason` enforces this. A shorter reason is refused with a message showing how many characters were typed.
- "Deck is right" also needs a model cell reference such as `Summary!C7`, so the fix has a place to go.
- An unknown choice is refused.

## Neutral wording

Clause cards state facts, for example "Investor is paid 1x its investment (2.0M) before common holders receive anything." The code contains no "you should" text. The negotiate list repeats the founder's own reasons, not the app's. Every screen and the exported markdown say "Not legal or financial advice".

## What is logged

The decision log (JSON download) holds:

- `created_at`: when the session started.
- `guesses`: holder, the three guesses and `locked_at`.
- `terms`: the confirmed terms, with value, quote, page, status (`confirmed`, `edited` or `not_found`), source (`llm`, `regex`, or `founder` when the founder changed the value) and `confirmed_at`.
- `maths`: the computed results.
- `decisions`: one entry per conflict or clause, with kind, subject, choice, reason, timestamp, and any extra fields such as the quote, the neutral "what changes" text, or the model cell to fix.

The call log lists every LLM attempt: provider, model, purpose, prompt and completion tokens, ok or the error. API keys are never logged.

Nothing is written to disk on the server. The founder downloads the logs; when the browser session ends, the app's copy is gone.
