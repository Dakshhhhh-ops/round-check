# Timed study protocol: manual check vs Round Check

Two parts: the owner's own run (tab P0, n = 1, not blind) and two or three friends (tabs P1 to P3), one at a time. About 45 to 75 minutes per person (up to 90 if the manual run hits its 60-minute limit). Results go in two places: the facilitator's `study/answer_sheet.xlsx` (manual vs app, both timed by the facilitator), and the `log.json` each participant downloads from the app at the end (the app's own server-side timer, action counts and the participant's feedback). `python study/summarise.py` turns the sheet into `study/results.md`; `python study/summarise.py --logs study/logs` turns the logs into `study/results_app.md`. Both go into `docs/TIME_SAVED.md` (see "After the session"). Do not fill the sheet with estimates. If a session does not happen, its row stays empty and the docs say so.

## Part 1: the owner's own baseline (P0, n = 1)

The owner can do this alone today, with no volunteer. It is a lower bound for the manual time, because he built the pack and knows the answers' shape. It is reported as "owner, not blind" and is never averaged with P1 to P3 (`summarise.py` leaves P0 out of mean and median).

1. Open the P0 tab. B2: "owner, self" + date. B3: `manual-first`. B4: yes. B5: "owner; built the sample pack; not blind".
2. Condition M first: the sample pack, a spreadsheet, a PDF reader, Appendix A and B, no AI tools, no `gold.json`, no app. Type each answer and its end time in the Manual block as described under Timing. Stop at 60 minutes.
3. Then condition R: the app on the sample, same six questions, same timing rules, Round Check block.
4. Run `python study/summarise.py` and check that the P0 row shows minutes and accuracy.

## Part 2: two or three friends (P1 to P3)

Everything below applies. Send `RECRUIT.md` as the message. Two friends is enough to report; three is the plan. Use only the tabs of the people who actually took part.

## Before the session

1. Fresh sheet: `python study/make_answer_sheet.py` (rebuilds a blank `answer_sheet.xlsx` from `sample/gold.json`). Keep it on the facilitator's laptop only. The `Key` tab is hidden. Never show it to a participant.
2. Copy the sample pack into a folder for the participant: `sample/term_sheet.pdf`, `sample/safe.pdf`, `sample/model.xlsx`, `sample/deck.pdf`, `sample/cap_table.csv`. **Do not copy `gold.json` or `make_sample.py`.** They contain the answers.
3. Print or open Appendix A (standards handout) and Appendix B (question sheet). Both conditions get both.
4. Start Round Check (`uvicorn web.backend.main:app --port 8601` after `cd web/frontend && npm ci && npm run build`, or the deployed URL) and open it in a fresh private browser window. Check that "Try the sample company" loads, then reload the page so the participant starts a new session. Note the reading mode shown in the header (No-LLM mode or the free hosted models).
5. Assign the order (see Counterbalancing) and write it in the participant tab, cell B3.
6. Make an empty folder `study/logs/` for the participants' `log.json` files. Keep it out of git: it holds what participants typed.

## Consent (read aloud, record the answer in B2 with the date)

> "This is a voluntary timed exercise for a student hackathon project. We record your answers, your times and a participant number (P1 to P3). We do not record your name. You can stop at any time without giving a reason. Results are published only as rows labelled P1 to P3 and their averages. Do you agree?"

No yes, no session.

## Who qualifies

A student who has read at least one term sheet or cap table before (a finance class counts) and has not seen this sample pack or the Round Check app. Record yes or no for prior term-sheet reading in B4.

## Condition M: manual (time limit 60 minutes)

The participant gets the sample pack, a spreadsheet (Excel, Google Sheets or LibreOffice), a PDF reader, a calculator, Appendix A and Appendix B. Web search is allowed for definitions. AI assistants are not allowed (ChatGPT, Copilot, Gemini, Claude, AI search summaries and similar).

Say: "Answer the six questions on the sheet using these files. Write each answer as soon as you have it and say 'done' so I can note the time. Work in order 1 to 6 if you can. You have 60 minutes."

## Condition R: Round Check (same six questions, time limit 60 minutes)

Same pack, Appendix A and Appendix B, plus Round Check open in a browser. The facilitator does not touch the keyboard.

1. The participant may open **How it works** (the 2-minute in-app demo) first. That time counts.
2. "Try the sample company". This reads all five files, including the existing SAFE (`safe.pdf`), so the SAFE clauses for Q6 are in the app.
3. The participant goes through the app's steps (lock guesses, confirm terms, reveal, report), decides every open point in the report, and answers the six questions from what it shows. A spreadsheet is allowed but not needed.
4. On the Report step, the participant answers the short feedback form if the app shows it (optional: their estimate of the manual time, whether a result changed a decision, what they would pay per round, their role, an optional comment with no names) and downloads the decision log (JSON). The facilitator saves it as `study/logs/P1.json` (P2, P3...). The log holds the server-measured `measured` block: minutes from files read to the report first opening (the time to a full answer, before any decision), minutes per step ("Open points" is complete only when every point has a decision), any point left "not decided yet", and the founder actions the server saw.

Say: "Answer the same six questions, this time using Round Check. Same rules: say 'done' after each answer. You have 60 minutes."

## Timing and what to record

- Use one clock (the laptop clock) for everything. Type times as `hh:mm`.
- **Start** (Q1 row, column F): the moment the participant opens the first file (M) or the app page (R). Start for Q2 to Q6 fills in by itself from the previous end time.
- **End** (column G): the time the participant says "done" for that answer. If they go back and change an answer, overwrite its end time. The total is the last end time minus the start, capped at 60. The split per question is approximate when they skip around.
- At 60 minutes, stop. Unanswered questions stay blank and score 0. Their total is 60.
- **Answer** (column C): type the participant's answer as written. For Q1 type the percentage (32.4, 0.324 and 32.4 % all work). For Q2 and Q3 type a plain number in EUR (6700000, not "6.7M").
- **Lists (Q5, Q6)**: after the session, open the hidden Key tab (right-click a tab → Unhide) and count items. Column D = items that match the key. Column E = items listed that are not in the key. Each key item counts once, however it is worded. Hide the Key tab again.
- **Notes (B5)**: any help you gave, app errors or reruns, the LLM provider, whether the time limit was hit, and anything that slowed them down for reasons outside the task (laptop, network).
- Do not give hints in either condition. If you have to clarify a question, give the same clarification to every participant and write it in B5.

## Scoring (the sheet does this with formulas)

| Q | Correct when | Tolerance |
|---|---|---|
| Q1 Founder A ownership after the round | within 0.5 points of the gold value | ±0.5 pp |
| Q2 Founder A payout at 20M | within 2 % of gold | ±2 % |
| Q3 Investor payout at 5M | within 2 % of gold | ±2 % |
| Q4 Runway after the round | within half a month | ±0.5 months |
| Q5 Deck vs model list | score = (matches − wrong extras) / 5, never below 0 | none |
| Q6 Non-standard clause list | score = (matches − wrong extras) / 4, never below 0 | none |

Accuracy per condition = mean of the six scores. The Summary tab shows per-participant minutes and accuracy, then the mean and median per condition.

## Counterbalancing (decision: one pack, alternating order)

There is only one synthetic pack. `sample/make_sample.py` hard-codes every number in the document text, so a second pack with the same difficulty would mean a second hand-written set of documents and a second gold file. We do not have one, so we do not claim one.

So every participant does both conditions on the same pack, and the order alternates:

- P0 (the owner) is always manual first.
- Roll a die for P1: 1 to 3 = manual first, 4 to 6 = Round Check first. P2 gets the other order. P3 gets the same order as P1.
- Write the order in B3 (`manual-first` or `agent-first`). `summarise.py` prints it next to each row.

What this does to the numbers, stated in the report:

- **Manual first, then Round Check.** The participant already knows what to look for, so the Round Check time is shorter than a cold run. This favours Round Check.
- **Round Check first, then manual.** The participant may remember the answers, so the manual time and accuracy are better than a cold run. This works against Round Check.
- With two or three people the two effects cannot be separated from person-to-person differences. Report each row with its order and do not claim statistical significance. n = 2 or 3 is a pilot, and P0 is an anecdote.

## After the session

1. Save the sheet. Run `python study/summarise.py` → prints the table and writes `study/results.md`. Run `python study/summarise.py --logs study/logs` → writes `study/results_app.md`: per participant the app-measured founder minutes, founder actions, refused inputs, errors against `sample/gold.json` (wrong confirmed terms or maths), and the feedback answers, then the median and range by role, with n stated.
2. Check B5 notes before quoting any number. A session with facilitator help or an app crash is reported with that note, not dropped quietly.
3. Copy the tables from `study/results.md` and `study/results_app.md` into the human-study results section of `docs/TIME_SAVED.md`, word for word, with the date and "P0 = owner, not blind". Do not round or restate the numbers. If only P0 ran, say "n = 1, owner only" there.
4. Only after that, quote a minutes-saved number in `docs/DEVPOST.md` or the video, and name `study/results.md` as its source.

---

## Appendix A: standards handout (give to the participant in both conditions)

These are the same short paraphrases Round Check compares against (`roundcheck/clauses.py`). Giving them to the manual condition too means the manual time does not include searching for standards. This makes the manual baseline faster, so any time saving we report is on the low side.

| Clause | Common seed / YC standard | Source |
|---|---|---|
| Liquidation preference | 1x non-participating: the investor gets its money back or its as-converted share, whichever is larger, not both. | mercury.com/blog/the-venture-capital-term-sheet |
| Participation | Standard preferred is non-participating. Participating preferred takes its preference and then also shares in what is left, sometimes up to a cap. | feld.com/archives/2005/01/term-sheet-liquidation-preference/ |
| Anti-dilution | Broad-based weighted average is market standard. Full ratchet is the outlier. | crv.com/content/term-sheet |
| Option pool | Often about 10 % at seed, usually carved out of the pre-money, so a top-up dilutes existing holders only. | mercury.com/blog/the-venture-capital-term-sheet |
| Pro rata | Lets the investor keep its percentage in later rounds. On a YC SAFE it sits in a separate side letter. | crv.com/content/term-sheet |
| MFN | YC's MFN SAFE has no valuation cap and no discount. The capped and discount forms have no MFN clause. | ycombinator.com/documents |
| Board | A common early board has three seats: one founder, one investor, one independent. Seed investors often take no seat or one. | crv.com/content/term-sheet |
| Founder vesting | Four years (48 months) with a one-year cliff. | mercury.com/blog/the-venture-capital-term-sheet |
| SAFE cap / discount | YC's post-money SAFE forms carry a valuation cap or a discount, not both. No interest, no maturity. | ycombinator.com/documents |

## Appendix B: question sheet (give to the participant in both conditions)

Company: Nordlys Robotics SAS (synthetic). Currency EUR. Founder A holds 45 % before any round.

Assumptions for everyone:
- The SAFE converts in this seed round.
- At an exit, unallocated option-pool shares receive nothing. No fees, no dividends.
- "The investor" means the seed (Series Seed Preferred) investors as one group.

1. What is Founder A's ownership after the SAFE converts and the seed round closes, including the option-pool top-up? (%)
2. How much does Founder A receive at a EUR 20M exit? (EUR)
3. How much do the seed investors receive at a EUR 5M exit? (EUR)
4. How many months of runway does the company have after the round closes, at the model's monthly burn?
5. List every number in the deck that disagrees with the financial model or the term sheet.
6. List every clause in the term sheet or the SAFE that differs from the standards handout (Appendix A).

Say "done" after each answer.
