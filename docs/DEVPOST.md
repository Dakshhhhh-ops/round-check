# Round Check

**Tagline:** Round Check reads your term sheet, model and deck. You guess your dilution and payout first, code does the maths, and you decide every flag yourself, with a reason.

## Links

- Demo video: [link placeholder]
- Live app: [link placeholder]
- Repo: https://github.com/Dakshhhhh-ops/round-check
- Architecture diagram: [docs/ARCHITECTURE.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/ARCHITECTURE.md)
- AI Disclosure: [docs/AI_DISCLOSURE.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/AI_DISCLOSURE.md)
- Time-Saved Report: [docs/TIME_SAVED.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/TIME_SAVED.md)
- Human Judgment: [docs/HUMAN_JUDGMENT.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/HUMAN_JUDGMENT.md)
- Responsible AI: [docs/RESPONSIBLE_AI.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/RESPONSIBLE_AI.md)

## Inspiration

Two CRV pages started this. In the Trados case the company sold for $60M against a $57.9M liquidation preference, preferred holders took $52.2M, and common stockholders got nothing ([CRV](https://www.crv.com/content/liquidation-preference)). A headline valuation hides that. A payout table across exit values shows it.

CRV also says investors check your deck, model and data room against each other, and when the ARR figures differ, they stop trusting all of them ([CRV](https://www.crv.com/content/red-flags-investors)).

Founders do this check by hand in a spreadsheet. We automated the reading and the arithmetic and left the decisions with the founder.

## What it does

1. You lock three guesses first: dilution, payout at a 20M exit, runway bought.
2. It reads the term sheet or SAFE (PDF/DOCX), the model (XLSX) and the deck (PDF). Each term comes with a quote and page; a quote not found word for word is dropped.
3. You confirm or edit every term before anything runs.
4. Plain Python computes SAFE conversion, the priced round with pool top-up, payouts at five exits, and runway, next to your guesses.
5. It lists deck claims more than 5 % off the model and clauses that differ from public standards (YC, CRV, Mercury, Brad Feld). You decide each one with a reason. No resolve-all button.
6. You download a negotiate list, a JSON decision log and a token log.

On the synthetic sample (Nordlys Robotics SAS), Founder A goes from 45 % to 32.4 % and runway from 11 to 31 months. The deck claims €600k ARR; the model's MRR × 12 gives €456k. It gives no advice, and every screen says so.

## How we built it

Streamlit over six small Python modules. The LLM only turns document text into JSON fields with quotes, one call per document, trying Groq, Gemini, OpenRouter free models, then local Ollama (qwen3:8b), then regex. Maths, reconciliation and clause comparison are pure code. We scored everything against a synthetic company with five planted conflicts and an answer key (`sample/gold.json`).

## Challenges we ran into

Regex is free but brittle: it read the SAFE cap as 250,000 (the next line's purchase amount), missed participation, and flagged a false burn conflict. The maths refused to run rather than print a wrong table. That is why the confirm step exists.

Local qwen3:8b timed out on its cold first call (180 s) and returned `SAFE_post` instead of `safe_post`, which isn't validated yet.

Our maths and our answer key disagree at the 5M exit (2,648,078 vs 2,681,818) over the converted SAFE's preference. The app states its assumption.

## Accomplishments that we're proud of

- 82 tests pass (1 live LLM test skipped by default).
- With local qwen3:8b: 11/11 term-sheet terms, 6/6 deck claims, 5/5 planted conflicts, 0 false ones, using 5,501 tokens over 3 calls.
- With no key and no network: the regex path runs in 2.3 to 2.8 s and finds 4 of 5 conflicts.
- Every failure above is written up in [EVAL.md](https://github.com/Dakshhhhh-ops/round-check/blob/main/docs/EVAL.md).

## What we learned

A quote check catches invented quotes but not wrong labels on real quotes. A locked guess costs three input boxes, and it gives the founder something to compare the maths against. A clear refusal (scanned PDF, pre-money SAFE, amount above the cap) is better than a confident wrong table.

## What's next

- Run the timed study in TIME_SAVED.md with 3 participants. Manual time and agent time are [to be measured].
- Validate text labels against allowed values.
- Pre-money SAFE conversion and whole-share rounding.
- European standards next to the US ones, since our sample is a French SAS.

## How it maps to the judging criteria

| Criterion | Where to look |
|---|---|
| Business value and time saved (25 %) | Replaces a 9-step manual check (TIME_SAVED.md). Compute 2.3 to 2.8 s; founder time saved [to be measured]. |
| Human judgment by design (20 %) | Locked guesses, a confirm gate on every term, a choice and reason on every conflict and clause, no resolve-all (HUMAN_JUDGMENT.md). |
| Agent design and reliability (20 %) | LLM only extracts; verbatim quote check; 4 providers plus regex; refuse paths; 82 tests; answer key (ARCHITECTURE.md, EVAL.md). |
| Frugality and accessibility (15 %) | Free tiers or local Ollama only, about 5,500 tokens and 3 calls per run, sample mode with no key, plain-text version of the diagram. |
| UX (10 %) | Steps in a fixed order, quote and page on every card, guess vs maths side by side, payout chart across five exits. |
| Docs and responsible AI (10 %) | Synthetic data only, in-memory processing, local-only mode, listed limitations and failure cases (RESPONSIBLE_AI.md, AI_DISCLOSURE.md). |

## Built with

python, streamlit, pdfplumber, openpyxl, python-docx, pandas, altair, requests, fpdf2, pytest, groq, gemini, openrouter, ollama, qwen3
