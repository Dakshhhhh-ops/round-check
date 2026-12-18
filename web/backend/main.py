"""Round Check API (FastAPI). Run from the repo root: uvicorn web.backend.main:app --port 8000

Serves /api/* (contract: web/API.md) and, when web/frontend/dist exists, the built React app at / with SPA fallback.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # roundcheck/ lives at the repo root

from fastapi import FastAPI, File, Request, UploadFile  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response  # noqa: E402
from starlette.formparsers import MultiPartParser  # noqa: E402

from web.backend import saved  # noqa: E402
from web.backend import schemas as M  # noqa: E402
from web.backend.flow import CAP_TEMPLATE, MAX_MB, ApiError, Store  # noqa: E402

VERSION = "1.0.0"
DIST = ROOT / "web" / "frontend" / "dist"

app = FastAPI(title="Round Check API", version=VERSION)
store = app.state.store = Store()


# ---------------------------------------------------------------- errors: always {error: {code, message, next_step}}
@app.exception_handler(ApiError)
async def _api_error(_: Request, e: ApiError):
    return JSONResponse(e.body(), status_code=e.status)


@app.exception_handler(RequestValidationError)
async def _validation(_: Request, e: RequestValidationError):
    first = e.errors()[0] if e.errors() else {}
    where = ".".join(str(x) for x in first.get("loc", ())[1:]) or "request"
    return JSONResponse(ApiError(422, "validation", f"{where}: {first.get('msg', 'invalid value')}.",
                                 "Check the value and try again.", errors=[
                                     {"loc": list(x.get("loc", ())), "msg": x.get("msg")} for x in e.errors()]).body(),
                        status_code=422)


@app.exception_handler(Exception)
async def _internal(_: Request, e: Exception):  # never show a traceback to the founder; the server log keeps it
    logging.exception("Round Check request failed")
    return JSONResponse(ApiError(500, "internal", f"Something went wrong on this step ({type(e).__name__}). Your "
                                 "guesses and decisions are kept.", "Try again, switch on No-LLM mode, or start over "
                                 "with the sample.").body(), status_code=500)


def run(sid: str, fn):
    s = store.get(sid)
    with s.lock:  # one request at a time per session: the wizard state is not safe to mutate concurrently
        return fn(s)


# ---------------------------------------------------------------- health, session, settings
@app.get("/api/health", response_model=M.HealthResponse)
def health():
    return {"status": "ok", "version": VERSION}


@app.post("/api/sessions", response_model=M.SessionSnapshot, status_code=201)
def create_session():
    return store.create().snapshot()


@app.get("/api/sessions/{sid}", response_model=M.SessionSnapshot)
def get_session(sid: str):
    return run(sid, lambda s: s.snapshot())


@app.delete("/api/sessions/{sid}", status_code=204)
def delete_session(sid: str):
    store.drop(sid)
    return Response(status_code=204)


@app.put("/api/sessions/{sid}/settings", response_model=M.Settings)
def put_settings(sid: str, body: M.SettingsUpdate):
    return run(sid, lambda s: s.update_settings(body.mode, body.keys.model_dump() if body.keys else None))


@app.get("/api/cap-template.csv")
def cap_template():
    return PlainTextResponse(CAP_TEMPLATE, media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="cap_table_template.csv"'})


# ---------------------------------------------------------------- step 0: files
@app.post("/api/sessions/{sid}/sample", response_model=M.FilesSummary)
def load_sample(sid: str):
    return run(sid, lambda s: s.load_sample())


# Starlette moves uploads over 1 MB to a temporary file: keep every file we accept in memory instead
MultiPartParser.spool_max_size = MAX_MB * 1024 * 1024


async def _read(f: UploadFile | None):
    if f is None or not f.filename:
        return None
    data = await f.read(MAX_MB * 1024 * 1024 + 1)  # one byte over the limit is enough to refuse it
    return f.filename, data


@app.post("/api/sessions/{sid}/files", response_model=M.FilesSummary)
async def upload(sid: str, term: UploadFile | None = File(None), model: UploadFile | None = File(None),
                 cap: UploadFile | None = File(None), safe: UploadFile | None = File(None),
                 deck: UploadFile | None = File(None)):
    files = {"term": await _read(term), "safe": await _read(safe), "model": await _read(model),
             "deck": await _read(deck), "cap": await _read(cap)}
    return await run_in_threadpool(run, sid, lambda s: s.read_docs(files, "your files"))  # parsing blocks


# ---------------------------------------------------------------- save and finish later
@app.get("/api/sessions/{sid}/save")
def save_session(sid: str):
    return Response(run(sid, saved.save), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="round-check-saved.json"'})


@app.post("/api/sessions/{sid}/resume", response_model=M.SessionSnapshot)
async def resume_session(sid: str, file: UploadFile = File()):
    data = (await _read(file) or ("", b""))[1]
    return await run_in_threadpool(run, sid, lambda s: saved.resume(s, data))  # parsing and the maths block


# ---------------------------------------------------------------- step 1-3
@app.get("/api/sessions/{sid}/guesses", response_model=M.GuessesView)
def get_guesses(sid: str):
    return run(sid, lambda s: s.guesses_view())


@app.post("/api/sessions/{sid}/guesses", response_model=M.LockedGuesses, status_code=201)
def lock_guesses(sid: str, body: M.GuessesLock):
    return run(sid, lambda s: s.lock_guesses(body.holder, body.dilution_pts, body.payout_20m, body.runway_months,
                                           body.would_sign))


@app.get("/api/sessions/{sid}/terms", response_model=M.TermsView | M.Reading)
def get_terms(sid: str):
    return run(sid, lambda s: s.terms_view())


@app.get("/api/sessions/{sid}/documents/{doc}/pages/{number}", response_model=M.DocumentPage)
def document_page(sid: str, doc: Literal["term", "safe", "deck"], number: int):
    return run(sid, lambda s: s.page(doc, number))  # the quote is matched in the browser, so no document text is in a URL


@app.post("/api/sessions/{sid}/read-without-ai", status_code=204)
def read_without_ai(sid: str, body: M.ReadWithoutAi):
    run(sid, lambda s: s.read_without_ai(body.what))
    return Response(status_code=204)


@app.post("/api/sessions/{sid}/terms/confirm", response_model=M.TermsView)
def confirm_terms(sid: str, body: M.TermsConfirm):
    return run(sid, lambda s: s.confirm_terms({k: v.model_dump() for k, v in body.documents.items()}))


@app.post("/api/sessions/{sid}/terms/reopen", response_model=M.TermsView)
def reopen_terms(sid: str):
    return run(sid, lambda s: s.reopen_terms())


@app.post("/api/sessions/{sid}/reveal", response_model=M.RevealResponse)
def reveal(sid: str, body: M.RevealRequest | None = None):
    body = body or M.RevealRequest()
    return run(sid, lambda s: s.reveal(body.safe_caps, body.cash, body.monthly_burn,
                                       {"cash": body.cash_cell, "monthly_burn": body.monthly_burn_cell}))


# ---------------------------------------------------------------- step 4-5
@app.get("/api/sessions/{sid}/conflicts", response_model=M.ConflictsView)
def get_conflicts(sid: str):
    return run(sid, lambda s: s.conflicts_view())


@app.post("/api/sessions/{sid}/conflicts/decide", response_model=M.Decision, status_code=201)
def decide_conflict(sid: str, body: M.ConflictDecide):
    return run(sid, lambda s: s.decide_conflict(body.subject, body.choice, body.reason, body.model_cell_to_fix))


@app.get("/api/sessions/{sid}/clauses", response_model=M.ClausesView)
def get_clauses(sid: str):
    return run(sid, lambda s: s.clauses_view())


@app.post("/api/sessions/{sid}/clauses/decide", response_model=M.Decision, status_code=201)
def decide_clause(sid: str, body: M.ClauseDecide):
    return run(sid, lambda s: s.decide_clause(body.subject, body.choice, body.reason))


# ---------------------------------------------------------------- step 6a: what-if
@app.get("/api/sessions/{sid}/whatif", response_model=M.WhatIfState)
def get_whatif(sid: str):
    return run(sid, lambda s: s.whatif_view())


@app.post("/api/sessions/{sid}/whatif/plan", response_model=M.WhatIfPlan | M.Reading)
def whatif_plan(sid: str, body: M.WhatIfAsk):
    return run(sid, lambda s: s.whatif_plan(body.question))


@app.post("/api/sessions/{sid}/whatif/run", response_model=M.WhatIfResults | M.Reading)
def whatif_run(sid: str, body: M.WhatIfRun):
    return run(sid, lambda s: s.whatif_run(body.plan_id, body.confirmed))


@app.post("/api/sessions/{sid}/whatif/decide", response_model=M.Decision, status_code=201)
def whatif_decide(sid: str, body: M.WhatIfDecide):
    return run(sid, lambda s: s.whatif_decide(body.subject, body.choice, body.reason))


@app.get("/api/sessions/{sid}/whatif/sensitivity", response_model=M.SensitivityView)
def sensitivity(sid: str):
    return run(sid, lambda s: s.sensitivity())


# ---------------------------------------------------------------- step 6: report
@app.get("/api/sessions/{sid}/report", response_model=M.ReportView | M.Reading)
def report(sid: str):
    return run(sid, lambda s: s.report())


@app.post("/api/sessions/{sid}/sign", response_model=M.SignAnswer, status_code=201)
def sign(sid: str, body: M.SignIn):
    return run(sid, lambda s: s.set_sign(body.answer))


@app.post("/api/sessions/{sid}/feedback", response_model=M.Feedback, status_code=201)
def feedback(sid: str, body: M.FeedbackIn):
    return run(sid, lambda s: s.set_feedback(body.model_dump()))


@app.get("/api/sessions/{sid}/report/negotiate.md")
def negotiate_md(sid: str):
    return PlainTextResponse(run(sid, lambda s: s.negotiate_md()), media_type="text/markdown",
                             headers={"Content-Disposition": 'attachment; filename="round-check-negotiate-list.md"'})


@app.get("/api/sessions/{sid}/report/log.json")
def log_json(sid: str):
    return Response(run(sid, lambda s: s.log_json()), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="round-check-decision-log.json"'})


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
def api_404(path: str):
    raise ApiError(404, "not_found", f"There is no API endpoint /api/{path}.", "Check web/API.md.")


# ---------------------------------------------------------------- the React app (built by the Dockerfile)
if DIST.is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = (DIST / path).resolve()
        if path and f.is_file() and DIST.resolve() in f.parents:  # no path traversal out of dist
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
