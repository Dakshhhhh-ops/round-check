Contract: `web/API.md`; models: `schemas.py`; routes: `main.py`; the wizard and its server-side checkpoints: `flow.py`.
Run from the repo root: `pip install -r requirements.txt` then `uvicorn web.backend.main:app --reload --port 8601` (tests: `pytest tests/test_api.py`).
Production: `docker build -t round-check . && docker run -p 7860:7860 round-check` builds the React app and serves it at `/` with `/api/*`.
