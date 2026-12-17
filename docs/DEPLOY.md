# Deploying Round Check

Round Check is one Docker image: a React frontend (`web/frontend`, built with Vite) served by a FastAPI backend (`web/backend`), which calls the Python modules in `roundcheck/`. One container, one URL: the app at `/`, the API at `/api/*` (contract in [web/API.md](../web/API.md)). The root `Dockerfile` builds both and listens on `$PORT`, default `7860`.

Judges need to test it at no cost, and it works with no API key at all: the sample company runs in No-LLM mode (pattern matching), and anyone can paste their own free key in the app's settings panel.

Never commit a real key. Keys go only into the hosting site's secrets box, or into `-e` flags at `docker run`.

Hosting docs checked on 18 Dec 2026. Plans change, so look again before you deploy.

---

## Read this first: what is free

- **Hugging Face Docker Space: needs a paid plan to create.** The Hugging Face Spaces overview says, as of 18 Dec 2026: "Static Spaces are free for everyone. Gradio and Docker Spaces run on compute and require a paid plan to create: PRO for personal accounts". The CPU Basic hardware itself has no hourly cost, but you need PRO to create the Space. Section 1 has the steps for anyone who already has PRO.
- **Render free web service: the free Docker route.** Render can build a web service from the `Dockerfile` in a repo (multi-stage builds included). Its free plan docs say: free instances spin down after 15 minutes without traffic and take about a minute to start again; there are 750 free instance hours per workspace per month; the free plan is 0.1 CPU and 512 MB RAM. The docs do not say outright that the Free instance type can use a Dockerfile, so confirm that when you create the service. Steps are in section 2.
- **Streamlit Community Cloud: free, but runs the old Streamlit UI** (`app.py`), not the React app. Section 4 keeps it as a fallback.

---

## 1. Hugging Face Space (SDK: Docker), if you have PRO

A Space is its own git repo on huggingface.co. Its `README.md` must start with a YAML header that tells Hugging Face to build the Dockerfile. That header would show as stray text at the top of the GitHub README, so do not add it there. The Space gets the project files plus its own README: the ready-to-copy header is in [web/space/README.md](../web/space/README.md):

```yaml
---
title: Round Check
emoji: 📑
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: mit
---
```

Steps:

1. On huggingface.co: **New Space** → name `round-check` → SDK **Docker** → template **Blank** → hardware **CPU basic** → visibility **Public** → **Create Space**.
2. Push the project to the Space repo. From a clean clone of this GitHub repo:
   ```bash
   git clone https://huggingface.co/spaces/<your-hf-user>/round-check hf-space
   # copy everything except .git into hf-space/, then replace its README with the Space one:
   cp web/space/README.md hf-space/README.md
   cd hf-space && git add -A && git commit -m "Round Check" && git push
   ```
   Do not copy `web/frontend/node_modules` or `web/frontend/dist`: the Dockerfile's node stage runs `npm ci` and `npm run build` itself (`.dockerignore` already leaves them out of the image). Every push rebuilds the Space.
3. Keys (optional): the Space's **Settings → Variables and secrets → New secret**. Add `GROQ_API_KEY`, and optionally `OPENROUTER_API_KEY` and `GEMINI_API_KEY`. Use **secrets**, not variables: variables are public and are copied into duplicated Spaces. The backend reads secrets as environment variables. It never returns key values: the API only reports which providers have a key (`keys_present`).
4. Wait for the build log to say **Running**. The first build takes a few minutes (npm install and build, then pip install).
5. Check it (next section).

## 2. Render free web service (free Docker route)

1. render.com → **New → Web Service** → connect the GitHub repo `Dakshhhhh-ops/round-check` → branch `main`.
2. **Language / runtime:** Docker (Render finds the root `Dockerfile`). **Instance type:** Free.
3. **Environment:** add `GROQ_API_KEY` (optionally `OPENROUTER_API_KEY`, `GEMINI_API_KEY`). Do not set `ROUNDCHECK_CACHE`. Render sets `PORT` itself and the image's command listens on `${PORT:-7860}`, so no port setting is needed.
4. **Health check path:** `/api/health`.
5. **Create Web Service**, wait for the deploy to go live, then check it (next section).

## 3. Check a deployment

Use a private/incognito window, so you see what a judge sees. Replace `$URL` with the app's address.

```bash
curl -s $URL/api/health                       # {"status":"ok","version":"1.0.0"}
SID=$(curl -s -X POST $URL/api/sessions | python -c "import sys,json;print(json.load(sys.stdin)['session_id'])")
curl -s -X POST $URL/api/sessions/$SID/sample   # term_pages 3, safe_pages 1, model_metrics 6, deck_pages 8, cap_holders 4
```

Then in the browser:

- The settings panel says which reading mode is on: free AI models when a key is set, No-LLM mode when not. With no key the app starts in No-LLM mode by itself.
- **How it works** (header button) opens the 2-minute in-app demo.
- **Try the sample company** → lock guesses → confirm terms → reveal → conflicts → clauses → report. With no key every step is instant.
- **Local only (Ollama)** is unavailable on a host: the backend probes `127.0.0.1:11434` with a 1-second timeout and refuses the mode when nothing answers (`422 mode_unavailable`).

Put the URL in `docs/DEVPOST.md` ("Live app") and in the README's "Try it" line.

**Cold start.** Free hosts put an idle app to sleep: Hugging Face free hardware sleeps after a period without use, and Render's free instances after 15 minutes. The first visitor then waits while it starts (Render says about a minute). Open the app yourself before a demo, and once a day during judging (19 Dec 2026 – 8 Jan 2027).

**One worker, sessions in memory.** Each founder's progress lives in the server's memory (`web/backend/flow.py`, `Store`). Nothing is written to disk. That means:

- Run **one** uvicorn worker (the image does). With more workers, a request can land on a worker that does not know the session.
- A restart, redeploy or sleep drops every session. The founder sees "This session has expired or does not exist" and starts again with the sample or their files.
- At most 200 sessions are kept, and a session idle for 2 hours is dropped.

This is a deliberate demo shortcut (marked `shortcut:` in the code); move sessions to a shared store before running more than one worker.

## 4. Fallback: Streamlit Community Cloud with `app.py`

The original Streamlit UI still works and uses the same `roundcheck/` modules. Use it if the Docker host is down. It is a fallback: the React app is the main product.

1. share.streamlit.io → **Continue with GitHub** → **Create app** → **Yup, I have an app**.
2. Repository `Dakshhhhh-ops/round-check`, branch `main`, main file path `app.py`, Python `3.12`.
3. **Advanced settings → Secrets:** `GROQ_API_KEY = "gsk_..."` (optionally `GEMINI_API_KEY`, `OPENROUTER_API_KEY`; template in `.streamlit/secrets.toml.example`).
4. **Deploy**, then run the sample once with and once without keys.

Community Cloud sleeps an app after 12 hours without traffic and shows a wake-up button that anyone can click. The legacy image for any Docker host is `Dockerfile.streamlit` (`docker build -f Dockerfile.streamlit -t round-check-streamlit .`).

Checked on 18 Dec 2026 for `app.py`: a fresh venv installed `requirements.txt` cleanly. From `streamlit run app.py` to the opening screen took 16.9 s on the first start and 8.5 s on the second, measured on a busy Windows laptop with no key.

---

## Run it yourself

Python 3.11 or newer, Node 20 or newer:

```bash
git clone https://github.com/Dakshhhhh-ops/round-check
cd round-check
pip install -r requirements-dev.txt                 # app + pytest + httpx
cd web/frontend && npm ci && npm run build && cd ../..
uvicorn web.backend.main:app --port 8601            # http://localhost:8601
```

Docker:

```bash
docker build -t round-check .
docker run --rm -p 8601:7860 -e GROQ_API_KEY=gsk_... round-check   # -e flags are optional
# open http://localhost:8601
```

Keys are passed at run time and are never baked into the image. `.dockerignore` keeps `.env`, `.streamlit/secrets.toml`, `node_modules` and `dist` out of the build context. The image has no Ollama: in the container, extraction uses the keys you pass, else pattern matching.
