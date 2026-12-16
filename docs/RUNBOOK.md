# Runbook

One page: how to run Round Check, what to do when a model fails, and how to rerun every check. Python 3.11 or newer.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py          # http://localhost:8501
```

Choose "Try the sample company" to load the synthetic sample. With no key and no Ollama, extraction uses regex only and nothing leaves the machine.

## With a free key

Any one of these is enough. Providers without a key are skipped.

- Environment variables: `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`.
- Streamlit secrets: the same names in `.streamlit/secrets.toml` (do not commit it).
- Sidebar: "Free AI keys (optional)" has a box for each of the three. Keys stay in the session's memory and are never logged.

Order tried: Groq, Gemini, OpenRouter (3 `:free` models in turn), then local Ollama if a 1 s probe of `127.0.0.1:11434` answers. The sidebar shows calls, tokens, the provider used and €0 for the session.

## Local only (Ollama)

```bash
ollama pull qwen3:4b
```

Turn on "Local only (Ollama)" in the sidebar. Only Ollama is called. Settings:

- `ROUNDCHECK_OLLAMA_MODEL`: another local model (default `qwen3:4b`).
- `ROUNDCHECK_OLLAMA_TIMEOUT`: seconds per call in local-only mode (default 240). As the last fallback behind hosted providers, Ollama gets 60 s.

## No-LLM mode

Turn on "No-LLM mode (regex only)" in the sidebar. No model is called; the what-if step uses its regex planner. Use it to demo with no network.

## When something fails

| What you see | What it means | What to do |
|---|---|---|
| Call log: `HTTP 429` | Rate limit. If the provider sends `Retry-After` of 10 s or less, the app waits once; otherwise it moves to the next entry. On 16 Dec 2026 OpenRouter returned 429 "Rate limit exceeded: free-models-per-day" for every `:free` model: that is a daily cap, so retrying the same day does not help. | Add a second provider's key (Groq or Gemini), switch to Local only, or use No-LLM mode. For evals, rerun the next day. |
| Call log: `HTTP 404` on `meta/muse-ember-1.1:free` | On 16 Dec 2026 OpenRouter answered "This model is unavailable for free". | Nothing. The chain falls through to the next model. |
| Call log: `HTTP 401` or `403` | Bad key. That provider's other models are skipped. | Check the key. |
| Call log: Ollama "Read timed out" | The local model did not answer in time (60 s as a fallback, 240 s in local-only). A cold model is slowest. | Run one small call to warm it, raise `ROUNDCHECK_OLLAMA_TIMEOUT`, or use the smaller default `qwen3:4b`. |
| Call log: Ollama "skipped: no connection" | Ollama is not running. | `ollama serve`, or ignore it on a hosted app. |
| "No LLM answered" warning | Every provider failed. Values come from regex. | Check every term card against its quote; the confirm step still requires it. |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q             # 1 live LLM test is skipped unless RUN_LIVE=1
```

## Rerun every eval

Each script writes a dated JSON file to `eval/`. Hosted runs use free tiers and can hit the daily cap.

```bash
# Sample pack against sample/gold.json
python scripts/eval_sample.py              # regex only (default), no network
python scripts/eval_sample.py --hosted     # hosted free chain
python scripts/eval_sample.py --llm        # local Ollama only (alias --local); --ollama-timeout N

# Held-out sets (rebuild documents first if needed)
python eval/make_heldout.py; python eval/make_heldout2.py; python eval/make_heldout3.py
python scripts/eval_heldout.py --set 1 --regex
python scripts/eval_heldout.py --set 2 --regex
python scripts/eval_heldout.py --set 3 --regex
python scripts/eval_heldout.py --set 2 --hosted --label after
python scripts/eval_heldout.py --set 3 --hosted --label after
```

Options on both scripts: `--cache` turns on the on-disk answer cache (off by default; it stores document text), `--out FILE` sets the result file. `eval_heldout.py --label X` adds a suffix to the default file name.

## Founder action count

```bash
python scripts/time_app_run.py            # drives app.py on the sample in No-LLM mode
python scripts/time_app_run.py --before   # also drives the last committed app.py (needs git)
```

It prints wall time per step and the founder actions (ticks, guesses, choices, reasons, clicks). Wall time is app time, not human time.
