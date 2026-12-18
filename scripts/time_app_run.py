"""Measure the Round Check app on the sample company in No-LLM mode. Machine and app numbers, not people.

  python scripts/time_app_run.py            # (1) API compute time per step, median of 5 runs
  python scripts/time_app_run.py --ui       # + (2) founder actions in the React UI, driven by Playwright in Edge
                                            #   (needs web/frontend/dist; starts its own backend on port 8603)

(1) drives the FastAPI app in-process (fastapi.testclient) through the minimal complete flow: load the sample,
    lock guesses, confirm the terms, reveal, open the report, then decide every open point.
(2) clicks through the same flow in the built React app the way a founder would and counts what it had to do:
    actions up to the report, then up to a decision on every open point. Run twice: keeping the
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

CHOICE = {"conflict": "model_right", "clause": "negotiate"}  # one click each, no reason needed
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
        "document_tick": True,
        "own_ticks": [t["key"] for g in d["groups"] for t in g["terms"]
                      if t["moves_numbers"] and not t["document_tick_ok"]]} for d in view["documents"]}}
    timed("terms (confirm)", lambda: c.post(f"{u}/terms/confirm", json=body).raise_for_status())
    timed("reveal (round maths, waterfall, drivers)", lambda: c.post(f"{u}/reveal").raise_for_status())
    points = timed("report (read deck, reconcile, clause costs, markdown)",
                   lambda: c.get(f"{u}/report").json()["open_points"])
    for p in points:
        timed("open points (decide)", lambda: c.post(f"{u}/{p['kind']}s/decide", json={
            "subject": p["subject"], "choice": CHOICE[p["kind"]]}).raise_for_status())
    timed("log.json", lambda: c.get(f"{u}/report/log.json").raise_for_status())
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

    def type(self, locator, text: str):
        locator.fill(text)
        self.fields += 1
        self.chars += len(text)


def ui_run(port: int, keep_examples: bool) -> dict:
    """The frontend marks the minimum path: data-flow="tick" (required, not done), "next" (the way forward), "choice"
    (an open point with no decision) and data-page="report"."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("dialog", lambda d: d.accept())
        t0 = time.perf_counter()
        page.goto(f"http://127.0.0.1:{port}/")
        f = Founder(page)
        tick, nxt, report = (page.locator(x) for x in ("[data-flow=tick]", "[data-flow=next]:enabled", "[data-page=report]"))
        typed = keep_examples
        for _ in range(60):  # far above the target: a loop here is a UI bug, not a slow founder
            tick.or_(nxt).or_(report).first.wait_for()
            if report.count():
                break
            if not typed and page.locator("#dilution_pts").count():
                for key, val in OWN_GUESSES.items():
                    f.type(page.locator(f"#{key}"), val)
                typed = True
            f.click(tick.first if tick.count() else nxt.first)
            page.wait_for_timeout(400)  # let the click settle before reading the page again
        else:
            sys.exit("the report was not reached in 60 clicks")
        to_report, seconds = f.clicks + f.fields, time.perf_counter() - t0
        choice = page.locator(", ".join(f"[data-flow=choice][data-value={v}]" for v in CHOICE.values()))
        choice.first.wait_for()
        open_at_report = choice.count()
        for left in range(open_at_report, 0, -1):
            f.click(choice.first)
            page.wait_for_function("([sel, n]) => document.querySelectorAll(sel).length < n",
                                   arg=[", ".join(f"[data-flow=choice][data-value={v}]" for v in CHOICE.values()), left])
        sid = page.evaluate("sessionStorage.getItem('roundcheck.sid')")
        browser.close()
    report = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/sessions/{sid}/report"))
    return {"keep_example_guesses": keep_examples, "actions_to_report": to_report,
            "open_points_at_report": open_at_report, "actions_all_decided": f.clicks + f.fields, "clicks": f.clicks,
            "fields_typed": f.fields, "characters_typed": f.chars, "script_seconds_to_report": round(seconds, 1),
            "server_measured": report["measured"]}


def ui_counts(port: int) -> dict:
    proc = start_backend(port)
    try:
        runs = [ui_run(port, keep) for keep in (True, False)]
    finally:
        proc.terminate()
    return {"browser": "Microsoft Edge via Playwright (chromium channel msedge)", "runs": runs,
            "note": "actions = clicks + fields typed (a field counts once however many characters go in). The "
                    "script picks the same one-click option for every open point; a founder reads, thinks and may "
                    "write reasons. Opening How it works and the what-if panel is optional "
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
