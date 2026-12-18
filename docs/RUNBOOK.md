# Runbook

One page: how to run Round Check, what to do when a model fails, and how to rerun every check. Python 3.11 or newer.

## Run locally

The app is a FastAPI backend (`web/backend`) that serves the built React frontend (`web/frontend`). Python 3.11 or newer, Node 20 or newer.

```bash
pip install -r requirements.txt
cd web/frontend && npm ci && npm run build && cd ../..
uvicorn web.backend.main:app --port 8601      # http://localhost:8601 (app at /, API at /api/*)
```

Run one uvicorn worker only: sessions live in that process's memory (see [DEPLOY.md](DEPLOY.md#3-check-a-deployment)).

Choose "Try the sample company" to load the synthetic sample. **How it works** in the header explains the five steps. With no key and no Ollama, extraction uses regex only and nothing leaves the machine.

**Dev mode** (hot reload on both sides), two terminals:

```bash
uvicorn web.backend.main:app --reload --port 8601   # API
cd web/frontend && npm run dev                      # Vite on http://localhost:5173, proxies /api to :8601
```

The proxy is set in `web/frontend/vite.config.ts`. The HTTP contract is [web/API.md](../web/API.md).

**Docker:** `docker build -t round-check . && docker run --rm -p 8601:7860 round-check`.

## With a free key

Any one of these is enough. Providers without a key are skipped.

- Environment variables: `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` (on a host: its secrets box).
- In the app: **Settings** → paste a free Groq, Gemini or OpenRouter key. Keys stay in that session's server memory, are never logged, and are never sent back to the browser (the API reports only which providers have a key).

Order tried: Groq, Gemini, OpenRouter (3 `:free` models in turn), then local Ollama if a 1 s probe of `127.0.0.1:11434` answers. The header shows the reading mode; the report lists every AI call with its tokens.

## Local only (Ollama)

```bash
ollama pull qwen3:4b
```

In **Settings**, choose "Local Ollama" (it can only be chosen while Ollama answers on the server's machine). Only Ollama is called. Settings:

- `ROUNDCHECK_OLLAMA_MODEL`: another local model (default `qwen3:4b`).
- `ROUNDCHECK_OLLAMA_TIMEOUT`: seconds per call in local-only mode (default 240). As the last fallback behind hosted providers, Ollama gets 60 s.

## No-LLM mode

In **Settings**, choose "No-LLM mode" (with no key the app starts in it). No model is called; the what-if step uses its regex planner. Use it to demo with no network.

## When something fails

| What you see | What it means | What to do |
|---|---|---|
| Call log: `HTTP 429` | Rate limit. The OpenRouter free tier allows 50 `:free` requests per day per account (check `free_model_daily_requests` at `GET https://openrouter.ai/api/v1/key`); on 18 Dec 2026 a day of eval runs used it up. If the provider sends `Retry-After` of 10 s or less, the app waits once; otherwise it moves to the next entry. On 16 Dec 2026 OpenRouter returned 429 "Rate limit exceeded: free-models-per-day" for every `:free` model: that is a daily cap, so retrying the same day does not help. | Add a second provider's key (Groq or Gemini), switch to Local only, or use No-LLM mode. For evals, rerun the next day. |
| Call log: `HTTP 404` on `meta/muse-ember-1.1:free` | On 16 Dec 2026 OpenRouter answered "This model is unavailable for free". | Removed from `llm.OPENROUTER_MODELS` on 18 Dec 2026. If another model starts doing this, remove it the same way. |
| Call log: `HTTP 401` or `403` | Bad key. That provider's other models are skipped. | Check the key. |
| Call log: Ollama "Read timed out" | The local model did not answer in time (60 s as a fallback, 240 s in local-only). A cold model is slowest. | Run one small call to warm it, raise `ROUNDCHECK_OLLAMA_TIMEOUT`, or use the smaller default `qwen3:4b`. |
| Call log: Ollama "skipped: no connection" | Ollama is not running. | `ollama serve`, or ignore it on a hosted app. |
| "AI is reading …" for more than 10 s | The free model is slow or rate-limited. | Click "Don't wait, read without AI", or wait: after 45 s unfinished documents are read by pattern matching on their own. A local Ollama model gets 240 s, because it is slower. |
| "No LLM answered" warning | Every provider failed. Values come from regex. | Compare each value with its quote. More values are uncertain in this mode, so more of them need their own tick. |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q             # 1 live LLM test is skipped unless RUN_LIVE=1
python -m pytest tests/test_api.py -q   # the HTTP API alone: sample flow end to end + every gate
cd web/frontend && npm test             # frontend tests (vitest)
```

## Rerun every eval

Each script writes a dated JSON file to `eval/`. Hosted runs use free tiers and can hit the daily cap.

```bash
# Sample pack against sample/gold.json
python scripts/eval_sample.py              # regex only (default), no network
python scripts/eval_sample.py --hosted     # hosted free chain
python scripts/eval_sample.py --llm        # local Ollama only (alias --local); --ollama-timeout N
python scripts/eval_sample.py --hosted --workers 1 --label workers1   # one document after another (for timing)

# Held-out sets (rebuild documents first if needed)
python eval/make_heldout.py; python eval/make_heldout2.py; python eval/make_heldout3.py; python eval/make_heldout4.py
python scripts/eval_heldout.py --set 1 --regex
python scripts/eval_heldout.py --set 2 --regex
python scripts/eval_heldout.py --set 3 --regex
python scripts/eval_heldout.py --set 4 --regex          # set 4 includes a DOCX term sheet
python scripts/eval_heldout.py --set 4 --hosted --label after2
```

Options on both scripts: `--cache` turns on the on-disk answer cache (off by default; it stores document text), `--out FILE` sets the result file, `--label X` adds a suffix to the default file name (a labelled file is never overwritten by `eval_heldout.py`). `eval_sample.py --workers N` sets how many documents are read in parallel (default 2).

**Free-tier budget.** OpenRouter's free tier allows 50 `:free` requests per day per account without credits (`GET https://openrouter.ai/api/v1/key` shows `free_model_daily_requests`). A hosted held-out set costs about 12-15 requests, a hosted sample run 3-5. Four hosted runs plus two sample runs use most of a day.

## Founder action count

```bash
python scripts/time_app_run.py --runs 5          # app compute per step via the API (TestClient), median of 5
python scripts/time_app_run.py --runs 5 --ui     # also clicks through the built React app in Edge (Playwright)
```

`--ui` needs `web/frontend/dist` (run `npm run build` in `web/frontend`) and a free port (`--port`, default 8603). It counts clicks and typed fields twice, keeping the example guesses and typing its own, and saves `eval/results_app_run_<date>.json` (or `--out FILE`). The times are app and script times, not human time.
