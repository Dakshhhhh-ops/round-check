"""Record the Round Check sample flow (No-LLM mode) as a crisp 1920x1080 screen capture for the demo film.

    python video/capture.py            # starts streamlit on :8601 if nothing answers there, stops it after
    python video/capture.py --headed   # watch it run

Output (video/raw/):
    roundcheck_take.mp4   30 fps CFR H.264, 1920x1080 (1280x720 CSS layout at device scale 1.5, so text is large)
    roundcheck_take.events.json   [{t, beat}] seconds from the first frame, for syncing narration and zooms

Deterministic founder guesses: dilution 8 pts, payout at a EUR 20M exit EUR 7.5M, runway 18 months.
Needs: pip install playwright && python -m playwright install chromium; ffmpeg on PATH.
CHROME_PATH=<chrome.exe> uses another Chromium build if the bundled one is missing.

Fragile selectors (Streamlit internals, re-check after a Streamlit upgrade or UI change):
    decision card: xpath ancestor of the "Your decision" label that contains the "Save this decision" button
      (Streamlit 1.57 has no stVerticalBlockBorderWrapper test id any more, so cards are found from their labels)
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stStatusWidget"]  hidden for a clean frame
    [data-testid="stStatusWidget"] textContent "Running"  used to wait for each rerun to finish
    Start the server with --server.fileWatcherType none (capture.py does): edits to app.py mid-take otherwise
      raise a "Source file changed" prompt
    guess inputs: input[aria-label*=<label substring>] (get_by_label resolves to 2 elements: the input and its help icon)
    reason box: textarea[aria-label^="Your reason"]
    other widget labels matched by visible text: "No-LLM mode (regex only)", "I checked this value",
    "Not in this document", "Your reason (at least 10 characters)", "I read these and they match the standard", the three guess labels (substring),
    the radio option labels from roundcheck/session.py CHOICES, buttons "Next", "Lock my guesses",
    "Confirm all reviewed terms", "Save this decision", "Load the sample company".
"""
from __future__ import annotations

import argparse
import os
import base64
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Error as PWError, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "video" / "raw"
PORT = int(os.environ.get("CAPTURE_PORT", 8601))  # pick a free port if another agent/app is on 8601
URL = f"http://localhost:{PORT}"

GUESSES = [("how many percentage points", "8"), ("Payout to you if the company is sold", "7500000"),
           ("Runway after the round, in months", "18")]
# Founder's decisions, keyed by a word in the card header. Reasons are the founder's words, not advice.
CONFLICT_CALLS = {
    "ARR": ("Model is right", "MRR 38k x 12 is 456k. The deck rounded ARR up; fix slide 4."),
    "Headcount": ("Model is right", "We are 11 today. The deck counted three open roles as hires."),
    "Cash": ("Model is right", "Bank statement says 1.1M. Slide 7 is from last quarter."),
    "Raise amount": ("Model is right", "The term sheet is for 2.0M. Slide 8 still shows the old 2.5M target."),
    "Runway": ("Both need fixing", "Deck says 18 months, maths says 31. Recheck burn after hiring, then align both."),
}
CLAUSE_CALLS = {
    "Liquidation preference": ("Accept", "1x non-participating part matches the public standard."),
    "Participation": ("Negotiate", "Participation up to 3x takes a large share at a 20M exit. Raise it on the call."),
    "Anti-dilution": ("Accept", "Broad-based weighted average matches the standard."),
    "Option pool": ("Negotiate", "The pool top-up sits inside the pre-money, so it comes out of our share."),
    "Pro rata": ("Accept", "Pro rata for the lead is normal at seed."),
    "Board": ("Ask a lawyer", "Check how ties are broken with 1 investor and 2 founder seats."),
    "vesting": ("Ask a lawyer", "Ask whether vesting restarts or credits time already served."),
    "MFN": ("Ask a lawyer", "Ask what an MFN on the old SAFE means once the priced round closes."),
    "Valuation cap": ("Ask a lawyer", "Check how the cap and discount on the old SAFE convert in this round."),
}

CURSOR = """(() => {
  if (window.__cursor) return;
  const mk = () => {
    const c = document.createElement('div');
    c.innerHTML = '<svg width="34" height="34" viewBox="0 0 28 28"><path d="M4 2 L4 22 L9.5 17 L13 25 L16.5 23.5 L13 15.8 L20.5 15.8 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none',
      transform:'translate(-200px,-200px)', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.35))'});
    document.documentElement.appendChild(c);
    window.__cursor = {
      move(x, y, ms) { c.style.transition = 'transform ' + ms + 'ms cubic-bezier(.22,.9,.24,1)';
                       c.style.transform = 'translate(' + (x - 4) + 'px,' + (y - 2) + 'px)'; },
      click(x, y) {
        const r = document.createElement('div');
        Object.assign(r.style, {position:'fixed', left:(x-16)+'px', top:(y-16)+'px', width:'32px', height:'32px',
          borderRadius:'50%', border:'3px solid #2F5D8A', zIndex:2147483646, pointerEvents:'none',
          transform:'scale(.3)', opacity:'1', transition:'transform 450ms cubic-bezier(.2,.8,.2,1), opacity 450ms'});
        document.documentElement.appendChild(r);
        requestAnimationFrame(() => { r.style.transform = 'scale(1.4)'; r.style.opacity = '0'; });
        setTimeout(() => r.remove(), 600);
      }
    };
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
})();"""
CLEAN_CSS = ('[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],'
             '[data-testid="stStatusWidget"]{display:none!important}')


def server_up() -> bool:
    try:
        return urllib.request.urlopen(URL + "/_stcore/health", timeout=2).status == 200
    except OSError:
        return False


def start_server():
    if server_up():
        return None
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(PORT),
                             "--server.headless", "true",
                             "--server.fileWatcherType", "none"], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(180):  # a loaded machine can take minutes to boot streamlit
        if server_up():
            return proc
        time.sleep(1)
    proc.kill()
    sys.exit(f"streamlit did not answer on {URL} within 180 s")


def run(page, mark):
    def settle(ms=600):
        page.wait_for_timeout(250)  # let the rerun start
        # "Running..." only; a "Source file changed" prompt also lives in this widget and never goes away
        page.wait_for_function("!(document.querySelector('[data-testid=\"stStatusWidget\"]')?.textContent || '')"
                               ".includes('Running')", timeout=120000)
        page.wait_for_timeout(ms)

    def glide(loc, ms=650):
        loc.scroll_into_view_if_needed()
        b = loc.bounding_box()
        if b is None:
            raise PWError("element is not attached to the DOM")
        x, y = b["x"] + min(b["width"] / 2, 60), b["y"] + b["height"] / 2
        page.evaluate("([x,y,ms]) => window.__cursor && window.__cursor.move(x,y,ms)", [x, y, ms])
        page.wait_for_timeout(ms + 100)
        return x, y

    def click(loc, hold=600):
        for attempt in range(4):  # Streamlit swaps elements on rerun; a locator can go stale between glide and click
            try:
                x, y = glide(loc)
                page.evaluate("([x,y]) => window.__cursor && window.__cursor.click(x,y)", [x, y])
                loc.click()
                break
            except PWError as e:
                if attempt == 3 or "attached" not in str(e):
                    raise
                settle(800)
        settle(hold)

    def type_into(loc, text, delay=70):
        click(loc, 150)
        loc.fill("")  # a rerun can keep the previous card's text in a reused box
        loc.press_sequentially(text, delay=delay)
        loc.press("Tab")  # blur commits; Enter would submit the guesses form early
        page.wait_for_timeout(300)

    def scroll(px, steps=12, pause=90):
        page.mouse.move(700, 400)
        for _ in range(steps):
            page.mouse.wheel(0, px / steps)
            page.wait_for_timeout(pause)

    def nxt():
        click(page.get_by_role("button", name="Next", exact=True), 900)

    def card():  # the decision card = nearest ancestor of the "Your decision" radio that also holds the Save button
        return page.get_by_text("Your decision", exact=True).locator(
            "xpath=ancestor::div[.//button[contains(., 'Save this decision')]][1]")

    def decide(calls: dict, default: tuple, beat: str):
        mark(beat)
        for _ in range(40):
            settle(300)
            c = card()
            if not c.count():  # check the card first: a stale "All decided." from the last step can linger mid-rerun
                if page.get_by_text("All decided.").count():
                    break
                c.wait_for()
            try:
                head = c.inner_text(timeout=5000).split("\n", 1)[0]
            except PWError:
                if page.get_by_text("All decided.").count():
                    break  # the last save's rerun removed the card we were holding
                raise
            choice, reason = next((v for k, v in calls.items() if k.lower() in head.lower()), default)
            opt = c.get_by_text(choice, exact=True)
            if not opt.count() and page.get_by_text("All decided.").count():
                break  # stale card from before the last save's rerun
            c.evaluate("e => e.scrollIntoView({block: 'start', behavior: 'smooth'})")  # show the card header first
            page.wait_for_timeout(2200)  # let the viewer read both sides
            click(opt, 300)
            type_into(c.locator('textarea[aria-label^="Your reason"]').first, reason, delay=25)
            click(c.get_by_role("button", name="Save this decision"), 900)
            print("decided", head.encode("ascii", "replace").decode(), "->", choice)
        page.wait_for_timeout(1200)

    page.goto(URL)
    page.get_by_text("How do you want to start?").wait_for(timeout=60000)
    page.add_style_tag(content=CLEAN_CSS)
    mark("files")
    page.wait_for_timeout(1500)
    click(page.get_by_text("No-LLM mode (regex only)", exact=True), 800)
    click(page.get_by_role("button", name="Load the sample company"), 1200)
    page.get_by_text("Files read").wait_for()
    page.wait_for_timeout(1500)
    nxt()

    mark("guesses")
    page.get_by_text("Lock my guesses").wait_for()
    page.wait_for_timeout(2000)
    for label, value in GUESSES:
        type_into(page.locator(f'input[aria-label*="{label}"]').first, value)  # get_by_label also hits the help icon
        page.wait_for_timeout(500)
    click(page.get_by_role("button", name="Lock my guesses"), 900)
    page.get_by_text("Guesses locked").wait_for()
    mark("guesses_locked")
    page.wait_for_timeout(2500)
    nxt()

    mark("terms")
    page.get_by_text("I checked this value", exact=True).first.wait_for(timeout=120000)
    page.wait_for_timeout(1500)
    # .or_() yields both checkbox kinds in page order, so each card's boxes are ticked top to bottom
    boxes = page.get_by_text("Not in this document", exact=True).or_(page.get_by_text("I checked this value", exact=True))
    for i in range(boxes.count()):
        page.wait_for_timeout(900 if i < 3 else 200)  # first cards slow enough to read quote vs value
        click(boxes.nth(i), 250)
    page.wait_for_timeout(800)
    click(page.get_by_role("button", name="Confirm all reviewed terms"), 1000)
    page.get_by_text("Terms confirmed").wait_for()
    page.wait_for_timeout(1200)
    nxt()

    mark("reveal")
    page.get_by_text("Your guess:").first.wait_for(timeout=60000)
    page.wait_for_timeout(5000)  # the gap: hold on guess vs maths
    mark("ownership")
    scroll(450)
    page.wait_for_timeout(2500)
    mark("payouts")
    scroll(550)
    page.wait_for_timeout(3500)
    mark("runway")
    scroll(450)
    page.wait_for_timeout(2500)
    click(page.get_by_text("How this was calculated"), 400)
    scroll(400)
    page.wait_for_timeout(3000)
    nxt()

    page.get_by_text("Deck vs model").first.wait_for(timeout=120000)
    page.wait_for_timeout(1200)
    decide(CONFLICT_CALLS, ("Model is right", "Checked against the source file."), "conflicts")
    nxt()

    page.get_by_text("Clauses vs public standards").wait_for()
    page.wait_for_timeout(1200)
    mark("clauses_ack")
    ack = page.get_by_text("I read these and they match the standard", exact=True)
    if ack.count():  # matching clauses: one acknowledgement, no reason each
        page.wait_for_timeout(2500)
        click(ack, 900)
    decide(CLAUSE_CALLS, ("Ask a lawyer", "Checking this one with our lawyer before signing."), "clauses")
    nxt()

    mark("report")
    page.get_by_text("Negotiate list").first.wait_for()
    page.wait_for_timeout(2500)
    scroll(500, pause=140)
    page.wait_for_timeout(2500)
    mark("calls_log")
    page.get_by_text("AI calls", exact=True).evaluate("e => e.scrollIntoView({block: 'start', behavior: 'smooth'})")
    page.wait_for_timeout(3500)
    mark("end")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--out", default="roundcheck_take")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH")
    frames_dir = RAW / f"{a.out}_frames"
    shutil.rmtree(frames_dir, ignore_errors=True)
    frames_dir.mkdir(parents=True)
    proc = start_server()
    frames, marks = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not a.headed, args=["--hide-scrollbars"],
                                        executable_path=os.environ.get("CHROME_PATH") or None)
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5,
                                      color_scheme="light")
            ctx.add_init_script(CURSOR)
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)

            def on_frame(ev):
                f = frames_dir / f"{len(frames):06d}.jpg"
                f.write_bytes(base64.b64decode(ev["data"]))
                frames.append((f, ev["metadata"]["timestamp"]))
                cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

            cdp.on("Page.screencastFrame", on_frame)
            cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 1920, "maxHeight": 1080})
            try:
                run(page, lambda beat: (marks.append({"beat": beat, "wall": time.time()}), print("beat", beat)))
            except Exception:
                (RAW / f"{a.out}.fail.txt").write_text(page.inner_text("body"), encoding="utf-8")  # what the page said
                raise
            finally:
                page.wait_for_timeout(500)
                cdp.send("Page.stopScreencast")
                end = time.time()
                browser.close()
    finally:
        if proc:
            proc.terminate()
    assert frames, "no frames captured"
    t0 = frames[0][1]
    lines = []
    for (f, t), nxt_t in zip(frames, [t for _, t in frames[1:]] + [end]):
        lines += [f"file '{f.as_posix()}'", f"duration {max(nxt_t - t, 0.001):.4f}"]  # real time, so events line up
    lines.append(f"file '{frames[-1][0].as_posix()}'")  # concat demuxer ignores the last duration otherwise
    listing = RAW / f"{a.out}_frames.txt"
    listing.write_text("\n".join(lines))
    out = RAW / f"{a.out}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-vf", "scale=1920:1080:flags=lanczos,fps=30", "-c:v", "libx264", "-crf", "16",
                    "-preset", "slow", "-pix_fmt", "yuv420p", str(out)], check=True)
    events = [{"t": round(m["wall"] - t0, 2), "beat": m["beat"]} for m in marks]
    (RAW / f"{a.out}.events.json").write_text(json.dumps(events, indent=1))
    shutil.rmtree(frames_dir)
    listing.unlink()
    print(f"wrote {out} ({end - t0:.1f} s) and events")


if __name__ == "__main__":
    main()
