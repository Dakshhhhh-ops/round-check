# Round Check

**Tagline:** Round Check reads your term sheet, model and deck. You guess your dilution and payout first, code does the maths, and you decide every open point yourself.

**Why not just ask ChatGPT?** A chat model can read a term sheet, but you cannot tell a figure it read from one it made up, and it can get the sum wrong. In Round Check AI only reads and plans. Code checks every quote against the document and calculates every number. You guess first, so you see where your own picture was off.

**Who it is for:** a pre-seed or seed founder who has a term sheet or SAFE in hand and must reply to the investor within the next 7 days.

**First pilot run (n=1, a student, sample company, 18 Dec 2026):** 2.5 minutes from files to the full report. They guessed a EUR 2M payout at a EUR 20M sale (the maths says EUR 6.68M) and 4 months of runway (31). Asked "would you sign this as it is?", they said yes before the numbers and no afterwards, wanting key terms clarified and renegotiated. One run shows what happened once; it is not a statistical result.

**Time saved:** not measured, because nobody has timed the same check by hand yet. Measured on the React app (script, not people, 18 Dec 2026): about 0.4 s of app compute per sample run, and **8 founder actions** from opening the app to the full report (11 when typing your own guesses), down from 53 before the same-day redesign.

**Cost per run:** EUR 0; on average 2.2 calls and 3,619 tokens per document (held-out set 5 on the free hosted chain, `eval/results_heldout5_hosted_2026-12-18_after.json`), plus 1 to 5 calls for each goal you give the agent.

## Links

<!-- OWNER: replace the two placeholders below before submitting. -->
- Demo video: [watch on YouTube](https://youtu.be/CWByKFqcFWA) (2:52)
- Live app: [round-check.onrender.com](https://round-check.onrender.com) (steps in [docs/DEPLOY.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/DEPLOY.md)). No key needed: "Try the sample company" works in No-LLM mode.
- Repo: https://github.com/Dakshhhhh-ops/round-check
- Architecture diagram: [docs/ARCHITECTURE.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/ARCHITECTURE.md)
- AI Disclosure: [docs/AI_DISCLOSURE.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/AI_DISCLOSURE.md)
- Time-Saved Report: [docs/TIME_SAVED.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/TIME_SAVED.md)
- Human Judgment: [docs/HUMAN_JUDGMENT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/HUMAN_JUDGMENT.md)
- Responsible AI: [docs/RESPONSIBLE_AI.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/RESPONSIBLE_AI.md)
- Evaluation: [docs/EVAL.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL.md) (sample) and [docs/EVAL_HELDOUT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL_HELDOUT.md) (held-out)

## Inspiration

Two CRV pages started this. In the Trados case the company sold for $60M against a $57.9M liquidation preference, preferred holders took $52.2M, and common stockholders got nothing ([CRV](https://www.crv.com/content/liquidation-preference)). A headline valuation hides that. A payout table across exit values shows it.

CRV also says investors check your deck, model and data room against each other, and when the ARR figures differ, they stop trusting all of them ([CRV](https://www.crv.com/content/red-flags-investors)).

Founders do this check by hand in a spreadsheet. We automated the reading and the arithmetic and left the decisions with the founder.

## What it does

1. You lock three guesses first: dilution, payout at a 20M exit, runway bought.
2. It reads the term sheet or SAFE (PDF/DOCX), the model (XLSX) and the deck (PDF). Each term comes with a quote and page; a quote not found word for word is dropped. Click the page next to a quote to open that page's text with the quote marked.
3. You check the terms against their quotes: one tick per document for the clearly read values, and one tick for each uncertain term that moves a number. Uncertain terms that move no number do not block; the report labels them "not checked by the founder".
4. Plain Python computes SAFE conversion, the priced round with pool top-up, payouts at five exits (2, 5, 10, 20 and 50M), and runway, next to your guesses.
5. It lists deck claims more than 5 % off the model, and clauses that differ from public standards (YC, CRV, Mercury, Brad Feld). For each differing clause it shows what the standard term would change for you in EUR at each exit. The report is already complete at this point. You decide each open point with one click, costliest first; a written reason is needed only to accept a non-standard clause or to say the deck is right. Undecided points say "not decided yet". No resolve-all button.
6. **You give the agent a goal**: "at least €7.3M if we sell for €20M, and the investor won't move on the valuation". You confirm it. The agent then picks term changes to try, code refuses the ones you ruled out and calculates the rest, and the agent learns from the results for up to four rounds. Code cuts each ask to the smallest that still works. You see every step, and it tells you when a goal is out of reach. You can also ask "what if?" about one change in your own words ("participation capped at 2x, or 1x non-participating?"). The what-if agent turns the question into scenarios, each change tied to your exact words. You confirm the reading, the round maths runs each scenario, and you see your ownership and payout change at every exit. You can add a scenario to the negotiate list. Before you ask anything, the report also shows the counter-offers it has already tried, one changed term each. Move the sale price and see what each one is worth: on the sample, capping participation at 2x pays the founder as much as removing it at a EUR 20M sale, and nothing at EUR 10M. Nothing goes on your list until you click.
7. It says when it is not sure or cannot do something. If the spreadsheet holds several cash or burn values, it shows them and asks which one to use. If the documents are in different currencies, it stops instead of adding them. A pool stated on the pre-money is restated and explained. Clauses it does not calculate (cumulative dividends, redemption, pay-to-play, leaver terms and others) are listed with their quote under "Not included in these numbers". Investors who are paid first can be ranked, checked against CRV's published example.
8. You download a negotiate list, a JSON decision log and a token log. "Save and finish later" gives you a file to continue from another day; nothing is kept on the server.

On the synthetic sample (Nordlys Robotics SAS), Founder A goes from 45 % to 32.4 % and runway from 11 to 31 months. At a 20M exit Founder A gets EUR 6.68M; the demo guess was EUR 7.5M. The deck claims €600k ARR; the model's MRR × 12 gives €456k. One clause carries most of the money: the term sheet's 1x participating preference (3x cap) instead of the market-standard 1x non-participating ([CRV](https://www.crv.com/content/liquidation-preference)) costs Founder A EUR 693,758 at a 20M exit and EUR 737,118 at 10M (computed on the synthetic sample, not money anyone has saved). It gives no advice, and every screen says so.

## How we built it

A React frontend (TypeScript, Vite) and a FastAPI backend over eight small Python modules, shipped as one Docker container. The backend enforces every founder checkpoint itself, so no screen can skip one. A **How it works** button explains the five steps in plain words. The LLM only turns document text, or a what-if question, into JSON fields with quotes. Maths, reconciliation and clause comparison are pure code. We scored everything against a synthetic company with five planted conflicts and an answer key (`sample/gold.json`), then against held-out documents the rules were never tuned on.

**Provider chain** (`roundcheck/llm.py`): Groq (`openai/gpt-oss-120b`, then `gpt-oss-20b`, each with its own free limit), then Gemini (`gemini-2.5-flash-lite`), then OpenRouter (2 `:free` models in turn), then local Ollama (`qwen3:4b`), then regex. A provider with no key is skipped. A 429 or 5xx moves to the next entry, and the call log records what it fell back from. Outside local-only mode, Ollama is tried only if a 1-second probe answers, so a hosted app never hangs on it. "Local only" sends text to Ollama and nowhere else. The on-disk answer cache is off in the app; only the eval scripts opt in.

**Goal agent** (`roundcheck/goal.py`): a loop with a budget. The model gets the goal, today's terms and all results so far, and answers with up to three experiments: try a set of changes, or find the smallest change of one term that reaches the goal. Code refuses anything the founder ruled out or out of range and tells the model why. It stops at three packages, after four rounds, or when the model repeats itself. Every "reached" is recalculated by code, changes the goal does without are dropped, and the rest are shrunk. If the model fails half way, its results are kept; if it finds nothing, a fixed search takes over. The model's own sentence is shown next to each step, unless it contains a number code did not give it. Tested on six goals: all read correctly, no ruled-out term touched ([EVAL_HELDOUT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL_HELDOUT.md#the-goal-agent-18-dec)).

**What-if questions** (`roundcheck/whatif.py`): plan, verify, repair, confirm, act. The model plans: it turns the founder's question into up to 4 scenarios of term changes, and each change must copy the words of the question it comes from. Code verifies: the term must be one the maths can change for this instrument, the value must be in range, and the quoted words must be in the question. Anything that fails goes back to the model once, with the list of problems; what still fails is shown to the founder, never guessed (for example "Not modelled: drop the board seat"). The founder ticks that the reading is what they meant, and only then do the tools run: each scenario is one call to the same `compute()` as the reveal. A fixed sensitivity sweep runs one change at a time and ranks the terms by how much they move the founder's payout. The model never produces a number. With no model, a regex planner does the same job. Tried live on 16 Dec with OpenRouter `nvidia/nemotron-3.5-super-vl:free`: "2x cap, or 1x non-participating" became two scenarios; "pre-money to 10 million and pool to 8 percent" was read with the words spelled out; for "drop the board seat and pool is ten percent" the repair call fixed the first answer and the board seat was reported as not modelled.

**Follow-up call** (`roundcheck/extract.py`): every LLM value passes a gate. The quote must be on the page word for word, and a number must appear in its quote. Keys that fail the gate, keys the maths needs, and keys this instrument normally states but that came back missing (`EXPECTED_KEYS`) go back to the model in one `follow-up` call, with only the pages that mention them. Its answers pass the same gate. One round, then stop: whatever is still missing comes from regex or shows as "not found" for the founder to type in. On held-out sets 2 and 3 it did not raise the score (see EVAL_HELDOUT.md).

**Injection guard** (`extract.strip_injections`): sentences addressed to an AI reader ("ignore previous instructions ...") are cut before any reader sees the page, and the founder is warned. Added after held-out set 3 showed a body-text injection could change a regex-read value.

## Challenges we ran into

Regex is free but brittle. On the sample, the first run read the SAFE cap as 250,000 (the next line's purchase amount) and missed participation. The maths refused to run rather than print a wrong table. That is why the confirm step exists.

The regex rules were then fixed against the sample, so a good sample score proves little. We wrote held-out documents (below), and the first run there showed the gaps.

Local qwen3:8b on a 6 GB laptop GPU took about 4 minutes per term sheet, and timed out or dropped the connection on several held-out documents ([EVAL_HELDOUT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL_HELDOUT.md)). We switched the default to qwen3:4b, added the Ollama probe and put the hosted free models first.

## Accomplishments that we're proud of

- 377 backend tests pass (including 14 that reproduce published SAFE and liquidation-preference worked examples), 1 live LLM test skipped by default (`python -m pytest -q`, 18 Dec 2026), including the API tests that drive the sample end to end and try to skip each gate.
- No key, no network, regex only, on the sample (`python scripts/eval_sample.py`): 17/17 terms, 6/6 deck claims (plus 1 extra, TAM, which is not compared), 5/5 planted conflicts, 0 false conflicts, 5/5 maths checks against gold, in 2.1 s, almost all of it PDF parsing (16 Dec 2026). These rules were fixed against this sample, so see the held-out numbers below.
- With local qwen3:8b on the sample (9 Dec, [EVAL.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL.md)): 11/11 term-sheet terms, 6/6 deck claims, 5/5 planted conflicts, 0 false ones, using 5,501 tokens over 3 calls.
- Every failure is written up in EVAL.md and EVAL_HELDOUT.md.

### Held-out extraction (documents the rules were not tuned on)

Regex only (`python scripts/eval_heldout.py --regex`, scored per key against the gold files in `eval/`):

| Run | Terms correct | Precision | Recall | Notes |
|---|---|---|---|---|
| Set 1, first run (8 docs) | 39 / 57 | 0.929 | 0.684 | 0 invented keys; French BSA AIR 5/5; messy table 1/9 |
| Set 1 after fixes (fitted, not held out) | 57 / 57 | 1.0 | 1.0 | rules tuned on these same documents |
| Set 2, first run (6 docs + 2 decks, written after the fixes; `--set 2`) | 25 / 44 | 0.893 | 0.568 | 0 invented keys; deck claims 6 / 10 (precision 1.0, recall 0.6); from `eval/results_heldout2_first_run.json` |

The fitted row only shows that the misses are fixed. The first-run rows are the honest generalisation numbers.

Same set 2 with the free hosted model chain plus regex fill (`python scripts/eval_heldout.py --set 2 --hosted`, 15 Dec, `eval/results_heldout2_hosted_2026-12-15.json`):

| Run | Terms correct | Precision | Recall | Deck claims | Notes |
|---|---|---|---|---|---|
| Set 2, hosted free LLM + regex | 32 / 44 | 0.914 | 0.727 | 10 / 10 | 12 calls, all answered; 4 were repair calls; 21 s per document; the quote check rejected 12 LLM values (2 quotes not word for word, 10 values not in their quote) |

The regex score on set 2 was the same before and after the code changes made between the two runs (25 / 44 both times), so set 2 was not used to tune the rules. The LLM adds 7 terms and 4 deck claims over regex alone. The board-seat count is still the weakest key (1 of 3).

Latest, 16 Dec, after the follow-up call (`eval/results_heldout{2,3}_{regex,hosted}_2026-12-16_after.json`): set 2 hosted 33 / 44 (recall 0.750), regex 25 / 44 (0.568); set 3 (6 new term documents and 1 deck, incl. two planted prompt injections) hosted 38 / 48 (0.792), regex 24 / 48 (0.500). So about 1 in 4 or 5 terms is still missed on unseen documents with the hosted chain.

**Newest number, 18 Dec, on a new set nobody had tuned on (set 5, 8 term documents and a deck): 55 of 60 terms, no wrong value, and 7 of 7 deck claims.** The same set scored 44 of 60 before the day's changes. One run per side.

**Set 4, earlier on 18 Dec, with the smaller model: three runs in a row on set 4, 40, 41 and 40 of 47 terms (average 40.3, recall 0.86, precision 0.976) and 6 / 6 deck claims each time.** One wrong value per run, the same one. One of the 47 terms was fixed with its error in view; without it the runs score 39, 40 and 39 of 46. Details and files in EVAL_HELDOUT.md.

**Earlier the same day, one run (set 4, written and scored before the last extraction change: 7 synthetic documents including a DOCX term sheet, a bare-cell table and a 4-page term sheet).** The free hosted chain plus regex extracts 40 / 47 terms (precision 0.93, recall 0.85; before the change 38 / 47, precision 0.95, recall 0.81) and 6 / 6 deck claims; regex alone gets 20 / 47 (`eval/results_heldout4_{regex,hosted}_2026-12-18_after2.json`). Recall went up and precision went down a little (2 wrong values became 3); the three wrong values are listed in EVAL_HELDOUT.md and were unfixed at that point. Sets 2 and 3 rose to 39 / 44 and 45 / 48 hosted after the same change, but those rules were fitted with sets 2 and 3 in view, so they are not generalisation numbers. A bare table cell like "12%" is accepted only when the same row names the term, and the founder sees the whole row as the quote. `extract.extract_many` reads the term sheet, SAFE and deck in parallel: in the evaluation script, hosted extraction of the sample went from 85 s to 46 s (same code, same day, one run each). The app still reads the deck at a later step.

## How it compares

**Why not Carta or a spreadsheet?** A cap-table tool such as Carta, or a spreadsheet, does the round maths well once the terms are typed in. Round Check does the steps around that maths: it reads the terms out of the documents and shows the quote for each one, it checks the deck against the model, and it prices each non-standard clause in EUR at each exit. It also makes the founder commit to a guess before showing the answer. It is a check to run before replying to the investor, not a cap-table system of record.

Round maths is not new. Cap-table tools and spreadsheet templates model a round once you type the terms in, and open-source round calculators exist (dansemler/term-sheet-analyzer, spillpoint). Closing.WTF ([Devpost](https://devpost.com/software/closing-wtf)) flags off-market clauses with citations, for mortgage closing documents. Steelman ([GitHub](https://github.com/aaditkedia/steelman)) reads a founder's deck and asks mock-partner questions. Analysts have deck-consistency tools too (Macabacus Deck Check, UpSlide, Model ML AutoCheck; we saw these in search results only and did not test them). What we did not find in one tool: the term sheet, the founder's own model and the deck read together, with the deck reconciled against the model; extraction where every value carries a quote checked word for word; a guess locked before the maths, to calibrate the founder's instinct; and the cost of each non-standard clause in EUR at each exit. Source: our research notes (`idea_research.md` and panel notes, 9 Dec 2026), not a market study.

## What we learned

A quote check catches invented quotes but not wrong labels on real quotes. A locked guess costs three input boxes, and it gives the founder something to compare the maths against. A clear refusal (scanned PDF, amount above the cap) is better than a confident wrong table, and an approximation is fine only when it says so (a pre-money SAFE is computed with an effective post-money cap and labelled approximate).

## What's next

- Run the timed study in TIME_SAVED.md: the owner's own baseline, then 2-3 friends (kit in `study/`).
- Exact pre-money SAFE conversion and whole-share rounding.
- European standards next to the US ones, since our sample is a French SAS.

## How it maps to the judging criteria

| Criterion | Where to look |
|---|---|
| Business value and time saved (25 %) | Replaces a 9-step manual check ([TIME_SAVED.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/TIME_SAVED.md)). Measured so far on the React + FastAPI app, by script on one laptop (`python scripts/time_app_run.py --runs 5 --ui`, 18 Dec 2026, `eval/results_app_run_2026-12-18.json`): the full sample flow's compute has a median of 0.4 s over 5 runs with no key, most of it PDF parsing. Reaching the full report takes 8 founder actions (11 when typing your own guesses) and deciding all 9 open points takes 17 (20), against 53 to reach the report before the same-day redesign. The server's step timers and action counts now go into every `log.json`, so the study will measure real founders the same way. One pilot user (n=1, a student) reached the report in 2.5 minutes. The manual baseline is not measured yet, so no time-saved number is claimed; the study kit is in `study/`. On the sample, the clause cost lines show that for Founder A a standard non-participating preference, instead of 1x participating with a 3x cap, would pay EUR 737,118 more at a 10M exit and EUR 693,758 more at 20M, and a 10 % pool instead of 12 % would add 0.95 ownership points (computed with `roundcheck.maths` in the app's call order). These are computed differences on synthetic numbers, not money anyone has saved. |
| Human judgment by design (20 %) | Friction sits where money or uncertainty is: locked guesses, an own tick on every uncertain term that moves a number, a written reason to accept a non-standard clause or call the deck right, undecided points shown as "not decided yet", no resolve-all, and "would you sign this?" asked before and after the numbers so a changed mind is recorded. Each checkpoint is matched to a documented past case, with its limit ([HUMAN_JUDGMENT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/HUMAN_JUDGMENT.md)). |
| Agent design and reliability (20 %) | LLM only extracts and plans; verbatim quote check; one follow-up call; injection guard; **goal agent** that tries term changes, learns from the results and stops on a budget, with every result checked by code; free provider chain (6 entries) plus regex; refuse paths; 377 tests; 55 of 60 terms on a new held-out set (44 before); answer key and held-out sets ([ARCHITECTURE.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/ARCHITECTURE.md), [EVAL.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL.md), [EVAL_HELDOUT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL_HELDOUT.md)). |
| Frugality and accessibility (15 %) | Free tiers or local Ollama only, 3 extraction calls per sample run (8,851 tokens on the hosted chain, 15 Dec), EUR 0 per run, sample mode with no key, plain-text version of the diagram. |
| UX (10 %) | 8 actions to the full report on the sample, five short steps, every detail one click away, **How it works** in plain words, plain error messages with a next step, quote and page on every card, guess vs maths side by side, counter-offers on a sale-price slider, each quote opens in its page. |
| Docs and responsible AI (10 %) | Synthetic data only, in-memory processing with no LLM cache in the app, local-only mode, listed limitations and failure cases ([RESPONSIBLE_AI.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/RESPONSIBLE_AI.md), [AI_DISCLOSURE.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/AI_DISCLOSURE.md)). |

## Built with

python, fastapi, uvicorn, react, typescript, vite, docker, pdfplumber, openpyxl, python-docx, requests, fpdf2, pytest, groq, gemini, openrouter, ollama, qwen3
