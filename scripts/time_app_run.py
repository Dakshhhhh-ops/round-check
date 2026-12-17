"""Measure the Round Check app on the sample company in No-LLM mode. Machine and app numbers, not people.

  python scripts/time_app_run.py            # (1) API compute time per step, median of 5 runs
  python scripts/time_app_run.py --ui       # + (2) founder actions in the React UI, driven by Playwright in Edge
                                            #   (needs web/frontend/dist; starts its own backend on port 8603)

(1) drives the FastAPI app in-process (fastapi.testclient) through the minimal complete flow: load the sample,
    lock guesses, confirm every term, reveal, decide every conflict, acknowledge + decide every clause, open the report.
(2) clicks through the same flow in the built React app the way a founder would and counts what it had to do:
    clicks, fields typed (one per field, however long the text) and characters typed. Run twice: keeping the
    pre-filled example guesses, and typing three own guesses. Also saves the server's own "measured" block of
    each UI run (step timers and action counts), which here times a script, not a person.

Writes eval/results_app_run_<date>.json.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
AI_KEYS = ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY")
for k in AI_KEYS:  # No-LLM mode: the app starts in it when no key is set
    os.environ.pop(k, None)

REASONS = (f"Scripted reason number {n} for this item" for n in range(1, 10_000))
OWN_GUESSES = {"dilution_pts": "8", "payout_20m": "7500000", "runway_months": "18"}


def machine() -> dict:
    return {"platform": platform.platform(), "processor": platform.processor() or platform.machine(),
            "cpu_count": os.cpu_count(), "python": platform.python_version()}


# ---------------------------------------------------------------- (1) API compute time
def api_run() -> dict[str, float]:
    from fastapi.testclient import TestClient

    from web.backend.main import app
    c = TestClient(app)
    t: dict[str, float] = {}

    def timed(step, fn):
        t0 = time.perf_counter()
        out = fn()
        t[step] = t.get(step, 0.0) + time.perf_counter() - t0
        return out

    sid = c.post("/api/sessions").json()["session_id"]
    u = f"/api/sessions/{sid}"
    timed("files (parse the 5 sample files)", lambda: c.post(f"{u}/sample").raise_for_status())
    timed("guesses", lambda: (c.get(f"{u}/guesses"), c.post(f"{u}/guesses", json={
        "holder": "Founder A", "dilution_pts": 8, "payout_20m": 7.5e6, "runway_months": 18}).raise_for_status()))
    view = timed("terms (extract)", lambda: c.get(f"{u}/terms").json())
    body = {"documents": {d["doc"]: {
        "values": {t["key"]: {"value": t["value"], "not_in_document": t["value"] is None}
                   for g in d["groups"] for t in g["terms"]},
        "group_ticks": [g["name"] for g in d["groups"]],
        "own_ticks": [t["key"] for g in d["groups"] for t in g["terms"]
                      if not (t["safe_only"] and t["status"] == "not_found")]} for d in view["documents"]}}
    timed("terms (confirm)", lambda: c.post(f"{u}/terms/confirm", json=body).raise_for_status())
    timed("reveal (round maths, waterfall, drivers)", lambda: c.post(f"{u}/reveal").raise_for_status())
    items = timed("conflicts (read deck, reconcile)", lambda: c.get(f"{u}/conflicts").json()["items"])
    for it in items:
        timed("conflicts (decide)", lambda: c.post(f"{u}/conflicts/decide", json={
            "subject": it["subject"], "choice": "model_right", "reason": next(REASONS)}).raise_for_status())
    cl = timed("clauses (compare, cost lines)", lambda: c.get(f"{u}/clauses").json())
    timed("clauses (decide)", lambda: c.post(f"{u}/clauses/acknowledge").raise_for_status())
    for x in cl["differing"]:
        timed("clauses (decide)", lambda: c.post(f"{u}/clauses/decide", json={
            "subject": x["subject"], "choice": "negotiate", "reason": next(REASONS)}).raise_for_status())
    timed("report (summary, markdown, log)", lambda: (c.get(f"{u}/report").raise_for_status(),
                                                      c.get(f"{u}/report/log.json").raise_for_status()))
    return t


def api_timings(runs: int) -> dict:
    all_runs = [api_run() for _ in range(runs)]
    steps = list(all_runs[0])
    med = {s: round(statistics.median(r[s] for r in all_runs), 3) for s in steps}
    totals = [sum(r.values()) for r in all_runs]
    return {"runs": runs, "median_seconds_per_step": med, "median_total_seconds": round(statistics.median(totals), 3),
            "total_seconds_each_run": [round(x, 3) for x in totals],
            "note": "in-process FastAPI TestClient, No-LLM mode, sample company; the first run includes imports "
                    "and warm-up. App compute only: no network, no browser, no person."}


# ---------------------------------------------------------------- (2) React UI, Playwright
def free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def start_backend(port: int) -> subprocess.Popen:
    if not (ROOT / "web" / "frontend" / "dist" / "index.html").exists():
        sys.exit("web/frontend/dist is missing: run `cd web/frontend && npm ci && npm run build` first.")
    if not free(port):
        sys.exit(f"port {port} is busy")
    env = {k: v for k, v in os.environ.items() if k not in AI_KEYS}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.backend.main:app", "--port", str(port)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            return proc
        except OSError:
            time.sleep(0.2)
    proc.kill()
    sys.exit("backend did not start")


class Founder:
    """Counts what a founder has to do: each click, each field typed, and the characters typed."""

    def __init__(self, page):
        self.page, self.clicks, self.fields, self.chars = page, 0, 0, 0

    def click(self, locator):
        locator.click()
        self.clicks += 1

    def button(self, name: str, exact: bool = True):
        self.click(self.page.get_by_role("button", name=name, exact=exact).first)

    def type(self, locator, text: str):
        locator.fill(text)
        self.fields += 1
        self.chars += len(text)


def decide_all(f: Founder, choice_label: str):
    """Every open decision form on the page: pick an option, write a reason, record it. One at a time."""
    page = f.page
    while True:
        forms = page.locator("form:has(button:has-text('Record decision'))")
        n = forms.count()  # counted before the click: the form disappears once its decision is saved
        if not n:
            return
        form = forms.first
        f.click(form.get_by_label(choice_label, exact=True))
        f.type(form.locator("textarea"), next(REASONS))
        f.click(form.get_by_role("button", name="Record decision"))
        page.wait_for_function("n => document.querySelectorAll('form').length < n", arg=n, timeout=15_000)


def ui_run(port: int, keep_examples: bool) -> dict:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("dialog", lambda d: d.accept())
        t0 = time.perf_counter()
        page.goto(f"http://127.0.0.1:{port}/")
        f = Founder(page)
        f.button("Try the sample company")
        page.get_by_role("button", name="Lock my guesses").wait_for()
        if not keep_examples:
            for key, val in OWN_GUESSES.items():
                f.type(page.locator(f"#{key}"), val)
        f.button("Lock my guesses")
        f.button("Continue to confirm terms")
        page.get_by_role("button", name="Use these", exact=False).wait_for()
        while True:  # confirm each term against its quote; a term with no quote is marked "Not in the document"
            confirm = page.locator("article.term:not([data-done='true'])").get_by_role("button", name="Confirm", exact=True)
            missing = page.locator("article.term:not([data-done='true'])").get_by_role("button", name="Not in the document")
            if confirm.count():
                f.click(confirm.first)
            elif missing.count():
                f.click(missing.first)
            else:
                break
        f.button("Use these", exact=False)
        f.button("See the maths")
        f.button("Continue to conflicts")
        page.locator("form").first.wait_for()
        decide_all(f, "Model is right")
        f.button("Continue to clauses")
        f.button("I have read these standard clauses")
        decide_all(f, "Negotiate")
        f.button("Continue to the report")
        page.get_by_text("Download log.json").wait_for()
        seconds = time.perf_counter() - t0
        sid = page.evaluate("sessionStorage.getItem('roundcheck.sid')")
        browser.close()
    report = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/sessions/{sid}/report"))
    return {"keep_example_guesses": keep_examples, "clicks": f.clicks, "fields_typed": f.fields,
            "characters_typed": f.chars, "actions": f.clicks + f.fields, "script_seconds": round(seconds, 1),
            "server_measured": report["measured"]}


def ui_counts(port: int) -> dict:
    proc = start_backend(port)
    try:
        runs = [ui_run(port, keep) for keep in (True, False)]
    finally:
        proc.terminate()
    return {"browser": "Microsoft Edge via Playwright (chromium channel msedge)", "runs": runs,
            "note": "actions = clicks + fields typed (a field counts once however many characters go in). The "
                    "script picks the same option for every item and writes a 41-character reason; a founder "
                    "reads, thinks and types more. Opening the 2-minute demo and the what-if panel are optional "
                    "and not counted. server_measured times this script, not a person."}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--ui", action="store_true")
    ap.add_argument("--port", type=int, default=8603)
    ap.add_argument("--out")
    a = ap.parse_args()
    out = {"date": date.today().isoformat(), "machine": machine(), "mode": "no_llm", "company": "sample (synthetic)",
           "api": api_timings(a.runs)}
    if a.ui:
        out["ui"] = ui_counts(a.port)
    path = Path(a.out or ROOT / "eval" / f"results_app_run_{out['date']}.json")
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    print("wrote", path)
