# Evaluation

Everything here was run on 9 December 2026 on a Windows 11 laptop with Python 3.14. The only test data is the synthetic sample in `sample/`. Its answer key is `sample/gold.json`. The code changed during the evaluation, so each result below says which state it was measured on.

## Test suite

```bash
python -m pytest -q
```

Latest result: **84 passed, 1 skipped** (85 collected). The skipped test is the live LLM call in `tests/test_llm.py`; it runs only with `RUN_LIVE=1`. `tests/test_session.py` was included and passed, even though the UI was still being built at the time.

| File | Tests |
|---|---|
| test_maths.py | 26 |
| test_parse.py | 15 |
| test_session.py | 15 |
| test_extract.py | 9 |
| test_clauses.py | 5 |
| test_llm.py | 5 (1 live, skipped) |
| test_reconcile.py | 5 |
| test_sample.py | 5 |

`test_sample.py` checks that every gold quote appears word for word in the sample PDFs, that the model cells hold the gold values, and that the generator rebuilds `gold.json` exactly.

## Sample run, regex only (no LLM)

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

### What the first run caught

The first run found five regex errors and one modelling mismatch. The team fixed the regex patterns and aligned `gold.json` with `maths.py`:

- The SAFE valuation cap was read as 250,000 instead of 6,000,000. The pattern ran past the end of the sentence into "Purchase Amount: EUR 250,000". That misread made the maths refuse to run (`ValueError: SAFE needs 0 < amount < valuation cap`). This is the refuse path working: no wrong table was produced.
- Board seats were read as 3 (the board size) instead of 1 (investor seats).
- Participation and its 3x cap were missed because the document says "participates", not "participating".
- The 5M payout was 2,648,078 in `maths.py` against 2,681,818 in gold. `maths.py` gives the converted SAFE a 1x preference (YC "Safe Preferred"); gold had treated it as common. Gold now uses the same assumption.

### Negative result that still stands: two deck errors in regex mode

- **Deck cash missed.** "€1.2M in the bank" has no "cash" keyword. So the cash conflict (deck 1.2M vs model 1.1M, 9.1 %, medium) is not found.
- **False burn conflict.** The burn pattern reads across a line break from "burn" to "Gross margin 61%" and takes 0.61 as the burn. Reconcile then flags 0.61 against the model's 100,000 as a high-severity conflict. The deck's real figure, "€100k monthly burn", matches the model. A founder sees the quote "burn / Gross margin 61%" on the card and can mark it, but the app should not show it.

## Sample run, LLM on local Ollama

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

### Negative result: the LLM's SAFE instrument label is in the wrong case

On the SAFE, the LLM returned `instrument = "SAFE_post"` instead of `"safe_post"`. Its quote is real and on the page, so it passes the quote check. But text values are not checked against their quote, and `extract._coerce` keeps the string as returned. Anything comparing to `"safe_post"` will not match. A founder sees the odd value on the gate-1 card. The fix is to lowercase `instrument` and `anti_dilution` and check them against their allowed values in `_coerce`. Not fixed at the time of writing.

## Summary

- After the fixes, the pure-code parts (maths, reconcile, clauses, session) pass their tests and match gold on all 5 maths checks.
- Regex-only extraction now reads all 17 sample terms correctly. On the deck it still misses 1 of 5 conflicts and adds 1 false one.
- Local LLM extraction got every term-sheet term and every deck claim right, and found all 5 conflicts with none false. It took minutes on a laptop, and its text labels need validation.
- Every number here comes from one synthetic company, and the prompts and regex were tuned on it, partly in response to this evaluation. The results show the pipeline works end to end. They do not show accuracy on real term sheets.
