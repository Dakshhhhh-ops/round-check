# AI disclosure

## Models used at runtime

Round Check uses an LLM for three jobs: turning document text into structured fields (terms, deck claims), each with a quote; turning the founder's what-if question or goal into a structured request, tied to the words used; and choosing which term changes to try next while looking for a way to reach that goal. It never computes, compares or recommends. Model names are the constants in `roundcheck/llm.py`.

| Order | Provider | Model | Plan | Role | Data leaves the machine? |
|---|---|---|---|---|---|
| 1-2 | Groq | `openai/gpt-oss-120b`, then `openai/gpt-oss-20b` (open-weight; since 18 Dec 2026, before that only the 20b model) | free tier, own key (`GROQ_API_KEY` or Settings) | first choice for extraction | yes, to Groq |
| 3 | Google Gemini (OpenAI-compatible endpoint) | `gemini-2.5-flash-lite` | free tier, own key (`GEMINI_API_KEY`) | fallback if Groq is missing, rate-limited or failing | yes, to Google |
| 4-5 | OpenRouter | `nvidia/nemotron-3.5-super-vl:free`, then `google/gemma-4-31b-it:free` | free models, own key (`OPENROUTER_API_KEY`) | next fallbacks, tried in that order. On 16 Dec 2026 `meta/muse-ember-1.1:free` returned HTTP 404 "This model is unavailable for free", so it was removed from the list in `llm.py` on 18 Dec 2026 | yes, to OpenRouter and its upstream host |
| 6 | Ollama (local) | `qwen3:4b` (open-weight; change with `ROUNDCHECK_OLLAMA_MODEL`) | free, runs on your machine | last fallback, tried only if a 1 s probe of `127.0.0.1:11434` answers; the only provider in "local only" mode | no |
| — | none | regex patterns in `roundcheck/extract.py` | n/a | used when no provider answers | no |

All calls use `temperature: 0` and JSON mode. A provider without a key is skipped. No paid model is used at runtime, and none is needed. The sample mode works with no key at all.

Other runtime tools, none of them AI: pdfplumber, python-docx and openpyxl for reading files; plain Python for the maths, reconciliation and clause comparison. See the library table in the [README](../README.md#libraries-and-sources).

## Calls per run

`extract.py` makes these `chat_json` calls:

Before any call, `extract.strip_injections` cuts sentences that address an AI reader ("ignore previous instructions ...") from the page text and warns the founder. Hidden text (white, pale on white, under 3 pt, or marked hidden in Word) is already dropped by `parse.pdf_pages` and `parse.docx_pages`.

- `extract_terms`: 1 call per term sheet or SAFE, plus at most 1 call with purpose `follow-up`. The follow-up asks only for keys that were dropped (quote not word for word, or value not readable from the quote), keys the maths needs, and keys this instrument normally states but that came back missing (`extract.EXPECTED_KEYS`). It sends only the pages that matter. Its answers pass the same quote check. One round, whatever it returns. Older result files call this call `repair_terms`.
- `extract_claims`: 1 call per deck.
- `whatif.plan`: 1 call (`whatif_plan`) per what-if question the founder asks on the report step, plus at most 1 repair call (`whatif_repair`) when a change fails the check. Optional; none in the eval runs below.
- `goal.seek`: at most 4 calls (`goal_step`) after the founder confirms a goal. Each reply picks up to 3 experiments; code runs or refuses them. On six test goals: 1 to 5 calls in all and 1,026 to 7,277 tokens per goal.

The sample pack (term sheet + SAFE + deck) needs **3 successful calls**, or up to 5 if both term documents need a follow-up call. Rerun hosted on 18 Dec 2026 with the current code: 3 calls, no follow-up needed, 2,407 prompt + 6,104 completion tokens (`eval/results_sample_hosted_2026-12-18_workers2.json`). Since 17 Dec the three documents are read in parallel (`extract.extract_many`, 2 workers), which changes wall time, not the number of calls. Each provider gets at most one JSON-repair retry, and a provider that rate-limits or fails passes the call to the next one in the table. Every attempt, successful or not, is listed in the app's call log with its token counts.

## Cost per run

Every model in the chain is a free tier or runs locally, so the cost is EUR 0 in every row. Calls count every attempt, including failed ones. Tokens are the `usage` fields the provider returned.

| Run | Mode / provider that answered | Calls (ok) | Prompt tokens | Completion tokens | Seconds | EUR | Source file |
|---|---|---|---|---|---|---|---|
| Sample pack, 3 documents (16 Dec) | regex only | 0 | 0 | 0 | 2.1 total | 0 | `eval/results_sample_regex_2026-12-16.json` |
| Sample pack, 3 documents (15 Dec, older code) | hosted chain; OpenRouter `nvidia/nemotron-3.5-super-vl:free` answered | 3 (3) | 2,341 | 6,510 | 53.4 total | 0 | `eval/results_sample_hosted_2026-12-15.json` |
| Sample pack, 3 documents (15 Dec, older code) | local Ollama `qwen3:4b` | 4 (4) | 2,928 | 19,784 | 436.6 total | 0 | `eval/results_sample_llm_2026-12-15.json` |
| Held-out set 2, per document (8 docs), baseline | hosted chain; OpenRouter `nemotron` answered every call | 1.50 (1.50) | 960 | 3,217 | 48.5 | 0 | `eval/results_heldout2_hosted_2026-12-16_baseline.json` |
| Held-out set 2, per document (8 docs), after follow-up | same | 1.62 (1.62) | 1,053 | 3,098 | 41.2 | 0 | `eval/results_heldout2_hosted_2026-12-16_after.json` |
| Held-out set 3, per document (7 docs), baseline | same | 1.71 (1.71) | 1,036 | 3,361 | 47.0 | 0 | `eval/results_heldout3_hosted_2026-12-16_baseline.json` |
| Held-out set 3, per document (7 docs), after follow-up | same, plus 4 failed attempts on the deck (429 daily cap, 404, Ollama timeout) | 2.14 (1.57) | 998 | 3,630 | 59.3 | 0 | `eval/results_heldout3_hosted_2026-12-16_after.json` |
| Sample pack, 3 documents (18 Dec), read one after another (`--workers 1`) | hosted chain; OpenRouter `nemotron` answered | 3 (3) | 2,407 | 6,795 | 85.4 extraction | 0 | `eval/results_sample_hosted_2026-12-18_workers1.json` |
| Sample pack, 3 documents (18 Dec), read in parallel (`--workers 2`, default) | same | 3 (3) | 2,407 | 6,104 | 45.5 extraction | 0 | `eval/results_sample_hosted_2026-12-18_workers2.json` |
| Held-out set 4, per document (7 docs), baseline (17 Dec) | same | 1.71 (1.71) | 1,076 | 3,011 | 43.2 | 0 | `eval/results_heldout4_hosted_2026-12-17_baseline.json` |
| Held-out set 4, per document (7 docs), after 17 Dec changes | same | 1.71 (1.71) | 1,129 | 3,312 | 49.6 | 0 | `eval/results_heldout4_hosted_2026-12-18_after2.json` |
| Held-out set 3, per document (7 docs), after 17 Dec changes | same | 1.57 (1.57) | 978 | 4,638 | 80.5 | 0 | `eval/results_heldout3_hosted_2026-12-18_after2.json` |
| Held-out set 5, per document (9 docs), before the 18 Dec changes | hosted chain; Groq `gpt-oss-20b` answered most | 2.11 (1.89) | 1,558 | 2,518 | 20.1 | 0 | `eval/results_heldout5_hosted_2026-12-18_before.json` |
| Held-out set 5, per document (9 docs), after them | hosted chain; Groq `gpt-oss-120b` first | 2.22 (1.89) | 1,966 | 1,653 | 15.8 | 0 | `eval/results_heldout5_hosted_2026-12-18_after.json` |

Per-document values are the file's `llm` totals divided by the number of documents. Seconds are wall time, including waiting on the free tier. The held-out scripts read one document at a time, so their seconds are per document, not per analysis; free-tier latency varied from 43 to 81 s per document across runs of the same code path on 17-18 Dec, so compare seconds only within one run.

## Measured tokens

This section is a dated record from older code (default model then `qwen3:8b`, no repair round). Measured on 9 December 2026 on the sample pack, with local Ollama `qwen3:8b` (Q4_K_M) and `local_only=True`, on a Windows 11 laptop. Token counts are the `usage` fields Ollama returns, read from `llm.CALL_LOG`. Command: `python scripts/eval_sample.py --local`.

| Call | Text sent (chars) | Prompt tokens | Completion tokens | Wall time | Result |
|---|---|---|---|---|---|
| `extract_terms`, term sheet (first try, cold model) | 2,776 | 0 | 0 | 180 s | timed out; regex used instead |
| `extract_terms`, term sheet (re-run, warm model) | 2,776 | 870 | 1,390 | 161 s | ok |
| `extract_terms`, SAFE | 858 | 461 | 1,167 | see below | ok |
| `extract_claims`, deck | 995 | 446 | 1,167 | see below | ok |
| **Per sample run (3 successful calls)** | 4,629 | **1,777** | **3,724** | | **5,501 tokens** |

Wall time of the full `--local` run: 394 s, of which extraction was 392 s. That includes the 180 s timeout. The SAFE and deck calls together took about 212 s. The term-sheet re-run was a separate run of `extract_terms` alone.

Notes on these numbers:

- Most of the completion is the JSON itself (one object per key, each with a quote). The `/no_think` switch keeps qwen3 from writing a long reasoning section.
- Ollama may not count prompt tokens it has cached from an earlier call. The prompt counts above are what it reported, not a tokenizer count.
- Hosted providers use other tokenizers, so their counts differ. The hosted sample run on 15 Dec used 8,851 tokens over 3 calls (see Cost per run above). Free-tier limits change, so check each provider's current limits.
- The first call on a cold machine can exceed the Ollama timeout (180 s then; 240 s in local-only mode now), as it did here. The chain then falls back to regex for that document, and the call log shows the timeout.

## AI-assisted building

The code and the docs of this project were written with the help of Claude Code (Anthropic, paid subscription), used as a development tool. Claude is not part of the product: no Anthropic model is called at runtime, and no paid model of any kind is used when Round Check runs. The team reviewed, ran and tested the code, and made the product decisions. Claude Code also wrote the synthetic test documents (held-out set 5 was written by a separate agent that had not read the extraction code) and collected the past cases and studies in [HUMAN_JUDGMENT.md](HUMAN_JUDGMENT.md).

The narration of the demo film is an AI voice, generated locally with Chatterbox TTS (open source, MIT). It is not used by the app.
