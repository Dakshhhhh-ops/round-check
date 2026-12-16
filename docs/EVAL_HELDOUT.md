# Held-out evaluation

`docs/EVAL.md` scores the pipeline on `sample/`. The regex patterns were fixed against that same sample, so a good score there proves little. This page scores extraction on documents the extractor was never tuned on.

Measured on 9 December 2026 (Windows 11 laptop, Python 3.14). The extractor version is `roundcheck/extract.py` with SHA-256 prefix `caecba2ac694`, recorded in `eval/results.json`. If `extract.py` changes, these numbers are out of date until the script is rerun.

## Method

```bash
python eval/make_heldout.py                                  # 11 PDFs + eval/heldout_gold.json
python scripts/eval_heldout.py --regex                       # regex only, no network, under 1 s
python scripts/eval_heldout.py --llm --ollama-timeout=900    # local Ollama qwen3:8b, then regex fills gaps
```

**Documents.** `eval/make_heldout.py` writes 11 synthetic PDFs with fpdf2. The phrasings were written for this set and not copied from any real legal document. Every company and investor in them is invented.

| Doc | What it tests |
|---|---|
| `ts1_priced_1x_nonpart` | Priced Series A, 1x non-participating, "Aggregate Proceeds", "EUR 12,000,000 pre-money", board "one by the Series A investors" |
| `ts2_priced_2x_participating_uncapped` | 2x participating with no cap, written without the word "participating"; "four-year vesting"; "No pro rata rights" |
| `ts3_priced_full_ratchet_2_seats` | 1.5x non-participating, full ratchet, "appoint two (2) members" |
| `safe1_post_money_cap_only` | Post-money SAFE, cap only, "measured on a post-money basis" |
| `safe2_discount_only` | "Discount Rate: 85%", "Valuation Cap: none.", "Most Favored Nation: not applicable" |
| `safe3_pre_money_cap_mfn` | Pre-money SAFE with cap, 20 % discount and MFN |
| `bsa_air_french` | French BSA AIR: montant de souscription, valorisation plafond, décote, MFN |
| `messy_table_seed` | Deal summary as a table: "€1.5m", "1,500 k€", "6,000 k€", "8 % post", "1x non-part.", "broad-based WA" |
| `deckA_brightfern`, `deckB_tidewater`, `deckC_kestrel` | Decks with planted ARR, runway, headcount, burn and raise claims ("ARR 2,4 M€", "41 FTE", "Runway: ~20 months") |

**Gold.** `eval/heldout_gold.json` gives, for each document, the value of every key the text states, plus an evidence string. A key missing from gold means the document does not state it, so any value the extractor returns for that key counts against precision. The generator asserts that every evidence string appears verbatim in the text `parse.pdf_pages` reads. The build fails if one does not. A BSA AIR with a pre-money cap is mapped to `safe_pre`, the closest value in `TERM_KEYS`.

**Scores (per key, pooled over documents).** `correct` means the value was extracted and equals gold (numbers to a relative 1e-6).
- precision = correct / extracted
- recall = correct / stated in gold
- value accuracy = correct / (extracted and stated in gold)

For decks, every extracted claim that matches no gold claim counts as an extra error.

**LLM mode** calls `extract_terms` / `extract_claims` with `use_llm=True, local_only=True`. The script wraps `extract.chat_json` to keep the raw reply. It then replays the same `_locate` / `_check_term` checks the app uses, to count quotes that were rejected because they are not verbatim and values that were rejected because the quote does not support them. Calls and tokens come from `llm.CALL_LOG`.

## Results

### Regex only (`use_llm=False`), complete

| | Gold | Extracted | Correct | Precision | Recall | Value accuracy |
|---|---|---|---|---|---|---|
| **Terms (8 docs)** | 57 | 42 | 39 | **0.929** | **0.684** | 0.929 |
| **Deck claims (3 decks)** | 11 | 10 | 10 | **1.000** | **0.909** | 1.000 |

Every extracted key was a key that gold states: 42 extracted, 42 stated in gold. No key came back for a document that does not state it. For example, the uncapped participation in `ts2` correctly produced no `participation_cap_multiple`. The 3 errors are wrong values, not invented keys.

Per key (terms):

| Key | Gold | Extracted | Correct | Precision | Recall |
|---|---|---|---|---|---|
| instrument | 8 | 7 | 5 | 0.714 | 0.625 |
| investment_amount | 8 | 5 | 5 | 1.0 | 0.625 |
| pre_money_valuation | 4 | 2 | 2 | 1.0 | 0.5 |
| valuation_cap | 3 | 3 | 3 | 1.0 | 1.0 |
| discount | 3 | 3 | 3 | 1.0 | 1.0 |
| option_pool_post_pct | 4 | 3 | 3 | 1.0 | 0.75 |
| liq_pref_multiple | 4 | 3 | 3 | 1.0 | 0.75 |
| participating | 4 | 2 | 2 | 1.0 | 0.5 |
| anti_dilution | 4 | 3 | 3 | 1.0 | 0.75 |
| pro_rata | 4 | 4 | 4 | 1.0 | 1.0 |
| mfn | 3 | 3 | 2 | 0.667 | 0.667 |
| board_seats_investor | 4 | 2 | 2 | 1.0 | 0.5 |
| founder_vesting_months | 4 | 2 | 2 | 1.0 | 0.5 |

Per metric (deck claims): arr 3/3, runway_months 3/3, monthly_burn 1/1, raise_amount 1/1, headcount 2/3. No extra claims.

Per document (terms): ts1 7/10, ts2 6/10, ts3 10/10, safe1 3/4, safe2 2/4, safe3 5/5, BSA AIR 5/5, messy table 1/9.

### LLM mode (local Ollama qwen3:8b), incomplete: a negative result

The LLM run did not finish, and `eval/results.json` holds no LLM entry. Only these lines were measured (`eval/llm_run_partial.log`):

| Run | Doc | Result |
|---|---|---|
| App timeout (180 s per call) | ts1 | The call timed out after 182.5 s. Extraction fell back to regex: 7/10, the same as regex mode. |
| `--ollama-timeout=900` | ts1 | LLM answered in 255.8 s: 7/10 correct |
| `--ollama-timeout=900` | ts2 | LLM answered in 207.7 s: 7/10 correct (regex alone: 6/10) |
| `--ollama-timeout=900` | ts3, safe1 | Ollama dropped the connection (`ConnectionResetError`, then connection refused). The session was restarted at this point. Both fell back to regex: 10/10 and 3/4. |

What this shows:
1. **On this laptop, qwen3:8b on Ollama does not fit inside the app's own 180 s timeout for one term sheet.** The model ran 30 % on CPU and 70 % on GPU on a 6 GB RTX 4050. In the app, local-only mode on such a machine silently degrades to regex for that document. The fallback works as designed (no crash, regex values with quotes), but the founder is not told the LLM was skipped unless the UI shows the call log.
2. On the two documents the LLM did read, it added 1 correct key in total over regex. The run log records only per-document counts, so this page does not say which keys changed.
3. Quote-verification rejections, call counts and token totals for LLM mode were **not measured**: the run that records them did not finish. Rerun `python scripts/eval_heldout.py --llm --ollama-timeout=900` with Ollama running and nothing else using it. Expect about 4 min per document, so about 45 min for all 11.

## Misses (regex mode), with the phrasing that broke

Wrong values. These are worse than misses, because the card shows a value:

| Doc | Key | Gold | Got | Phrasing |
|---|---|---|---|---|
| safe1 | instrument | safe_post | safe_pre | "Valuation Cap: $10,000,000, measured on a post-money basis". Only the exact phrase "post-money valuation cap" maps to safe_post; the bare word "SAFE" wins. |
| safe2 | instrument | safe_post | safe_pre | "Simple Agreement for Future Equity - post-money, discount only" |
| safe2 | mfn | False | True | "Most Favored Nation: not applicable to this instrument." The pattern matches the label and ignores the negation. |

Not found:

| Doc | Key | Phrasing |
|---|---|---|
| ts1 | investment_amount | "Aggregate Proceeds: EUR 3,000,000" |
| ts1 | pre_money_valuation | "EUR 12,000,000 pre-money" (number before the label) |
| ts1 | board_seats_investor | "three nominated by the founders, one by the Series A investors" |
| ts2 | investment_amount | "Offering Size: up to $1,750,000" |
| ts2 | participating | "the Series Seed shares in the remaining proceeds with the Common Stock on an as-converted basis" |
| ts2 | board_seats_investor | "the holders of Series Seed elect one (1) director" |
| ts2 | founder_vesting_months | "four-year vesting with a one-year cliff" (singular "year", hyphenated) |
| messy | instrument | "Seed, priced (pref. shares)" |
| messy | investment_amount | "Ticket €1.5m 1,500 k€ in total" (label "Ticket") |
| messy | pre_money_valuation | "Pre-money 6,000 k€" (no "valuation") |
| messy | option_pool_post_pct | "ESOP 8 % post" (no "pool") |
| messy | liq_pref_multiple | "Liq. pref 1x non-part." |
| messy | participating | "1x non-part." |
| messy | anti_dilution | "Anti-dil. broad-based WA" |
| messy | founder_vesting_months | "Vesting 4 yrs / 1 yr cliff" |
| deckB | headcount | "We are a team of 9 (7 engineers, 2 commercial)" |

What held up: the French BSA AIR (5/5, including "400 000 €" and "Décote : 15 %"), "Discount Rate: 85%" read as a 15 % discount, "Valuation Cap: none." correctly left empty, full ratchet, "appoint two (2) members", "ARR 2,4 M€", "41 FTE" and "Runway: ~20 months".

## What the founder sees for a miss

Every key in `TERM_KEYS` gets a card on the "Confirm terms" step (`app.py`). For a key the extractor did not find, the card shows an orange **not found** badge and no quote, with an empty value box and a "Not in this document" checkbox. The confirm button stays locked until the founder either types a value or ticks "Not in this document" on every such card. There is no approve-all. So the 16 misses above cost the founder typing, not a wrong calculation.

The 3 wrong values are different. They appear with a green **found** badge and a quote. For `safe2` the quote reads "Most Favored Nation", and the founder sees "not applicable" only by reading the source. The quote is verbatim but too short to show the negation. The founder has to tick "I checked this value", so the error can be caught. Nothing forces it to be caught.

## After fixes (fitted, not held out)

After the first run above, the extraction rules were changed to cover the misses listed here. The regex-only rerun on the same 8 documents then scored 57/57 terms (precision 1.0, recall 1.0) and 11/11 deck claims. **This second score is fitted:** the rules were tuned on these exact documents, so it shows that the misses are fixed, not how well extraction generalises. The first-run numbers above remain the honest held-out result. The new unit tests use fresh text written separately, not the eval documents.

## Held-out set 2 (written after the set 1 fixes)

Six term documents and two decks in `eval/docs2/`, gold in `eval/heldout2_gold.json`, generated by `eval/make_heldout2.py`. The regex score was the same before and after the code changes made between the runs (25 / 44 terms both times), so set 2 was not used to tune the rules.

| Run (15 Dec 2026) | Terms correct | Deck claims correct | File |
|---|---|---|---|
| Regex only, first run (`--set 2 --regex`) | 25 / 44 (P 0.893, R 0.568) | 6 / 10 (P 1.000, R 0.600) | `eval/results_heldout2_first_run.json` |
| Hosted free LLM chain + regex fill (`--set 2 --hosted`) | 32 / 44 (P 0.914, R 0.727) | 10 / 10 (P 1.000, R 1.000) | `eval/results_heldout2_hosted_2026-12-15.json` |

Hosted run: 12 calls, all answered, 4 of them repair calls, about 21 s per document. The quote check rejected 12 LLM values: 2 quotes that were not word for word, and 10 values that their own quote did not support. The weakest key is still the investor board-seat count (1 of 3 with the LLM, 0 of 3 with regex).
