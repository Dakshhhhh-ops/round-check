# Round Check

![Round Check: Founder A's payout at each exit on the synthetic sample, guess vs maths](docs/img/cover.png)

**Try it:** [live app - link after deploy] · [demo video - link after upload] · runs with no key (sample mode)

- **Who:** a pre-seed or seed founder who has a term sheet or SAFE in hand and must reply to the investor within the next 7 days.
- **What:** your dilution, your payout at each exit value, the runway the round buys, where your deck disagrees with your model, and what each non-standard clause costs you in EUR.
- **How:** free models only read the documents, with a word-for-word quote for every value; plain Python does every number; you lock your guesses first and decide every flag yourself, with a reason.
- **Cost per run:** EUR 0; on average 2.1 calls and 4,629 tokens per document (held-out set 3, free hosted chain, `eval/results_heldout3_hosted_2026-12-16_after.json`).

Round Check reads your term sheet or SAFE, your financial model and your deck. It shows what the round does to your ownership, your payout and your runway, and where your own documents disagree. You make every decision.

**Not legal or financial advice.** Round Check shows numbers, quotes and public standards. It does not tell you what to do.

## The problem

A founder raising a seed round usually has three documents open: the investor's term sheet or SAFE, their own financial model, and their deck. The money questions sit across all three. They are hard to answer by hand.

- **The terms behind the headline price.** CRV's page on liquidation preferences uses the Trados case. Trados sold for $60 million. The preferred holders had a $57.9 million preference and took $52.2 million, and common holders got nothing. CRV's summary: "Below the total stack, common receives nothing regardless of structure." ([CRV, liquidation preference](https://www.crv.com/content/liquidation-preference)) A founder who looks only at the pre-money valuation does not see this coming. You need a payout table across several exit values.
- **Numbers that do not match.** CRV's red-flags page says investors check the numbers in your deck, your model and your data room against each other. When the deck shows one ARR figure, the model another and the bank statements a third, investors stop trusting all of them. ([CRV, red flags investors look for](https://www.crv.com/content/red-flags-investors))

Today a founder handles this with a hand-built spreadsheet, a manual read of the deck against the model, and a read of the term sheet against whatever standard they can find. See [docs/TIME_SAVED.md](docs/TIME_SAVED.md).

## What it does

1. **You lock your guesses first.** Before anything is computed, you write down three numbers: your dilution, your payout at a 20M exit, and the months of runway the round buys. You compare them with the maths later.
2. **It reads the documents.** It pulls text from the PDF or DOCX and labelled cells from the XLSX model. One LLM call per document extracts the terms and the deck claims, after sentences addressed to an AI reader are cut. Each value comes with a quote, and the code checks that the quote appears word for word in the document. If it doesn't, the value is dropped. For a term sheet or SAFE, at most one follow-up call re-asks only for dropped keys and keys this kind of document normally states but that came back missing.
3. **You confirm every term.** Each term is shown on a card with its quote and page, and you can edit the value. Nothing is computed until every term is confirmed.
4. **Code does the maths.** Plain Python, no LLM: SAFE conversion, the priced round with the option-pool top-up, payouts at five exit values after the liquidation preference, and runway. Your guesses are shown next to the results, with every step of the maths.
5. **It lists the conflicts and the clause differences.** Deck claims more than 5 % away from the model are shown with the deck quote, the model cell and the arithmetic. Clauses that differ from a public standard are shown with the quote, the source link and what the standard term would change for you in EUR at each exit. For each conflict and each differing clause you pick an option and write a reason. Clauses that match the standard get one logged acknowledgement. There is no "resolve all" button.
6. **You ask "what if?".** On the report step you type a counter-offer in your own words, for example "what if participation is capped at 2x, or 1x non-participating?". A free model turns it into term changes, each tied to the exact words of your question. Code checks every change, and the model gets one repair call for what fails (pattern matching does this in No-LLM mode). You tick that the reading is what you meant, then the same round maths runs once per scenario and shows your ownership and payout change at each exit. A side panel shows which single term moves your payout most. You can add a scenario to the negotiate list, with your reason.
7. **You get a report.** A negotiate list as markdown, a JSON decision log, and a log of every LLM call with its token counts.

## Quick start

Python 3.11 or newer.

```bash
pip install -r requirements.txt
streamlit run app.py
```

- **Sample mode needs no key.** Choose "Try the sample company" to load Nordlys Robotics SAS, a synthetic French company. With no key and no local Ollama, extraction uses the regex fallback.
- **Optional free keys.** Set any of `GROQ_API_KEY`, `GEMINI_API_KEY` or `OPENROUTER_API_KEY` as environment variables or in `.streamlit/secrets.toml`, or paste your own free keys in the sidebar. Providers without a key are skipped.
- **Local only.** Install [Ollama](https://ollama.com), run `ollama pull qwen3:4b`, and turn on "Local only (Ollama)". Your documents then never leave your machine. Another local model: set `ROUNDCHECK_OLLAMA_MODEL`.

Run the tests and the sample evaluation:

```bash
pip install -r requirements-dev.txt     # adds pytest
python -m pytest -q
python scripts/eval_sample.py           # regex only, no key, no network
python scripts/eval_sample.py --local   # LLM extraction on local Ollama
```

Rebuild the sample files: `python sample/make_sample.py`.

## Docs

- [Architecture](docs/ARCHITECTURE.md): diagram, which steps use an LLM, the provider chain, fallbacks
- [Runbook](docs/RUNBOOK.md): run locally, keys, local only, what to do on a 429 or a timeout, rerun every eval
- [AI disclosure](docs/AI_DISCLOSURE.md): every model and tool, its role, plan, calls and tokens per run
- [Time saved](docs/TIME_SAVED.md): the manual baseline, what is measured so far, the study protocol
- [Human judgment](docs/HUMAN_JUDGMENT.md): what the agent does, what you decide, and why
- [Responsible AI](docs/RESPONSIBLE_AI.md): data, privacy, limitations, failure cases
- [Evaluation on the sample](docs/EVAL.md): tests and scores against the sample's answer key
- [Held-out evaluation](docs/EVAL_HELDOUT.md): extraction on documents the rules were not tuned on
- [Deploy](docs/DEPLOY.md): Streamlit Community Cloud, keyless fallback, Docker
- [Devpost page](docs/DEVPOST.md): the submission text
- [Module contract](docs/CONTRACT.md)
- [Study kit](study/PROTOCOL.md): how the timed manual-vs-app study is run

## Libraries and sources

All libraries below existed before this project. We used no template or starter repo.

| Library | Licence | Used for |
|---|---|---|
| [streamlit](https://streamlit.io) | Apache-2.0 | the web app |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | MIT | text from PDF pages |
| [openpyxl](https://openpyxl.readthedocs.io) | MIT | reading the XLSX model; writing the sample model |
| [python-docx](https://github.com/python-openxml/python-docx) | MIT | text from DOCX term sheets |
| [requests](https://requests.readthedocs.io) | Apache-2.0 | HTTP calls to the LLM providers |
| [pandas](https://pandas.pydata.org) | BSD-3-Clause | tables in the app |
| [altair](https://altair-viz.github.io) | BSD-3-Clause | the payout chart |
| [fpdf2](https://github.com/py-pdf/fpdf2) | LGPL-3.0 | writing the sample PDFs |
| [pytest](https://pytest.org) | MIT | tests (`requirements-dev.txt` only) |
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
