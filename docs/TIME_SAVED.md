# Time-saved report

The task: a founder checks a seed round before replying to the investor. This page has three parts. (a) What was measured: the app's own compute time and a count of the founder's actions, both from a script. (b) The manual work the app replaces, counted from the code. (c) The human study protocol, which has **not been run (n=0)**. No human minutes appear anywhere on this page, because none have been measured.

## (a) Measured: app compute and founder action count, not human time

Command, run on 16 Dec 2026 on a Windows 11 laptop with Python 3.14.3:

```
python scripts/time_app_run.py --before
```

The script drives the real `app.py` with Streamlit's `AppTest` on the sample company in No-LLM mode. It goes from "Load the sample company" to the Report step: it locks three guesses, ticks every term group and term card, decides every conflict and differing clause with a reason, and ticks the matching-clauses card. `--before` also drives the last committed `app.py` (`git show HEAD:app.py`) through the same flow on the same modules, so the two runs can be compared. `tests/test_app.py` uses the same driver.

Output, quoted as printed:

```
python 3.14.3, sample company, No-LLM mode, 2026-12-16 21:48
== before (git HEAD app.py)
  wall time per step (s): files 1.35, guesses 0.32, terms 0.79, reveal 0.46, conflicts 1.05, clauses 1.06, report 0.18; total 5.21
  founder actions: ticks 18, guesses typed 3, choices 9, reasons written 9, button clicks 12 (+6 Next) = 51 actions
== after (working tree app.py)
  wall time per step (s): files 0.81, guesses 0.39, terms 0.73, reveal 0.43, conflicts 1.31, clauses 1.34, report 0.22; total 5.23
  founder actions: ticks 12, guesses typed 3, choices 9, reasons written 9, button clicks 12 (+6 Next) = 45 actions
```

How to read it:

- **Wall time** is the time the app takes to run each step, including AppTest overhead. Nobody is reading or typing, so this is not the time a founder spends. It depends on machine load and run order, so this page does not claim a before/after time gap as a result.
- **Founder actions** fell from 51 to 45 on the sample. The cut is all in the term ticks, 18 to 12:
  - Term cards are now grouped (price and amount, preference, governance and rights). Values whose quote checked out cleanly and that the founder has not changed share one tick per group. On the sample that is 4 group ticks covering 10 values, where there were 10 card ticks.
  - Yes/no and category values that regex read from a keyword (instrument, participation, anti-dilution, pro rata, MFN on the SAFE) keep their own tick: 7 ticks, as before. So does any value the founder edits, and any value that was not found.
  - Unchanged: 3 locked guesses, 1 matching-clauses acknowledgement, 5 conflicts and 4 differing clauses, each with a choice and a written reason. No checkpoint was removed and there is still no approve-all.
- Rerun on 16 Dec 2026 at 22:16, after this change was committed: `before` and `after` now both print `= 45 actions` (ticks 12), because `git HEAD` already has the group ticks.
- An earlier change, measured the same way on 15 Dec 2026, took the count from 74 to 51 (6 ticks on SAFE-only cards that do not apply to a priced round, and a choice, a reason and a save for each of the 6 clauses that already match the standard).

The pipeline without the UI is timed by `python scripts/eval_sample.py`. Its timing line on 16 Dec 2026 read `parse 2.066s, extract 0.025s, maths+reconcile+clauses 0.004s, total 2.095s`. With an LLM, extraction takes longer; see [AI_DISCLOSURE.md](AI_DISCLOSURE.md).

## (b) The manual task the app replaces

Inputs: a term sheet (3 pages), an existing SAFE (1 page), a financial model (XLSX), a deck (8 pages) and a cap table (4 holders). These are the files in `sample/`. The counts below come from the code: `TERM_KEYS` in `roundcheck/types.py`, `SAFE_KEYS` and `EXITS` in `app.py`, `METRICS` in `roundcheck/reconcile.py`, and `STANDARDS` and `SWAPS` in `roundcheck/clauses.py`.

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

With Round Check, the app does steps 1-8. The founder still does the parts that need judgment: lock 3 guesses, check every extracted term against its quote, decide each conflict and each differing clause with a reason, acknowledge the matching clauses once, and download the report.

## (c) Human study protocol: not yet run, n=0

- **People:** 3 participants who have read a term sheet before but have not seen the sample.
- **Material:** the sample pack in `sample/`, the same for everyone.
- **Manual run:** spreadsheet software and a PDF reader, no AI tools, steps 1-9 above, timed with a stopwatch from opening the files to a finished write-up.
- **Agent run:** the same person on a different day, using Round Check on the sample, from "Try the sample company" to downloading the report. Reading cards and writing reasons count.
- **Order:** at least one participant does the agent run first, to limit learning effects.
- **Scoring:** against `sample/gold.json`: planted conflicts found (out of 5), false conflicts, and maths answers within 1 % of gold (out of 8).

**Results: none yet.** No participant has done either run, so there are no human times, no error counts and no time-saved figure. This page will report those only after real sessions have been run.
