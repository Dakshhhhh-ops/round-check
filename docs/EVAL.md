# Evaluation

The only test data is the synthetic sample in `sample/`, with its answer key `sample/gold.json`. **The regex patterns and prompts were tuned on this sample, so every number on this page is fitted to it.** For documents the extractor was not written against, see [EVAL_HELDOUT.md](EVAL_HELDOUT.md).

## Latest runs (15 December 2026)

Windows 11 laptop, Python 3.14. `roundcheck/extract.py` SHA-256 prefix `f23693700ada`. Each run writes a JSON summary to `eval/`, named in the table.

### Test suite

```bash
python -m pytest -q
```

Result on 16 Dec 2026: **169 passed, 1 skipped**. The skipped test is the live LLM call in `tests/test_llm.py`, which runs only with `RUN_LIVE=1`. Other files change as the team works, so rerun for the current count. New tests this round cover:
- the cache being off by default (a default `chat_json` call writes no file)
- the OpenRouter `:free` list tried in order
- the fallback reason in the call log
- the Ollama probe and timeouts
- the repair round firing once and holding at one call
- regex quotes widened to their sentence
- the `warnings=` kwarg

### Sample pack: regex, hosted free model and local qwen3:4b

| Check | Regex only (fitted to sample) | Hosted free chain | Local Ollama qwen3:4b |
|---|---|---|---|
| Command | `python scripts/eval_sample.py --regex` | `python scripts/eval_sample.py --hosted` | `python scripts/eval_sample.py --llm` |
| Result file | `eval/results_sample_regex_2026-12-15.json` | `eval/results_sample_hosted_2026-12-15.json` | `eval/results_sample_llm_2026-12-15.json` |
| Model that answered | none | `nvidia/nemotron-3.5-super-vl:free` on OpenRouter (Groq and Gemini had no key) | `qwen3:4b` |
| Terms correct (term sheet + SAFE) | 17 / 17 | 17 / 17 | 16 / 17 (SAFE `pro_rata` missed) |
| Deck claims correct | 6 / 6 (plus TAM, which is not compared) | 6 / 6 (plus TAM) | 6 / 6 (plus TAM) |
| Planted conflicts found, value and severity | 5 / 5, 0 false | 5 / 5, 0 false | 5 / 5, 0 false |
| Maths on confirmed terms vs gold | 5 / 5 | 5 / 5 | 5 / 5 |
| LLM calls (incl. repair) | 0 | 3, all ok, no repair needed | 4, all ok (1 `repair_terms`) |
| Tokens (prompt + completion) | 0 | 2,341 + 6,510 | 2,928 + 19,784 |
| Extraction time, 3 documents | 0.014 s | 49.4 s (about 16 s per document) | 433.5 s (about 145 s per document) |

Regex rerun on 16 Dec 2026 with the current code (`python scripts/eval_sample.py`, `eval/results_sample_regex_2026-12-16.json`): the same scores (17/17 terms, 6/6 claims, 5/5 conflicts, 0 false, 5/5 maths), extraction 0.025 s, total 2.1 s. The hosted and local columns were not rerun with the current code.

Rerun on 18 Dec 2026 with the 17 Dec code (sha `db53e0822ec9`): regex `eval/results_sample_regex_2026-12-18.json`, extraction 0.020 s; hosted, documents one after another (`--workers 1`) `eval/results_sample_hosted_2026-12-18_workers1.json`, extraction 85.4 s; hosted, documents in parallel (`--workers 2`, the default) `eval/results_sample_hosted_2026-12-18_workers2.json`, extraction 45.5 s. All three: 17/17 terms, 6/6 claims, 5/5 conflicts, 0 false, 5/5 maths. Hosted: 3 calls, no follow-up.

In regex mode, the deck cash and the false burn conflict from 9 December are fixed: 6/6 claims, 5/5 conflicts, no false positives. The `--hosted` run used `local_only=False`. Ollama was skipped in that run because the probe used `localhost`, which hung on this laptop; `llm.py` now probes `127.0.0.1`. qwen3:4b wrote about 5,000 completion tokens per call even with `/no_think`. That explains most of its 145 s per document.

## History (9 December 2026)

Everything below was measured on 9 December 2026 with older code (Ollama `qwen3:8b`, no repair round). It is kept as a record of what the first runs caught.

### Sample run, regex only (no LLM), 9 Dec

```bash
python scripts/eval_sample.py
```

This is the path a judge gets with no key and no Ollama. The script parses the sample, extracts with `use_llm=False`, runs the maths, reconciles and compares clauses, then scores everything against `gold.json`.

| Check | First run | Latest run (after the regex fixes) |
|---|---|---|
| Term sheet terms correct | 8 / 11 | **11 / 11** |
| SAFE terms correct | 5 / 6 | **6 / 6** |
| Terms reported that gold says are absent | 0 | 0 |
| Deck claims correct | 4 / 6 | 4 / 6 (plus 2 wrong extras) |
| **Planted conflicts found** (value and severity match) | 4 / 5 | **4 / 5** |
| False conflicts | 1 (burn) | **1 (burn)** |
| Maths straight on unconfirmed extracted terms | refused | ran |
| Maths on confirmed terms vs gold (5 checks) | 4 / 5 | **5 / 5** |
| Clauses shown / differing from the standard | 9 / 4 | 10 / 4 (Participation, Option pool, MFN, Valuation cap / discount), same as on gold terms |

The 5 maths checks: price per share, new pool shares, Founder A's ownership after the round, Investor 1's payout at all 5 exits, and runway with the round.

#### What the first run caught

The first run found five regex errors and one modelling mismatch. The team fixed the regex patterns and aligned `gold.json` with `maths.py`:

- The SAFE valuation cap was read as 250,000 instead of 6,000,000. The pattern ran past the end of the sentence into "Purchase Amount: EUR 250,000". That misread made the maths refuse to run (`ValueError: SAFE needs 0 < amount < valuation cap`). This is the refuse path working: no wrong table was produced.
- Board seats were read as 3 (the board size) instead of 1 (investor seats).
- Participation and its 3x cap were missed because the document says "participates", not "participating".
- The 5M payout was 2,648,078 in `maths.py` against 2,681,818 in gold. `maths.py` gives the converted SAFE a 1x preference (YC "Safe Preferred"); gold had treated it as common. Gold now uses the same assumption.

#### Negative result on 9 Dec, fixed by 15 Dec: two deck errors in regex mode

- **Deck cash missed.** "€1.2M in the bank" has no "cash" keyword. So the cash conflict (deck 1.2M vs model 1.1M, 9.1 %, medium) is not found.
- **False burn conflict.** The burn pattern reads across a line break from "burn" to "Gross margin 61%" and takes 0.61 as the burn. Reconcile then flags 0.61 against the model's 100,000 as a high-severity conflict. The deck's real figure, "€100k monthly burn", matches the model. A founder sees the quote "burn / Gross margin 61%" on the card and can mark it, but the app should not show it.

### Sample run, LLM on local Ollama qwen3:8b, 9 Dec

```bash
python scripts/eval_sample.py --local
```

Same scoring, with `use_llm=True, local_only=True` (Ollama `qwen3:8b`). The full run used the code before the regex fixes. Its term-sheet call timed out on the cold model (180 s limit), so the term sheet fell back to the old regex. We then re-ran `extract_terms` on the term sheet alone, with the model warm, after the fixes. The regex column shows the latest code.

| Check | Regex only (latest) | LLM (local qwen3:8b) |
|---|---|---|
| Term sheet terms correct | 11 / 11 | **11 / 11** (warm re-run; 8 / 11 in the full run, where old regex was used) |
| SAFE terms correct | 6 / 6 | 5 / 6 (see negative result below) |
| Deck claims correct | 4 / 6 | **6 / 6** (plus 1 extra: TAM, which is not compared) |
| Planted conflicts found | 4 / 5 | **5 / 5** |
| False conflicts | 1 | **0** |
| Extraction time | 0.01 s | 161 s (term sheet, warm); about 212 s (SAFE + deck) |
| Tokens | 0 | 5,501 for 3 calls (see [AI_DISCLOSURE.md](AI_DISCLOSURE.md#measured-tokens)) |

The LLM found the deck cash and the real burn figure, which regex still misses. In the term-sheet re-run, the participation cap value came from regex. This is by design: when the LLM leaves out a key, regex fills it.

#### Negative result on 9 Dec: the LLM's SAFE instrument label is in the wrong case

On the SAFE, the LLM returned `instrument = "SAFE_post"` instead of `"safe_post"`. Its quote is real and on the page, so it passes the quote check. But text values are not checked against their quote, and `extract._coerce` keeps the string as returned. Anything comparing to `"safe_post"` will not match. A founder sees the odd value on the gate-1 card. The fix is to lowercase `instrument` and `anti_dilution` and check them against their allowed values in `_coerce`. Fixed since: `_coerce` now maps enum values onto the allowed set or drops them (`test_enum_values_mapped_or_dropped`).

## Summary (15 December 2026)

- On the sample, regex alone now gets 17/17 terms, 6/6 claims and 5/5 conflicts with none false. This is fitted: the rules were written against this sample.
- The free hosted model (OpenRouter `nvidia/nemotron-3.5-super-vl:free`) matched that in 3 calls and about 16 s per document. Local qwen3:4b needed 4 calls and about 145 s per document, and missed one SAFE term.
- Every number here comes from one synthetic company. For generalisation, read the held-out set 2 numbers in [EVAL_HELDOUT.md](EVAL_HELDOUT.md): regex reaches 0.568 recall on terms there, and the hosted free LLM chain plus regex reached 0.727 (32 / 44 terms, 10 / 10 deck claims) on 15 Dec and 0.750 (33 / 44) on 16 Dec. On set 3 (16 Dec) hosted reached 0.792 (38 / 48) and regex 0.500 (24 / 48). On held-out set 4 (written 17 Dec before the latest changes, never tuned on) hosted went from 38 / 47 (recall 0.809, precision 0.950) to 40 / 47 (recall 0.851, precision 0.930); regex stayed at 20 / 47 (0.426). Three more runs later on 18 Dec gave 40, 41 and 40 / 47 with 1 wrong value each ([details](EVAL_HELDOUT.md#set-4-again-three-runs-18-dec-later)). Sets 2 and 3 after the same changes are fitted: 39 / 44 and 45 / 48 hosted.
