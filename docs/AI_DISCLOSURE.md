# AI disclosure

## Models used at runtime

Round Check uses an LLM for one job only: turning document text into structured fields (terms, deck claims), each with a quote. It never computes, compares or recommends. Model names are the constants in `roundcheck/llm.py`.

| Order | Provider | Model | Plan | Role | Data leaves the machine? |
|---|---|---|---|---|---|
| 1 | Groq | `openai/gpt-oss-20b` (open-weight) | free tier, own key (`GROQ_API_KEY` or sidebar) | first choice for extraction | yes, to Groq |
| 2 | Google Gemini (OpenAI-compatible endpoint) | `gemini-2.5-flash-lite` | free tier, own key (`GEMINI_API_KEY`) | fallback if Groq is missing, rate-limited or failing | yes, to Google |
| 3-5 | OpenRouter | `nvidia/nemotron-3.5-super-vl:free`, then `meta/muse-ember-1.1:free`, then `google/gemma-4-31b-it:free` | free models, own key (`OPENROUTER_API_KEY`) | next fallbacks, tried in that order | yes, to OpenRouter and its upstream host |
| 6 | Ollama (local) | `qwen3:4b` (open-weight; change with `ROUNDCHECK_OLLAMA_MODEL`) | free, runs on your machine | last fallback, tried only if a 1 s probe of `127.0.0.1:11434` answers; the only provider in "local only" mode | no |
| — | none | regex patterns in `roundcheck/extract.py` | n/a | used when no provider answers | no |

All calls use `temperature: 0` and JSON mode. A provider without a key is skipped. No paid model is used at runtime, and none is needed. The sample mode works with no key at all.

Other runtime tools, none of them AI: pdfplumber, python-docx and openpyxl for reading files; plain Python for the maths, reconciliation and clause comparison. See the library table in the [README](../README.md#libraries-and-sources).

## Calls per run

`extract.py` makes these `chat_json` calls:

- `extract_terms`: 1 call per term sheet or SAFE, plus at most 1 repair call (`repair_terms`). The repair call re-asks only for keys whose quote failed the word-for-word check, or that the maths needs and nobody found, and only sends the pages that matter. Its answers pass the same quote check. One round, whatever it returns.
- `extract_claims`: 1 call per deck.
- `whatif.plan`: 1 call per what-if question the founder asks on the report step, plus at most 1 repair call (`whatif_repair`) when a change fails the check. Optional; none in the sample run below.

The sample pack (term sheet + SAFE + deck) needs **3 successful calls**, or up to 5 if both term documents need a repair round. Each provider gets at most one JSON-repair retry, and a provider that rate-limits or fails passes the call to the next one in the table. Every attempt, successful or not, is listed in the app's call log with its token counts.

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
- Hosted providers use other tokenizers, so their counts will differ somewhat. We did not run a hosted provider for this measurement. Expect the same order of size: about 5,500 tokens and 3 calls per run. Free-tier limits change, so check each provider's current limits.
- The first call on a cold machine can exceed the 180 s Ollama timeout, as it did here. The chain then falls back to regex for that document, and the call log shows the timeout.

## AI-assisted building

The code and the docs of this project were written with the help of Claude Code (Anthropic, paid subscription), used as a development tool. Claude is not part of the product: no Anthropic model is called at runtime, and no paid model of any kind is used when Round Check runs. The team reviewed, ran and tested the code, and made the product decisions.
