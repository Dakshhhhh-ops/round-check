# Round Check

![Round Check: Founder A's payout at each exit on the synthetic sample, guess vs maths](docs/img/cover.png)

**Try it:** [round-check.onrender.com](https://round-check.onrender.com) · [demo video - link after upload] · runs with no key (sample mode)

1. **For** a pre-seed or seed founder with a term sheet or SAFE to answer this week.
2. **One run gives you** your dilution, your payout at five exit values, the runway the round buys, where your deck disagrees with your model, and what each non-standard clause costs you in EUR.
3. **EUR 0 per run.** Free models only, or fully local with Ollama; the sample company runs with no key at all.
4. **You get the full answer first, then you decide.** You lock your guesses before any number is shown. You then compare each document's values with their quotes in one tick, and tick one by one only the uncertain terms that change the numbers. The report opens as soon as the maths has run. Points you have not decided say "not decided yet" and are never treated as accepted.
5. **Time saved: not yet measured with people (n=0).** The timed study kit is ready in [study/](study/PROTOCOL.md). Measured on the React app (script, not people, 18 Dec 2026): about 0.4 s of app compute per sample run, and **8 founder actions** from opening the app to the full report (11 when typing your own guesses), down from 53 before the same-day redesign. See [TIME_SAVED.md](docs/TIME_SAVED.md).

**Docs:** [Architecture](docs/ARCHITECTURE.md) · [Runbook](docs/RUNBOOK.md) · [AI disclosure](docs/AI_DISCLOSURE.md) · [Time saved](docs/TIME_SAVED.md) · [Human judgment](docs/HUMAN_JUDGMENT.md) · [Responsible AI](docs/RESPONSIBLE_AI.md) · [Eval: sample](docs/EVAL.md) · [Eval: held-out](docs/EVAL_HELDOUT.md) · [Deploy](docs/DEPLOY.md) · [Devpost text](docs/DEVPOST.md) · [Module contract](docs/CONTRACT.md) · [Study kit](study/PROTOCOL.md)

**Not legal or financial advice.** Round Check shows numbers, quotes and public standards. It does not tell you what to do.

## What the agent decides, what code decides, what you decide

```
documents ─► EXTRACT (LLM) ─► VERIFY QUOTE (code) ─► REPAIR / FOLLOW-UP (LLM, bounded) ─► YOU CONFIRM ─► ROUND MATHS (code)
your question ─► WHAT-IF AGENT: PLAN (LLM) ─► VERIFY (code) ─► REPAIR (LLM, once) ─► YOU CONFIRM ─► MATHS PER SCENARIO (code) ─► COMPARE
```

| Who | Decides |
|---|---|
| **The agents** (free LLMs) | Which text in your documents is a term, its value and the quote behind it. The **what-if negotiation agent** turns your counter-offer question ("what if participation is capped at 2x?") into scenarios of term changes, each tied to your own words. |
| **Code** (plain Python) | Whether each quote appears word for word and supports its value (if not, the value is dropped or re-asked once). Every number: SAFE conversion, the priced round with pool top-up, payouts, runway, deck-vs-model gaps, each clause's cost in EUR. The model never produces a number. |
| **You** | Your three guesses, one tick per document for the clearly read terms, a tick for each uncertain term that moves a number, each conflict and differing clause (a written reason only when you accept a non-standard clause or say the deck is right), and which what-if scenarios to run. |

## The problem

A founder raising a seed round usually has three documents open: the investor's term sheet or SAFE, their own financial model, and their deck. The money questions sit across all three. They are hard to answer by hand.

- **The terms behind the headline price.** CRV's page on liquidation preferences uses the Trados case. Trados sold for $60 million. The preferred holders had a $57.9 million preference and took $52.2 million, and common holders got nothing. CRV's summary: "Below the total stack, common receives nothing regardless of structure." ([CRV, liquidation preference](https://www.crv.com/content/liquidation-preference)) A founder who looks only at the pre-money valuation does not see this coming. You need a payout table across several exit values.
- **Numbers that do not match.** CRV's red-flags page says investors check the numbers in your deck, your model and your data room against each other. When the deck shows one ARR figure, the model another and the bank statements a third, investors stop trusting all of them. ([CRV, red flags investors look for](https://www.crv.com/content/red-flags-investors))

Today a founder handles this with a hand-built spreadsheet, a manual read of the deck against the model, and a read of the term sheet against whatever standard they can find. See [docs/TIME_SAVED.md](docs/TIME_SAVED.md).

## What it does

1. **You lock your guesses first.** Before anything is computed, you write down three numbers: your dilution, your payout at a 20M exit, and the months of runway the round buys. You compare them with the maths later.
2. **It reads the documents.** It pulls text from the PDF or DOCX and labelled cells from the XLSX model. If the model holds several cash or burn values, it asks you which one to use. One LLM call per document extracts the terms and the deck claims, after sentences addressed to an AI reader are cut. Each value comes with a quote, and the code checks that the quote appears word for word in the document. If it doesn't, the value is dropped. For a term sheet or SAFE, at most one follow-up call re-asks only for dropped keys and keys this kind of document normally states but that came back missing.
3. **You confirm the terms that matter.** Each term is shown with its quote and page, and you can edit it. One tick per document covers the values whose quote checked out. An uncertain, edited or missing term needs its own tick if the maths or a clause cost reads it. Other uncertain terms, such as pro rata or board seats, do not stop you; the report lists them as "not checked by the founder". If the documents mix currencies, it stops and says which amount is in which currency.
4. **Code does the maths.** Plain Python, no LLM: SAFE conversion, the priced round with the option-pool top-up, payouts at five exit values after the liquidation preference, and runway. Your guesses are shown next to the results, with every step of the maths.
5. **It lists the conflicts and the clause differences.** Deck claims more than 5 % away from the model are shown with the deck quote, the model cell and the arithmetic. Clauses that differ from a public standard are shown with the quote, the source link and what the standard term would change for you in EUR at each exit. These are the open points, costliest clause first. You decide each one with a click, now or later. A written reason is required only to accept a clause that departs from the standard, or to say the deck is right. There is no "resolve all" button. Every quote has a page link that opens the text of that page with the quote marked.
6. **You ask "what if?".** On the report step you type a counter-offer in your own words, for example "what if participation is capped at 2x, or 1x non-participating?". A free model turns it into term changes, each tied to the exact words of your question. Code checks every change, and the model gets one repair call for what fails (pattern matching does this in No-LLM mode). You tick that the reading is what you meant, then the same round maths runs once per scenario and shows your ownership and payout change at each exit. A side panel shows which single term moves your payout most. You can add a scenario to the negotiate list.
7. **It says what it left out.** Clauses that can change your payout but are not in the maths, such as cumulative dividends, redemption or pay-to-play, are listed with their quote under "Not included in these numbers".
8. **You get a report.** "Save and finish later" in the menu gives you a file to continue from another day. A negotiate list as markdown, a JSON decision log, and a log of every LLM call with its token counts.

## Quick start

The app is a React frontend served by a FastAPI backend, one process, one URL. Python 3.11 or newer, Node 20 or newer.

```bash
pip install -r requirements.txt
cd web/frontend && npm ci && npm run build && cd ../..
uvicorn web.backend.main:app --port 8601     # open http://localhost:8601
```

Or with Docker: `docker build -t round-check . && docker run --rm -p 8601:7860 round-check`. Hosting: [docs/DEPLOY.md](docs/DEPLOY.md). Dev mode with hot reload: [docs/RUNBOOK.md](docs/RUNBOOK.md#run-locally).

- **New here?** Click **How it works** in the header for a 2-minute walk-through before you start.
- **Sample mode needs no key.** Choose "Try the sample company" to load Nordlys Robotics SAS, a synthetic French company. With no key and no local Ollama, extraction uses the regex fallback.
- **Optional free keys.** Set any of `GROQ_API_KEY`, `GEMINI_API_KEY` or `OPENROUTER_API_KEY` as environment variables, or paste your own free keys under **Settings** in the app. Providers without a key are skipped.
- **Local only.** Install [Ollama](https://ollama.com), run `ollama pull qwen3:4b`, and choose "Local Ollama" under **Settings**. Your documents then never leave your machine. Another local model: set `ROUNDCHECK_OLLAMA_MODEL`.

Run the tests and the sample evaluation:

```bash
pip install -r requirements-dev.txt     # adds pytest
python -m pytest -q
python scripts/eval_sample.py           # regex only, no key, no network
python scripts/eval_sample.py --local   # LLM extraction on local Ollama
```

Rebuild the sample files: `python sample/make_sample.py`.

## Libraries and sources

All libraries below existed before this project. We used no template or starter repo.

| Library | Licence | Used for |
|---|---|---|
| [FastAPI](https://fastapi.tiangolo.com) | MIT | the HTTP API (`web/backend`) |
| [uvicorn](https://www.uvicorn.org) | BSD-3-Clause | serving the API and the built frontend |
| [python-multipart](https://github.com/Kludex/python-multipart) | Apache-2.0 | file uploads |
| [React](https://react.dev) | MIT | the frontend (`web/frontend`) |
| [Vite](https://vite.dev) | MIT | building the frontend |
| [TypeScript](https://www.typescriptlang.org) | Apache-2.0 | frontend code |
| [Motion (framer-motion)](https://motion.dev) | MIT | frontend transitions |
| [Fontsource](https://fontsource.org): Source Serif 4, IBM Plex Sans, IBM Plex Mono | SIL OFL 1.1 | fonts, self-hosted |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | MIT | text from PDF pages |
| [openpyxl](https://openpyxl.readthedocs.io) | MIT | reading the XLSX model; writing the sample model |
| [python-docx](https://github.com/python-openxml/python-docx) | MIT | text from DOCX term sheets |
| [requests](https://requests.readthedocs.io) | Apache-2.0 | HTTP calls to the LLM providers |
| [fpdf2](https://github.com/py-pdf/fpdf2) | LGPL-3.0 | writing the sample PDFs |
| [pytest](https://pytest.org) | MIT | tests (`requirements-dev.txt` only) |
| [httpx](https://www.python-httpx.org) | BSD-3-Clause | API tests with FastAPI's test client (`requirements-dev.txt` only) |
| [Vitest](https://vitest.dev), [Testing Library](https://testing-library.com) | MIT | frontend tests (dev only) |
| [playwright](https://playwright.dev/python/) | Apache-2.0 | rendering the PNGs in `docs/img/` (`make_images.py`); not an app dependency |

The public standards in `roundcheck/clauses.py` are short paraphrases, not copied text. They come from:

- Y Combinator, SAFE documents: https://www.ycombinator.com/documents
- CRV, term sheet guide: https://www.crv.com/content/term-sheet
- Mercury, the venture capital term sheet: https://mercury.com/blog/the-venture-capital-term-sheet
- Brad Feld, term sheet liquidation preference: https://feld.com/archives/2005/01/term-sheet-liquidation-preference/

The problem statement cites the two CRV pages linked above.

## Data

The repo contains synthetic data only. Nordlys Robotics SAS, its holders ("Founder A", "Founder B", "ESOP", "Angel 1") and "Investor 1" are invented. No third-party personal data is used.

## Licence

MIT. See [LICENSE](LICENSE).
