# Responsible AI

## Data

- **Synthetic only in the repo.** The sample company, Nordlys Robotics SAS, is invented. So are its documents (term sheet, SAFE summary, model, deck, cap table) and holders ("Founder A", "Founder B", "ESOP", "Angel 1", "Investor 1"). `sample/make_sample.py` builds every file from about ten constants. The SAFE summary paraphrases the structure of Y Combinator's published SAFE; it is not the SAFE form.
- **No third-party personal data.** Nothing in the repo describes a real person or company. The cap table uses labels, not names.
- **Standards are paraphrased.** `roundcheck/clauses.py` holds one- or two-sentence paraphrases of public guidance (YC, CRV, Mercury, Brad Feld), each with its source URL. No document text is copied.

## Privacy

- **In memory.** Uploaded files are processed in the Streamlit session. The app writes nothing to disk. The founder downloads the report and the logs; when the session ends, the app's copy is gone.
- **Hosted free tiers.** With a key set, document text is sent to Groq, Google Gemini or OpenRouter. Free tiers can log prompts and, under some providers' terms, use them to improve models. Term sheets are confidential. Read each provider's terms before uploading real documents.
- **Local mode.** "Local only (Ollama)" skips every hosted provider. Text goes only to `localhost:11434`. With no keys and no Ollama, extraction runs on regex and nothing leaves the machine.
- **Keys.** Keys come from environment variables, Streamlit secrets or the sidebar. They are sent only to the matching provider and are never written to `CALL_LOG` or the decision log.

## Not legal or financial advice

The app helps a founder read their own documents. It does not replace a lawyer or an adviser. How the UI avoids giving advice:

- "Not legal or financial advice" is on every screen and in the exported negotiate list.
- Clause cards say what a clause does ("Investor is paid 1x its investment before common holders receive anything"), not whether it is good. The code has no "you should" text.
- The standard comes with its source link, so the founder can read the original.
- "Ask a lawyer" is one of the three choices on every clause.
- The negotiate list repeats the founder's own reasons, not the app's.

## Known limitations

- **Pre-money SAFEs are not converted.** The maths engine handles post-money SAFEs (YC's current form) and priced rounds. Extraction can label a document `safe_pre`, but there is no pre-money SAFE conversion.
- **Shares are not rounded to whole shares.** All share counts are floats. On a real cap table, results can be a few shares off.
- **No OCR.** A scanned PDF with no text layer is refused with a message. Upload a text PDF or a DOCX.
- **40,000-character cut.** Text sent to the LLM is cut at 40,000 characters to fit free-tier context. Terms past that point fall back to regex or show as not found.
- **Text values are not quote-checked.** For numbers, the value must appear in its quote. For the text terms (`instrument`, `anti_dilution`), only the quote is checked. The LLM's label is not. On the sample, the local model returned `SAFE_post` instead of `safe_post` ([EVAL.md](EVAL.md)).
- **Local mode is slow and has a small context.** On a laptop, qwen3:8b took 161 s for the term sheet once warm. The first, cold call took more than the 180 s timeout and fell back to regex. Ollama's default context window was 4,096 tokens in our run. A long term sheet can be cut there even though the app's own limit is 40,000 characters.
- **Label search in XLSX can bind the wrong row.** `read_model` takes the first cell whose text matches a label such as "cash" or "burn", then the rightmost number on that row. A note, a "Cash (previous year)" row, or a second sheet can be picked up first. The app shows the cell reference for each fact so the founder can check it.
- **The regex fallback is weaker than the LLM.** On the sample deck it misses the cash figure ("€1.2M in the bank") and reads "Gross margin 61%" as the burn, which creates a false conflict. Earlier versions also misread the SAFE cap, the participation clause and the board seats. See [EVAL.md](EVAL.md). The founder sees every term at gate 1 and every conflict at gate 2 for this reason.
- **The waterfall is simple.** Preferences are pari passu and non-cumulative. Unallocated pool shares get nothing. There are no dividends, no stacked series seniority and no escrow or earn-out.

## Bias and failure cases

- **US / YC-centric standards; French sample.** The standards come from US sources (YC, CRV, Mercury, Feld). The sample is a French SAS raising in EUR. French and other European practice can differ on board structure, vesting and pool size. A "differs from the standard" flag means "differs from this US reference", not "unusual where you are".
- **The model can miss a term.** A missed term is shown as not found, with no quote. The app never fills it with a guess. The founder can type it in at gate 1, and that term is then marked `source="founder"`.
- **The model can invent a quote.** An invented quote does not pass the word-for-word check and is dropped.
- **The model can attach a wrong number to a real quote.** If the number is not in the quote, regex re-reads the quote. If that fails, the term is not found.
- **Regex can match the wrong sentence.** A regex value comes with its matched text as the quote. On the sample, the false burn claim comes with the quote "burn / Gross margin 61%", so the mistake is visible on the card.
- **Deck claims in images are not read.** Only the PDF text layer is read. A chart or a screenshot of a number is invisible to the app, so a conflict there is not found.
- **Tolerance is fixed at 5 %.** A 4 % gap is not flagged. Over 20 % is marked high.
