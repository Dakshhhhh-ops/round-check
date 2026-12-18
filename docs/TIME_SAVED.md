# Time-saved report

The task: a founder checks a seed round before replying to the investor. This page has three parts. (a) What was measured on the React app: its compute time and a count of the founder's clicks and typed fields, both from a script. (b) The manual work the app replaces, counted from the code. (c) The human study protocol, which has **not been run**, plus one pilot run of the app by a student (n=1). No time saved is claimed, because nobody has timed the manual check.

## (a) Measured: app compute and founder action count, not human time

Measured on the React + FastAPI app on 18 Dec 2026, before the flow redesign (Windows 11 laptop, Intel 12-thread CPU, Python 3.14.3, Microsoft Edge), sample company, No-LLM mode. Result file: [eval/results_app_run_2026-12-18_before_redesign.json](../eval/results_app_run_2026-12-18_before_redesign.json).

```
python scripts/time_app_run.py --runs 5 --ui
```

**1. App compute per step** (FastAPI `TestClient` in process, the whole sample flow 5 times, median per step). No browser, no network, no person.

| Step | Median seconds |
|---|---|
| Files (parse the 5 sample files) | 0.765 |
| Guesses | 0.032 |
| Terms: extract | 0.092 |
| Terms: confirm | 0.035 |
| Reveal (round maths, waterfall, drivers) | 0.046 |
| Conflicts: read deck, reconcile | 0.046 |
| Conflicts: decide | 0.068 |
| Clauses: compare, cost lines | 0.016 |
| Clauses: decide | 0.090 |
| Report (summary, markdown, log) | 0.023 |
| **Median total** | **1.622** |

Totals for the 5 runs: 4.686 s (the first run includes imports and warm-up), 1.030, 1.622, 1.001, 1.758 s. These times depend on machine load. An earlier trial the same day gave a 0.321 s median, so treat this as "about 1-2 s" and not as a precise figure.

**2. Founder actions in the browser, before the redesign.** The counts and step times on this page were taken on 18 Dec 2026, before the flow was redesigned to put friction only where money or uncertainty is. They describe the old flow.

**After the redesign** (same script rules, same laptop, same day, `eval/results_app_run_2026-12-18.json`):

| Run | Actions to the full report | Actions with all 9 open points decided |
|---|---|---|
| Keeps the example guesses | **8** | **17** |
| Types its own three guesses | **11** | **20** |

The 8 are: try the sample, lock the guesses, 3 confirms on unclear terms that change the numbers, 1 tick per document (2), and See my report. The script picks a one-click option for each open point; accepting a non-standard clause or siding with the deck also needs a typed reason. App compute in that run: median 0.391 s over 5 runs (0.312 to 1.531 s). The compute table above is from the earlier run; times depend on machine load.

**The old flow, for comparison:**

A Playwright script opened the built React app in Edge and went from "Try the sample company" to the report. On the way it confirmed every term, decided every conflict and differing clause with a reason, and acknowledged the matching clauses. It counted every click and every field typed. A field counts as one action however long the text is.

| Run | Clicks | Fields typed | Actions |
|---|---|---|---|
| Keeps the example guesses | 44 | 9 | **53** |
| Types its own three guesses | 44 | 12 | **56** |

Where the 44 clicks go:
- 17 term Confirm buttons, one per term card.
- 9 choices and 9 "Record decision" clicks (5 conflicts, 4 differing clauses).
- 1 click to acknowledge the matching clauses.
- 1 "Try the sample company" and 1 "Lock my guesses".
- 6 clicks that only move on: Continue to confirm terms, Use these, See the maths, Continue to conflicts, Continue to clauses, Continue to the report.

The 9 typed fields are the 9 written reasons.

The server's own count for the same runs (the new `measured` block in the report and `log.json`) is 22 checkpoint actions:
- 1 guess lock.
- 4 group ticks and 7 own ticks on terms.
- 5 conflict decisions and 4 clause decisions.
- 1 acknowledgement.

So the old UI asked for 17 term clicks where the server's minimum was 11. That gap is a UI cost, not a gate.

The server's step timers saw the script reach the report in 0.2 minutes. That is the script's speed, not a founder's. The same timers will record real founders in the study (part c).

**Not comparable with the old count.** The Streamlit app, now removed, was counted as 45 actions on 18 Dec 2026 with a different rule. That rule left out "Next" clicks and counted clean terms as 4 group ticks, where the React app shows one Confirm button per term card. The 53 above counts every click in the React app. It is the count before the redesign, not a regression measured like for like.

What the script does not measure: reading the quotes, thinking about a conflict, or writing a real reason. The script picks the same option for every item and types a 41-character reason. One student's time is in the [pilot run](#first-pilot-run-18-dec-2026); founder time is **not yet measured**.

The pipeline without the UI is timed by `python scripts/eval_sample.py`. Its timing line on 16 Dec 2026 read `parse 2.066s, extract 0.025s, maths+reconcile+clauses 0.004s, total 2.095s`. With an LLM, extraction takes longer; see [AI_DISCLOSURE.md](AI_DISCLOSURE.md).

## (b) The manual task the app replaces

Inputs: a term sheet (3 pages), an existing SAFE (1 page), a financial model (XLSX), a deck (8 pages) and a cap table (4 holders). These are the files in `sample/`. The counts below come from the code: `TERM_KEYS` in `roundcheck/types.py`, `SAFE_KEYS` and `EXITS` in `web/backend/flow.py`, `METRICS` in `roundcheck/reconcile.py`, and `STANDARDS` and `SWAPS` in `roundcheck/clauses.py`.

| # | Manual step | What the founder does by hand | Size on the sample |
|---|---|---|---|
| 1 | Find the terms | Read both documents. Write down each term with its page. | 14 term-sheet keys + 6 SAFE keys = 20 look-ups |
| 2 | Convert the SAFE | ownership = amount / post-money cap; shares = pre-round shares x own / (1 - own); cap price = cap / post total; compare with round price x (1 - discount). | 4 formulas |
| 3 | Priced round and pool | f = raise / (pre + raise); new pool = (q x S - pool0 x (1 - f)) / (1 - f - q); price = pre / (S + new pool); investor shares = raise / price. | 4 formulas, solved in order |
| 4 | Ownership before and after | Before and after % for every holder; own dilution in points. | 5 holders x 2 + 1 |
| 5 | Payout table | At each exit of 2M, 5M, 10M, 20M and 50M: pay the preferences pari passu, share the rest with participation, stop at the 3x cap, and check whether each preferred holder converts. | 5 exits x 5 holders, with a convert check per preferred holder |
| 6 | Runway | (cash + raise) / monthly burn. | 1 formula |
| 7 | Deck vs model | Find each deck number and its model cell; derive ARR from MRR and runway from cash, raise and burn; flag gaps over 5 %; for runway, work out the burn the deck's months imply. | 7 metrics, 6 deck claims |
| 8 | Term sheet vs standard | Find a public standard for each clause, note each difference, and re-run steps 3-5 with the standard term to see what the difference costs. | 10 clauses compared; 3 differing clauses re-priced at 5 exits each |
| 9 | Write it up | What to negotiate, what to ask a lawyer, what to fix in the deck or model. | 1 document |

With Round Check, the app does steps 1-8. The founder still does the parts that need judgment: lock 3 guesses, compare each document's values with their quotes, tick each uncertain term that moves a number, decide the open points (a reason is required only to accept a non-standard clause or to say the deck is right), and download the report.

## First pilot run, 18 Dec 2026

One student used the live app on the sample company, with no manual run. The minutes and actions were recorded by the server.

| Step | Minutes |
|---|---:|
| Files | 0.13 |
| Guesses | 2.12 |
| Confirm terms | 0.28 |
| Reveal | 0.09 |
| **Files read to report open** | **2.54** |

The server counted 5 founder actions: locking the guesses, one tick per document (2), and deciding 2 of the 9 open points after the report opened. It does not count page clicks or typing, so this is not comparable with the 8 and 11 above. The sample's AI answers were already cached, so this includes no wait for AI. Most of the time went on the guesses; 16 seconds on the terms is too short for a careful check. The run was not the protocol below: no manual run, no scoring of the participant's own answers. What it did to their decision is in [HUMAN_JUDGMENT.md](HUMAN_JUDGMENT.md#did-it-change-the-founders-mind).

## (c) Human study protocol: not yet run

- **People:** 3 participants who have read a term sheet before but have not seen the sample.
- **Material:** the sample pack in `sample/`, the same for everyone.
- **Manual run:** spreadsheet software and a PDF reader, no AI tools, steps 1-9 above, timed with a stopwatch from opening the files to a finished write-up.
- **Agent run:** the same person on a different day, using Round Check on the sample, from "Try the sample company" to downloading the report. Reading cards and deciding the open points count.
- **Order:** at least one participant does the agent run first, to limit learning effects.
- **Scoring:** against `sample/gold.json`: planted conflicts found (out of 5), false conflicts, and maths answers within 1 % of gold (out of 8).

**Results: none yet.** Nobody has done the paired manual and app runs, so there is no time-saved figure. This page will report one only after real sessions.
