# Round Check

**Know what a funding round costs you, before you sign.**

> **Why not just ask ChatGPT?** A chat model can read a term sheet, but you cannot see whether a figure was read or made up, and it can get the sum wrong. Here AI only reads and plans. Code checks every quote against your document and calculates every number, and you guess first, so you see where your own picture of the deal was off.

Round Check reads a founder's term sheet, financial model, pitch deck and cap table. It shows what they give up, what they take home at each sale price, how long the money lasts, and which clauses to push back on. Every value read from a document comes with its quote, and every number is calculated by plain code, not by an AI model.

[![Live app](https://img.shields.io/badge/live_app-round--check.onrender.com-1d4e8f)](https://round-check.onrender.com)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-555)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-555)
![Cost per run: EUR 0](https://img.shields.io/badge/cost_per_run-EUR_0-2e7d4f)

[**Try the live app**](https://round-check.onrender.com) · Demo video: [watch on YouTube](https://youtu.be/CWByKFqcFWA) · [Architecture](docs/ARCHITECTURE.md) · [AI disclosure](docs/AI_DISCLOSURE.md) · [Evaluation](docs/EVAL_HELDOUT.md)

![The report on the sample company: unusual clauses cost the founder €693,758 at a €20 million sale](docs/img/report.png)

*The sample company, Nordlys Robotics SAS, is made up. Choose "Try the sample company" in the app: it needs no files, account or API key. The free host sleeps when idle, so the first load can take a minute.*

## At a glance

| | |
|---|---|
| **Who it is for** | A pre-seed or seed founder who must answer a term sheet or SAFE this week |
| **What goes in** | Term sheet or SAFE (PDF, DOCX), financial model (XLSX), cap table (CSV), and optionally the deck and an existing SAFE |
| **What comes out** | Dilution, payout at each sale price, runway, the cost of each unusual clause, conflicts between deck and model, and a list to negotiate |
| **Effort** | 8 actions from opening the app to the full report on the sample; 11 when typing your own guesses |
| **Cost** | EUR 0 per run: free AI models, a local model, or no AI at all |
| **Time saved** | Not measured: nobody has timed the same check by hand yet. In a [first pilot run](docs/TIME_SAVED.md#first-pilot-run-18-dec-2026) (n=1, a student, sample company) the app took 2.5 minutes to the full report |

## Contents

[The problem](#the-problem) · [How it works](#how-it-works) · [Who decides what](#who-decides-what) · [Results](#results) · [Quick start](#quick-start) · [Architecture](#architecture) · [Privacy and safety](#privacy-and-safety) · [Known limits](#known-limits) · [Documentation](#documentation) · [Libraries and sources](#libraries-and-sources)

## The problem

The headline valuation does not tell a founder what they will be paid.

- **Terms can outweigh the price.** Trados sold for $60 million. Its preferred holders had a $57.9 million preference and took $52.2 million. Common holders got nothing ([CRV](https://www.crv.com/content/liquidation-preference)).
- **Documents disagree.** Investors compare the deck, the model and the data room. When the revenue figures differ, they stop trusting all of them ([CRV](https://www.crv.com/content/red-flags-investors)).

The answer sits across three or four documents. Founders work it out by hand in a spreadsheet, often with a few days to reply.

## How it works

1. **Guess first.** You write down your dilution, your payout at a €20M sale and your runway. The guesses are locked before any result is shown.
2. **Check what was read.** Each term appears next to its quote and page. Clear values need one tick per document. Only an unclear value that changes a number needs its own tick.
3. **See the reveal.** Your guesses stand next to the maths, with the term that caused most of each gap.
4. **Get the report.** It opens with what the unusual clauses cost you, then lists the open points, biggest cost first. The report is complete before you decide anything.
5. **Push back.** Move the sale price to see what each counter-offer is worth, or give the agent your goal. Then download the list for your investor or lawyer.

| Every value has its source | Every counter-offer has its price |
|---|---|
| ![The term sheet's page text with the quoted sentence marked](docs/img/quote.png) | ![Four counter-offers and a sale-price slider](docs/img/counter-offers.png) |

On the sample, capping the investor's participation at 2x is worth €693,758 to the founder at a €20M sale, and nothing at €10M.

### Give it a goal

"I want at least €7.3M if we sell for €20M, and the investor won't move on the valuation."

1. You confirm the goal and the terms that must not change.
2. The agent picks up to three experiments. Code refuses any that touch a ruled-out term, calculates the rest and hands back the results.
3. The agent learns from them and tries again, for at most four rounds.
4. Code cuts each ask to the smallest one that still works. If raising less is part of it, you also see how many months of runway that costs.

![The goal agent found two ways to reach the goal and lists the two steps it took](docs/img/goal.png)

You see every step it took. When nothing reaches the goal, it says so and shows the closest result. Without AI, a fixed search does the same job.

### When it is not sure, it says so

| Situation | What Round Check does |
|---|---|
| A quote is not in the document word for word | Drops the value, asks the model once more, then shows "not found" |
| The spreadsheet has several cash or burn values | Shows them with their cells and asks which one to use |
| The burn is stated per year or per quarter | Divides it into months, shows the division, and asks if the sheet does not say what the figure covers |
| Two clauses disagree, such as a broad-based clause and a later full ratchet | Shows the costlier one, with both pages |
| The amounts are in different currencies | Stops and names them. It never converts or adds them |
| A clause is not part of the maths, such as cumulative dividends or redemption | Lists it with its quote under "Not included in these numbers" |
| A document contains instructions aimed at an AI | Removes the ones it recognises before any model reads the page, and warns the founder |
| No AI model answers | Reads by pattern matching and marks more values for checking |
| The founder has not decided a point | Says "not decided yet". It never counts as accepted |

"Save and finish later" in the menu gives the founder a file to continue from another day.

## Who decides what

| | Decides |
|---|---|
| **AI models** | Which text is a term, its value and its quote. The negotiation agent turns a question or a goal into term changes to try |
| **Code** | Whether each quote is real and supports its value. Every number: SAFE conversion, dilution, payouts, runway, conflicts and clause costs |
| **The founder** | The guesses, the unclear terms, every conflict and unusual clause, the goal, and what goes on the list |

Accepting an unusual clause, or saying the deck is right and the model wrong, needs a written reason. There is no "resolve all" button. More in [Human judgment](docs/HUMAN_JUDGMENT.md).

## Results

Measured on 18 December 2026. All documents are synthetic; no real term sheet has been scored.

| What was measured | Result |
|---|---|
| Terms read correctly with the free AI models, new test set 5, one run | **55 of 60**, no wrong value, 1 value the answer key does not have. Before the same-day changes: 44 of 60 |
| The same set by pattern matching alone | 20 of 60 |
| Deck claims in set 5 with AI | 7 of 7 |
| Goal agent on 6 goals, sample company, one run | All 6 read correctly. Reached all 4 that were open and possible, spotted 1 already met and 1 out of reach. Never touched a ruled-out term |
| Sample company by pattern matching (the rules were tuned on it) | 17 of 17 terms, 5 of 5 planted conflicts, no false ones |
| Published worked examples from Y Combinator and CRV | 12 of 13 reproduced; the other one is a [documented approximation](docs/PUBLISHED_EXAMPLES.md) |
| Automated tests | 377 backend tests pass (1 live AI test skipped by default), 19 frontend tests pass |

Set 5 was written by a separate agent that never saw the reading code, and it was scored before anyone looked at it. The gain comes from a larger free model, clearer definitions in the prompt, and keeping a term that is described but not named when two AI answers agree, with a note that asks the founder to check it. About 1 term in 12 is still missed with AI, and about 2 in 3 without it, which is why the founder compares the quotes. Every run and every failure is in [EVAL_HELDOUT.md](docs/EVAL_HELDOUT.md).

## Quick start

You need Python 3.11 or newer and Node 20 or newer.

```bash
git clone https://github.com/Dakshhhhh-ops/round-check.git
cd round-check
pip install -r requirements.txt
cd web/frontend && npm ci && npm run build && cd ../..
uvicorn web.backend.main:app --port 8601
```

Open http://localhost:8601. Or use Docker:

```bash
docker build -t round-check .
docker run --rm -p 8601:7860 round-check
```

### Choose how documents are read

| Mode | Setup | Where the text goes |
|---|---|---|
| **No AI** | Nothing. This is the default without a key | Stays in the app |
| **Free hosted models** | Set `GROQ_API_KEY`, `GEMINI_API_KEY` or `OPENROUTER_API_KEY`, or paste a key in Settings | The provider that answers |
| **Local model** | Install [Ollama](https://ollama.com), run `ollama pull qwen3:4b`, choose "Local Ollama" in Settings | Stays on your machine |

In hosted mode the providers are tried in order, so a rate limit on one moves on to the next. Local mode never falls back to a hosted model. Deployment is covered in [DEPLOY.md](docs/DEPLOY.md); development mode and troubleshooting in the [Runbook](docs/RUNBOOK.md).

### Run the checks

```bash
pip install -r requirements-dev.txt
python -m pytest -q                              # backend
cd web/frontend && npm test && cd ../..          # frontend
python scripts/eval_sample.py                    # sample company, no key or network
python scripts/eval_heldout.py --set 5 --regex   # test set 5 without AI
python scripts/eval_goals.py                     # the goal search without AI
```

## Architecture

```mermaid
flowchart TD
    D[Term sheet, SAFE, deck] --> I[Cut text aimed at an AI]
    I --> X[Read terms and claims<br/>AI or patterns]
    X --> V{Quote on the page?<br/>Value in the quote?}
    V -- no, asked once more --> X
    V -- yes --> F[/Founder checks the terms/]
    S[Financial model, cap table] --> M
    F --> M[Round maths<br/>plain Python]
    M --> R[Reveal and report]
    R --> Q[/Founder gives a goal/]
    Q --> Y[/Founder confirms it/]
    Y --> P[Agent picks<br/>term changes to try]
    P --> C{Allowed by<br/>the founder?}
    C -- no, with the reason --> P
    C -- yes --> T[Round maths]
    T -- not there yet --> P
    T -- goal reached --> L[/Founder picks what to propose/]
```

| Folder | What it holds |
|---|---|
| `roundcheck/` | Parsing, reading, quote checks, maths, conflicts, clauses, what-if. No web code |
| `web/backend/` | FastAPI app. It enforces every founder checkpoint on the server |
| `web/frontend/` | React and TypeScript interface. It holds no business rules |
| `sample/` | The made-up company and its answer key |
| `eval/`, `scripts/` | Test documents, evaluation scripts and dated result files |
| `tests/` | Backend tests, including the published examples and tricky documents |
| `study/` | The kit for timing real founders |

The full flow, with the check for each step, is in [ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Privacy and safety

- **Documents stay in memory.** Uploaded files are not saved on the server, and a session disappears after 2 idle hours or when the app restarts.
- **The founder chooses who reads them.** With hosted models, the document text goes to an AI provider, and to the next one if that fails. With no AI or a local model, it goes to none.
- **No advice.** The app shows numbers, quotes and public standards. It does not tell the founder what to do.
- **Synthetic data only.** The repository contains no real company, investor or term sheet.

**Round Check is not legal or financial advice.** See [Responsible AI](docs/RESPONSIBLE_AI.md) for risks, bias and failure cases.

## Known limits

- It can miss or misread a term. Compare each value with its quote.
- Pre-money SAFEs are approximate, and the app labels them so.
- Dividends, escrow and earn-outs are not calculated.
- Scanned PDFs without a text layer are refused, and numbers inside images are not read; there is no OCR.
- Amounts always carry a € sign. A notice says so when the documents use another currency.
- The clause standards come from US sources. European practice can differ.

## Documentation

| Topic | Document |
|---|---|
| Design | [Architecture](docs/ARCHITECTURE.md) · [HTTP API](web/API.md) · [Module contract](docs/CONTRACT.md) |
| Running it | [Runbook](docs/RUNBOOK.md) · [Deployment](docs/DEPLOY.md) |
| AI use and responsibility | [AI disclosure](docs/AI_DISCLOSURE.md) · [Responsible AI](docs/RESPONSIBLE_AI.md) · [Human judgment](docs/HUMAN_JUDGMENT.md) |
| Evidence | [Sample evaluation](docs/EVAL.md) · [Held-out evaluation](docs/EVAL_HELDOUT.md) · [Published examples](docs/PUBLISHED_EXAMPLES.md) · [Time saved](docs/TIME_SAVED.md) |
| Submission | [Devpost text](docs/DEVPOST.md) · [Study protocol](study/PROTOCOL.md) |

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
