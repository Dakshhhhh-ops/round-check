# Responsible AI

Our sample and test documents are made up, and no real term sheet has been tested. Uploaded files are processed in memory and are not saved on the server. With hosted AI on, the document text goes to an AI provider, and to another one if the first fails. Founders can turn AI off, or run the app on their own computer with a local model, and then no text goes to an AI provider.

The app makes mistakes. On the latest test set it missed about 1 term in 12 with AI, and about 2 in 3 without it. It can also pick the wrong sentence from the document. Every value it reads is shown with its quote, so the founder can check it before relying on the numbers. It cannot read scanned pages or numbers inside images.

What the app calls "usual terms" comes mostly from US sources, so a flagged clause may be normal in Europe. The agent also looks only for changes that help the founder. It does not know the investor's side, so its suggestions are options to consider.

Round Check does not give legal or financial advice. The founder makes every decision. The details are below.

> **Known limits**
>
> - **About 1 in 12 terms is missed on new test documents with AI, and 2 in 3 without it.** Set 5, free hosted chain, one run on 18 Dec 2026: 55 of 60 terms, no wrong value, one value the answer key does not have. Pattern matching alone reads 20 of 60. Earlier the same day, before the changes, the score was 44 of 60. On a set from the day before (set 4), three runs gave 40, 41 and 40 of 47 with 1 wrong value each. Details in [EVAL_HELDOUT.md](EVAL_HELDOUT.md#held-out-set-5-before-and-after-the-18-dec-changes). A missed term shows as "not found" and the founder must type it or mark it absent if the maths needs it. A wrong one shows its quote. If it was clearly read, one tick per document covers it, so a founder who ticks without comparing the quotes will miss it. An uncertain term that moves no number does not block and is labelled "not checked by the founder" in the report.
> - **The goal agent looks for changes that help the founder.** It knows nothing about the investor or the relationship, so its packages are options, not advice. It cannot use a term the founder ruled out, and its own explanations are hidden when they contain a number code did not give it.
> - **Free-tier limits.** Groq allows 100 requests a day per model. The OpenRouter free tier allows 50 `:free` requests a day per account. On 18 Dec the cap was reached during an eval run and two decks fell back to regex. A heavy day of use can do the same in the app; the call log and a note say so.
> - **Almost no human evidence.** One student has used the app on the sample (n=1, 18 Dec 2026). No founder has, and nobody has timed the same check by hand, so there is no measured time saved. That student ticked both documents as checked after 16 seconds, so the tick does not prove that the quotes were compared. See [TIME_SAVED.md](TIME_SAVED.md#first-pilot-run-18-dec-2026).
> - **Synthetic data only.** The sample company and every held-out document are invented. No real term sheet has been scored.
> - **Not legal or financial advice.** The app shows numbers, quotes and public standards. It does not say what to do.
> - **Where your text goes.** Hosted mode: the document text goes to the first provider with a key that answers: Groq, then Google Gemini, then OpenRouter (which passes it to the upstream host of each `:free` model), then local Ollama. On a failure the same text goes to the next one, so one document can reach several. What-if questions go the same way. Local only: text goes only to Ollama on `127.0.0.1:11434`. No-LLM mode, or no key and no Ollama: no text leaves the machine. See [Privacy](#privacy).
> - **Prompt injection.** On held-out set 3, a hidden injection line (white, 2 pt) never reached any reader, and the hosted LLM ignored a body-text one. In regex mode the body-text line changed the liquidation preference from 1.5x to 1x. After that result, `extract.strip_injections` cuts such sentences and warns the founder; on a regex rerun the value became "not found" instead of wrong. That fix was fitted to this one case and has not been rerun in hosted mode. See [EVAL_HELDOUT.md](EVAL_HELDOUT.md#prompt-injection-result).

## Data

- **Synthetic only in the repo.** The sample company, Nordlys Robotics SAS, is invented. So are its documents (term sheet, SAFE summary, model, deck, cap table) and holders ("Founder A", "Founder B", "ESOP", "Angel 1", "Investor 1"). `sample/make_sample.py` builds every file from about ten constants. The SAFE summary paraphrases the structure of Y Combinator's published SAFE; it is not the SAFE form.
- **No third-party personal data.** Nothing in the repo describes a real person or company. The cap table uses labels, not names.
- **Standards are paraphrased.** `roundcheck/clauses.py` holds one- or two-sentence paraphrases of public guidance (YC, CRV, Mercury, Brad Feld), each with its source URL. No document text is copied.

## Privacy

- **In memory, nothing written to disk.** Uploaded files, extracted terms, guesses and decisions live in the server's memory for that session only (`web/backend/flow.py`). The app writes no file. (An upload over the 20 MB limit is refused; the web framework may hold it in a temporary file until then.) A session idle for 2 hours, or any server restart, drops it. The founder downloads the report and the logs; when the session ends, the app's copy is gone.
- **The saved file is the founder's to protect.** "Save and finish later" downloads one JSON file so a founder can continue after a restart. The server keeps no copy. The file is not encrypted and contains the text of the documents, the guesses and the decisions, so it should be kept private. It never contains an API key.
- **No LLM answer cache for your documents.** `roundcheck/llm.py` has an on-disk answer cache. The app uses it for one thing: the made-up sample company, so one AI answer serves every visitor and the free quota lasts. The AI log then says "saved AI answer for the sample". For uploaded files and what-if questions it is **off by default** (`chat_json(use_cache=None)` reads `ROUNDCHECK_CACHE`, which is unset). Apart from the sample, only the eval scripts turn it on, with their `--cache` flag. `ROUNDCHECK_NO_CACHE=1` always turns it off. Whoever hosts the app should not set `ROUNDCHECK_CACHE=1`, because cached answers contain document text.
- **Hosted mode (default).** The document text (cut at 40,000 characters) goes to the first provider in this chain that has a key and answers: Groq, then Google Gemini, then OpenRouter (2 `:free` models in turn), then local Ollama. A provider with no key is skipped, so text only reaches providers whose key the host or the founder supplied. On a 429, 404, 5xx or timeout the same text goes to the next entry, so one document can reach more than one provider; the call log shows each attempt. Ollama is tried only if a 1-second probe of `127.0.0.1:11434` answers, so on a hosted server it is skipped. Free tiers can log prompts and, under some providers' terms, use them to improve models. Term sheets are confidential. Read each provider's terms before uploading real documents.
- **When text leaves.** In the free-AI mode, document text is sent to the provider as soon as the files are added, not later on the terms step. Choose "Without AI" or local Ollama in Settings before adding files if it must not leave. Switching the mode stops any further call, but cannot take back a call already sent.
- **Local-only mode.** "Local Ollama" (Settings) skips every hosted provider. Text goes only to `127.0.0.1:11434` (default model `qwen3:4b`, set with `ROUNDCHECK_OLLAMA_MODEL`). If Ollama does not answer or stops, Round Check turns AI off, says so, and reads by regex; it never switches to a hosted provider by itself (`tests/test_local_only.py` checks every outgoing request).
- **No key, no Ollama.** Extraction runs on regex only. No network call is made.
- **Keys.** Keys come from environment variables (the host's secrets) or the app's **Settings** panel. They are sent only to the matching provider and are never written to the call log, the decision log or any file. The API never sends a key back to the browser: it only says which providers have one.

## Not legal or financial advice

The app helps a founder read their own documents. It does not replace a lawyer or an adviser. How the UI avoids giving advice:

- "Not legal or financial advice" is on every screen and in the exported negotiate list.
- Clause cards say what a clause does ("Investor is paid 1x its investment before common holders receive anything"), not whether it is good. The code has no "you should" text.
- The standard comes with its source link, so the founder can read the original.
- "Ask a lawyer" is one of the three choices on every clause.
- The negotiate list repeats the founder's own reasons, not the app's.

## Known limitations

- **Pre-money SAFEs are approximate.** The maths engine converts post-money SAFEs (YC's current form) exactly. A pre-money SAFE is calculated as a post-money SAFE with an effective post-money cap, and the app labels the result "approximate" in its assumptions list. It is not refused, and it is not exact.
- **Shares are not rounded to whole shares.** All share counts are floats. On a real cap table, results can be a few shares off.
- **No OCR.** A scanned PDF with no text layer is refused with a message. Upload a text PDF or a DOCX.
- **40,000-character cut.** Text sent to the LLM is cut at 40,000 characters to fit free-tier context. Terms past that point fall back to regex or show as not found.
- **Text labels are normalised, not proven.** For numbers, the value must appear in its quote. For the text terms (`instrument`, `anti_dilution`), the label is mapped onto the allowed values (`SAFE_post` becomes `safe_post`; anything else is unusable), and the quote must be verbatim. Whether the quote really supports the label is left to the founder on the Confirm terms step.
- **Local mode is slow and has a small context.** On our laptop (6 GB GPU), the earlier default qwen3:8b took 161 s for the sample term sheet once warm, and a cold call ran past the timeout and fell back to regex ([EVAL.md](EVAL.md), [EVAL_HELDOUT.md](EVAL_HELDOUT.md)). The default is now the smaller `qwen3:4b`, with a 240 s timeout in local-only mode. Ollama's default context window was 4,096 tokens in our run on 9 Dec (not re-measured since). A long term sheet can be cut there even though the app's own limit is 40,000 characters.
- **Label search in XLSX can bind the wrong row.** `read_model` looks for labels such as "cash" or "burn" with numbers to their right. When rows, sheets or columns disagree and the model does not say which column is today, the founder picks cash and burn before any runway is shown. Other metrics use the latest period and say which cell was used. A table with months down the side and "Cash" as a column header is not read, and a single wrong row is not noticed. The app shows the cell reference for each fact so the founder can check it.
- **The regex fallback is brittle.** On the sample it now scores 17/17 terms and 5/5 conflicts, but its rules were fixed against the sample. On held-out documents it scored 39/57 terms on the first run (messy table 1/9), see [EVAL_HELDOUT.md](EVAL_HELDOUT.md). For this reason the founder sees every term with its quote before the maths runs, and every conflict in the report.
- **The waterfall is simple.** Preferences are non-cumulative, and equal in rank unless the term sheet says the new investor is paid before earlier investors or the cap table has a `seniority` column. Unallocated pool shares get nothing. There are no dividends and no escrow or earn-out.
- **Some clauses are found but not calculated.** Cumulative dividends, redemption rights, pay-to-play, warrants and similar clauses in the term sheet are listed in the report under "Not included in these numbers", with their quote. The list comes from fixed word patterns, so a clause worded in an unexpected way can be missed. It covers the term sheet, not the SAFE.
- **Hidden text is judged by colour and size.** White, pale and tiny text is ignored. Text hidden another way, such as behind a picture or in a PDF's invisible mode, is still read, so compare the quotes with the document you received.
- **Contradictions are checked for two clauses.** If a document names two preference multiples, or a broad-based clause and a full ratchet, the app says so. Other clauses that contradict each other are not compared.
- **No currency conversion.** If the documents use different currencies, the app stops and asks for the amounts in one currency. If they all use another currency than the euro, the numbers are right but still carry a EUR sign, and a notice says so.

## Bias and failure cases

- **US / YC-centric standards; French sample.** The standards come from US sources (YC, CRV, Mercury, Feld). The sample is a French SAS raising in EUR. French and other European practice can differ on board structure, vesting and pool size. A "differs from the standard" flag means "differs from this US reference", not "unusual where you are".
- **The model can miss a term.** A missed term is shown as not found, with no quote. The app never fills it with a guess. The founder can type it in on the Confirm terms step, and that term is then marked `source="founder"`.
- **The model can invent a quote.** An invented quote does not pass the word-for-word check and is dropped.
- **The model can attach a wrong number to a real quote.** If the number is not in the quote, regex re-reads the quote. If that fails, the term is not found.
- **Regex can match the wrong sentence.** A regex value comes with its matched text as the quote, so a wrong match is visible on the card. On held-out `safe2`, "Most Favored Nation: not applicable" was read as MFN = yes in the first run; the quote was too short to show the negation ([EVAL_HELDOUT.md](EVAL_HELDOUT.md)).
- **Deck claims in images are not read.** Only the PDF text layer is read. A chart or a screenshot of a number is invisible to the app, so a conflict there is not found.
- **Tolerance is fixed at 5 %.** A 4 % gap is not flagged. Over 20 % is marked high.
