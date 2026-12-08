# Time-saved report

This report covers one task: a founder checks a seed round before replying to the investor. The human baseline has **not been measured yet**. Below are the protocol and an empty results table. We will not fill it with estimates. The agent's own run time is measured.

## The manual task today

Inputs: a term sheet (3 pages), a SAFE summary (1 page), a financial model (XLSX), a deck (8 pages) and a cap table. These are the files in `sample/`.

| # | Manual step | What the founder does by hand |
|---|---|---|
| 1 | Find the terms | Read the term sheet and SAFE. Write down the amount, pre-money, cap, discount, pool target, preference multiple, participation and its cap, anti-dilution, pro rata, MFN, board seats and vesting. |
| 2 | Convert the SAFE | Work out SAFE ownership from the post-money cap, then the SAFE shares. |
| 3 | Priced round and pool | Solve the option-pool top-up so the pool is 12 % of post-money, with the new shares inside the pre-money. Get the price per share and the investor shares. |
| 4 | Ownership before and after | Build the before/after table for every holder. Compute their own dilution. |
| 5 | Payout table | For exits of 5M, 10M, 20M, 50M and 100M: pay the 1x preference, share the rest with participation, stop participation at the 3x cap, and check whether converting pays the investor more. |
| 6 | Runway | (cash + raise) / monthly burn. |
| 7 | Deck vs model | Find each number in the deck (ARR, cash, burn, raise, runway, headcount) and the matching model cell. Recompute derived numbers (ARR from MRR, runway). Note every gap over 5 %. |
| 8 | Term sheet vs standard | Find a public standard for each clause (YC SAFE, seed norms). Note each difference and what it changes. |
| 9 | Write it up | A list of what to negotiate, what to ask a lawyer, and what to fix in the deck or model. |

With Round Check, steps 1–8 are done by the app. The founder's remaining work is: lock three guesses, confirm or edit each extracted term against its quote, decide each conflict and each clause with a reason, and download the report.

## Measurement protocol

- **People:** 3 participants who have read a term sheet before but have not seen the sample.
- **Material:** the sample pack in `sample/` (term sheet, SAFE, model, deck, cap table). Same files for every participant.
- **Manual run:** spreadsheet software and a PDF reader. No AI tools. The task is steps 1–9 above. Timed with a stopwatch from opening the files to a finished write-up.
- **Agent run:** the same person, on a different day, using Round Check on the sample, from "Try the sample company" to downloading the report. Time spent reading cards and writing reasons counts.
- **Order:** to limit learning effects, at least one participant does the agent run first.
- **Errors found:** scored against `sample/gold.json`. It lists 5 planted deck-vs-model conflicts (ARR, headcount, cash, raise, runway), 1 non-conflict (burn), and the expected maths (price per share, pool shares, payouts at 5 exits, runway). We count planted conflicts found, false conflicts reported, and maths answers within 1 % of gold.
- **Recorded per person:** minutes for the manual run, minutes for the agent run, conflicts found out of 5, false conflicts, maths answers correct out of 8 (price, pool shares, Founder A ownership after, 5 payouts → counted as 1 if all 5 are right, runway, dilution, SAFE shares, investor shares).

## Results

| Participant | Manual time (min) | Agent time (min) | Conflicts found, manual (/5) | Conflicts found, agent (/5) | False conflicts, manual | False conflicts, agent | Maths correct, manual (/8) | Maths correct, agent (/8) |
|---|---|---|---|---|---|---|---|---|
| P1 | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured |
| P2 | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured |
| P3 | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured |
| Median | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured | to be measured |

## Measured: the agent's compute time

The pipeline without an LLM, run on the sample pack: parse three PDFs and the XLSX, extract terms and claims with `use_llm=False`, then SAFE conversion, priced round, waterfall at 5 exits, runway, reconcile and clause compare. It was timed with `time.perf_counter` in `scripts/eval_sample.py` on a Windows 11 laptop with Python 3.14.

| Stage | 4 runs, machine otherwise idle | 5 runs, machine busy with other jobs |
|---|---|---|
| Parse (pdfplumber + openpyxl) | 2.30 – 2.76 s | 4.6 – 53.5 s |
| Extract (regex) | 0.007 – 0.012 s | 0.006 – 0.25 s |
| Maths + reconcile + clause compare | 0.003 – 0.005 s | 0.003 – 0.16 s |
| **Total** | **2.31 – 2.77 s** | **4.6 – 53.7 s** |

The idle runs used the code before the regex fixes described in [EVAL.md](EVAL.md), and the busy runs used the code after them. Regex extraction is under 0.3 s in every run, so the fixes do not change the picture: PDF parsing takes nearly all the time, and it depends on machine load. Reproduce with `python scripts/eval_sample.py`; the second line of output is the timing.

With an LLM, the extraction stage takes longer. The local Ollama run is in [AI_DISCLOSURE.md](AI_DISCLOSURE.md#measured-tokens). The founder's own review time (gates 1 and 2) is part of the human protocol above and has not been measured.
