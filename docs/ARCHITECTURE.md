# Architecture

Round Check is one Streamlit app over six small Python modules. Only extraction uses an LLM. Everything that produces a number you act on is plain Python, and two founder gates sit between the steps.

## Flow

```mermaid
flowchart TD
    subgraph IN[Inputs]
        TS[Term sheet or SAFE<br/>PDF / DOCX]
        XL[Financial model<br/>XLSX]
        DK[Deck<br/>PDF]
        CT[Cap table<br/>CSV]
    end

    G0[/"Founder locks guesses<br/>dilution, payout at 20M, runway"/]

    TS --> P1[parse.pdf_pages / docx_pages<br/>text per page]
    DK --> P1
    XL --> P2[parse.read_model<br/>label search, cell refs]

    P1 --> X[extract.extract_terms / extract_claims<br/>LLM: one JSON call per document]
    X --> Q{Quote found word for word<br/>on a page? Value in quote?}
    Q -- yes --> T[Term / Claim with quote + page]
    Q -- no --> R[regex re-reads the quote<br/>or the term is not_found]
    R --> T

    G0 --> G1
    T --> G1[/"GATE 1: founder confirms or edits<br/>every term (quote + page shown)"/]

    G1 --> M[maths.py<br/>SAFE conversion, priced round,<br/>pool top-up, waterfall, runway]
    CT --> M
    G1 --> RC[reconcile.py<br/>deck vs model, 5 % tolerance]
    P2 --> RC
    G1 --> CC[clauses.py<br/>compare with public standards]

    M --> REV[Reveal: guess vs maths,<br/>payout table and chart, maths steps]
    RC --> G2
    CC --> G2[/"GATE 2: founder decides each conflict<br/>and each clause, with a reason"/]

    REV --> OUT[Report: negotiate list .md,<br/>decision log .json, call + token log]
    G2 --> OUT
```

Plain-text version for screen readers: inputs are parsed into page text and model cells. One LLM call per document extracts terms (term sheet or SAFE) and claims (deck), each with a quote. Quotes not found word for word are dropped. The founder confirms every term (gate 1). Pure Python then runs the maths, the deck-vs-model reconciliation and the clause comparison. The founder decides every conflict and clause with a reason (gate 2). The app writes the report.

## Which steps use an LLM

| Step | Module | LLM? | What runs |
|---|---|---|---|
| Lock guesses | `app.py`, `session.lock_guesses` | No | stores three numbers with a timestamp |
| Read PDF / DOCX | `parse.pdf_pages`, `parse.docx_pages` | No | pdfplumber, python-docx |
| Read model | `parse.read_model` | No | openpyxl label search; returns cell refs like `Summary!B2` |
| Extract terms | `extract.extract_terms` | **Yes**, 1 call per term sheet or SAFE | JSON with value, quote, page per term |
| Extract deck claims | `extract.extract_claims` | **Yes**, 1 call per deck | JSON with metric, value, quote, page |
| Quote and value check | `extract._locate`, `_check_term`, `_check_claim` | No | substring check, number-in-quote check |
| Maths | `maths.py` | No | closed-form formulas; steps written to `RoundResult.notes` |
| Reconcile | `reconcile.py` | No | runway = (cash + net raise) / burn; ARR or MRR × 12; 5 % tolerance, over 20 % is high |
| Clause compare | `clauses.py` | No | fixed rules against short paraphrased standards with source URLs |
| Decisions and report | `session.py` | No | validation, decision log, markdown and JSON export |

The LLM only turns document text into structured fields. It never computes a number, never compares, and never writes anything shown as a recommendation.

## Errors and fallbacks

**Provider chain** (`llm.chat_json`). Providers are tried in this order: Groq, then Gemini, then OpenRouter (`:free` model), then local Ollama. A hosted provider without a key is skipped. An HTTP error, a 429 rate limit or a timeout moves to the next provider. An answer that is not valid JSON gets one repair retry on the same provider. Every attempt goes into `CALL_LOG` with provider, model, purpose, token counts, `ok` and the error text. Keys are never logged. "Local only" skips every hosted provider. If all providers fail, `LLMUnavailable` is raised.

**Regex fallback** (`extract.py`). If `LLMUnavailable` is raised, or the LLM leaves a term out, regex patterns fill the gap. Regex terms carry `source="regex"` and their own verbatim quote.

**Quote check.** An LLM quote that is not on any page (after whitespace is normalised) is dropped. A numeric value that does not appear in its own quote is re-read from the quote by regex. If that also fails, the term becomes `not_found`. For deck claims, a metric whose LLM quote was verified but whose value failed the check is not refilled by regex, so a bad value is not swapped for a different guess.

**Refuse paths.** These stop with a readable message, not a silent wrong number:

- A PDF with no text layer (a scan): `ValueError`, "OCR is not supported".
- An empty DOCX: `ValueError`.
- A SAFE with amount ≥ cap, a discount outside 0–1, or a SAFE holder with no as-converted shares in a priced round: `ValueError`.
- A pool target plus investor stake ≥ 100 %, or a non-positive pre-money, amount or burn: `ValueError`.
- A waterfall that cannot pay out the whole exit: `ValueError`.
- A deck claim with no matching model cell or term is not compared. `reconcile.unchecked` lists it so the app can say so.
- A decision without a valid choice, with a reason under 10 characters, or "deck is right" without a model cell like `Summary!C7`: `ValueError` from `session.add_decision`.

## Data shapes

All shared types are in `roundcheck/types.py`: `Term`, `Holder`, `RoundResult`, `Fact`, `Claim`, `Conflict`, `ClauseDiff` and `CallLog`. The module contract is in [CONTRACT.md](CONTRACT.md).
