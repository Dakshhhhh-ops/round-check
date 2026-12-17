# Deploying Round Check

Judges need to test the agent at no cost. The plan:

1. **Main link:** Streamlit Community Cloud (free, runs straight from this public GitHub repo).
2. **Keyless fallback:** the app works with no API key at all (sample company + No-LLM mode), and anyone can paste their own free key in the sidebar.
3. **Run it yourself:** `pip install -r requirements.txt && streamlit run app.py`, or the Dockerfile.

Never commit a real key. `.streamlit/secrets.toml` is git-ignored. Keys go only into the hosting site's secrets box.

Docs checked on 9 Dec 2026. Platform limits can change, so look again before 19 Dec.

---

## 1. Streamlit Community Cloud (main link)

What it gives you, per the Streamlit docs: free hosting from a GitHub repo, 0.078 to 2 CPU cores, 690 MB to 2.7 GB RAM, and disk that is wiped on every restart. Round Check keeps uploads in session memory and writes nothing to disk, so that's fine. The LLM answer cache in `roundcheck/llm.py` is off unless `ROUNDCHECK_CACHE=1` is set; **do not add that variable** to the hosted app, because cached answers contain document text. Python defaults to 3.12. Community Cloud does **not** read `runtime.txt` or `.python-version`: you pick the version in a dropdown, and you can only change it later by deleting the app and deploying it again.

### Get free keys first (optional, about 5 minutes)

All three have free tiers and need no card. Copy each key straight into the Secrets box in step 6 below. Don't save it in any file in this repo.

| Secret name | Where to get it |
|---|---|
| `GROQ_API_KEY` | console.groq.com → API Keys → Create API Key |
| `GEMINI_API_KEY` | aistudio.google.com → Get API key → Create API key |
| `OPENROUTER_API_KEY` | openrouter.ai → Keys → Create Key (the app only calls `:free` models) |

The app tries Groq, then Gemini, then OpenRouter (3 `:free` models in turn, listed in `roundcheck/llm.py`), and skips any provider that has no key. Local Ollama comes last and is skipped on the hosted app, because its 1-second probe of `127.0.0.1:11434` gets no answer there. The app reads keys with `st.secrets` (or environment variables); it writes nothing to disk. One key is enough. Two or three keep the app going when one free tier hits its rate limit while several judges use it at once. Whatever document a judge uploads goes to the providers you gave keys for; see [RESPONSIBLE_AI.md](RESPONSIBLE_AI.md#privacy).

### Deploy, click by click

1. Make sure `main` on github.com/Dakshhhhh-ops/round-check has the latest code, including the `sample/` folder (`term_sheet.pdf`, `model.xlsx`, `deck.pdf`, `cap_table.csv`). The app loads the sample from there.
2. Go to **share.streamlit.io** and click **Continue with GitHub**. Sign in as Dakshhhhh-ops and authorize Streamlit if it asks. You have to do this part yourself.
3. In your workspace, click **Create app** (top right).
4. At "Do you already have an app?", click **Yup, I have an app**.
5. Fill in:
   - **Repository:** `Dakshhhhh-ops/round-check`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL:** pick a subdomain, e.g. `round-check` → `https://round-check.streamlit.app`
6. Click **Advanced settings**:
   - **Python version:** `3.12`
   - **Secrets:** paste the lines below with your real keys, and leave out any key you don't have:
     ```toml
     GROQ_API_KEY = "gsk_..."
     GEMINI_API_KEY = "AIza..."
     OPENROUTER_API_KEY = "sk-or-..."
     ```
     (The template is `.streamlit/secrets.toml.example`.)
   - Click **Save**.
7. Click **Deploy**. The first build takes a few minutes, because it installs `requirements.txt` (app dependencies only; pytest lives in `requirements-dev.txt`).
8. Smoke test in a private/incognito window, so you see what a judge sees:
   - The sidebar and the opening screen say which reading mode is on: "Free AI models (groq, gemini, ...) read the documents" when the secrets are set, or "No-LLM mode" when no key is set. With no key at all the app starts in No-LLM mode by itself, so it never waits on a provider that cannot answer.
   - Click **Try the sample company** (one click; it opens the guesses step). Values should appear with their sources on the Confirm terms step.
   - Click **Start over**, turn on **No-LLM mode (no AI)** in the sidebar and try the sample again. It should be instant and need no key.
   - **Local only (Ollama)** is greyed out on the hosted app: the app probes `127.0.0.1:11434` once a minute with a 1-second timeout, and there is no Ollama there.
9. Put the URL in the Devpost submission (`docs/DEVPOST.md`, "Live app") and in the README's "Try it" line, replacing the "link after deploy" placeholder.

**Changing keys later:** open your workspace → the app's **⋮** menu → **Settings** → **Secrets** → edit → **Save**. The app restarts with the new values. Don't redeploy just to rotate a key.

**Who can open it:** apps deployed from a public repo are public by default. To check, open **⋮** → **Settings** → **Sharing** and make sure it says anyone with the link can view.

### Keeping it awake through judging (19 Dec 2026 – 8 Jan 2027)

Community Cloud puts an app to sleep after **12 hours without traffic**. A sleeping app shows a **"Yes, get this app back up!"** button. Anyone can click it, including judges, and the app restarts, which takes up to a minute or so. Even so, an app that is already awake makes a better first impression. Use one of these, or both:

- **Manual:** open the app once a day during judging. Set a daily phone reminder from 18 Dec to 8 Jan.
- **Automatic:** add this GitHub Actions workflow as `.github/workflows/keep-awake.yml`. It opens the app in a real browser every 6 hours and clicks the wake button if it sees one. A plain `curl` may not count as traffic, because Streamlit's sessions run over a websocket. GitHub turns off scheduled workflows after 60 days with no repo activity, which is longer than the judging window.

  ```yaml
  name: keep-awake
  on:
    schedule: [{ cron: "0 */6 * * *" }]
    workflow_dispatch:
  jobs:
    wake:
      runs-on: ubuntu-latest
      steps:
        - run: pip install playwright && python -m playwright install --with-deps chromium
        - run: |
            python - <<'PY'
            from playwright.sync_api import sync_playwright
            URL = "https://round-check.streamlit.app"  # your real app URL
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page()
                pg.goto(URL, timeout=120_000)
                pg.wait_for_timeout(10_000)
                btn = pg.get_by_role("button", name="Yes, get this app back up!")
                if btn.count():
                    btn.click()
                    pg.wait_for_timeout(90_000)
                b.close()
            PY
  ```
  After you add it, run it once from **Actions → keep-awake → Run workflow** and check that it goes green.

On 18 Dec, open the app, load the sample once with keys and once in No-LLM mode, and check that each free key still works. Free tiers sometimes rotate models or limits.

### Install and cold start, checked 18 Dec 2026

- **Fresh venv:** `python -m venv` in an empty scratch folder, then `pip install -r requirements.txt`: installed cleanly, `pip check` found no broken requirements. It resolved streamlit 1.68.0, pandas 3.1.2, altair 6.4.0, pdfplumber 0.11.11, openpyxl 3.1.5, python-docx 1.2.0, fpdf2 2.9.0, requests 2.34.2. The full sample flow (`drive()` from `scripts/time_app_run.py`, AppTest, No-LLM) then ran to the Report step in that venv with no exception. Only Python 3.14.3 was available on the test laptop, not the 3.12 that Community Cloud defaults to.
- **Cold start:** from `streamlit run app.py` to the opening screen in a headless browser, 16.9 s on the first start of the fresh venv and 8.5 s on the second; one click on **Try the sample company** to the guesses step took 1.5 s and 1.4 s. Measured on the Windows laptop while it was busy with other work (a video render and OneDrive sync), with no key set, so the app started in No-LLM mode. Community Cloud adds its own wake-up time for a sleeping app (see below).

---

## 2. Keyless fallback (always available)

No judge ever needs a paid account:

- **Sample + No-LLM mode:** turn on **No-LLM mode (no AI)** in the sidebar (it is already on when the host has no key) and click **Try the sample company**. Extraction uses pattern matching only: no network calls, no key, instant. Every number still shows its source page, and all the maths, reconciliation and clause checks work.
- **Bring your own key:** sidebar → **Free AI keys (optional)** → paste a free Groq, Gemini or OpenRouter key. It stays in that browser session's memory and is never saved or logged. A key pasted there is used before the host's secrets.
- **Automatic fallback:** if the hosted keys are missing, rate-limited or rejected, the app moves on to the next provider. If none answers, it says so and keeps the regex (No-LLM) result, so the run still finishes.

The **Local only (Ollama)** toggle only works when someone runs the app on their own machine with Ollama installed (`ollama pull qwen3:4b`; another model via `ROUNDCHECK_OLLAMA_MODEL`). In that mode no hosted provider is called. On the hosted app there is no Ollama, so it falls back to the regex result and says so. That is expected.

---

## 3. Run it yourself (workflow export)

Python 3.11 or newer:

```bash
git clone https://github.com/Dakshhhhh-ops/round-check
cd round-check
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # app dependencies + pytest
python -m pytest -q          # offline, no key needed
streamlit run app.py         # http://localhost:8501
```

Optional keys: `cp .streamlit/secrets.toml.example .streamlit/secrets.toml` and fill it in, or export `GROQ_API_KEY` etc. as environment variables.

### Docker

```bash
docker build -t round-check .
docker run --rm -p 8501:7860 -e GROQ_API_KEY=gsk_... round-check   # -e flags are optional
# open http://localhost:8501
```

Keys are passed at run time with `-e` and are never baked into the image. `.dockerignore` keeps `.streamlit/secrets.toml` and `.env` out of the build. The image installs `requirements.txt` only, so it has no test dependencies, and no Ollama: in the container, extraction uses the hosted keys you pass, else regex.

### Hugging Face Spaces: not a free option any more

As of Dec 2026, the Hugging Face docs say Docker and Gradio Spaces "require a paid plan to create" (PRO). Only Static Spaces and ZeroGPU Gradio Spaces are free, and neither can run this Streamlit app. If you already have PRO, the Dockerfile works as a Docker Space without changes: create the Space with SDK **Docker**, add `sdk: docker` and `app_port: 7860` to the Space README's YAML header, push the repo, and add the keys under **Settings → Variables and secrets → New secret**. The app reads them from the environment. Free CPU Spaces also sleep when unused. For the free route, use Streamlit Community Cloud.
