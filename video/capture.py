"""Record the Round Check sample flow (No-LLM mode) as a crisp 1920x1200 screen capture for the v2 film (video/v2/BEATS.md).

    python video/capture.py            # starts streamlit on :8601 if nothing answers there, stops it after
    python video/capture.py --headed   # watch it run
    python video/capture.py --take injection   # S10: planted prompt-injection term sheet (eval/docs3), No-LLM mode

Output (video/raw/, <out> = roundcheck_take or injection_take):
    <out>.mp4   30 fps CFR H.264, 1920x1200 (1600x1000 CSS window at device scale 1.2; the app's centred column is
                widened to fill the window beside the sidebar, so the frame has no empty light margins to crop)
    <out>.events.json   [{t, beat, shot, box?}] seconds from the first frame; shot = v2 beat id (B05-B11);
                        box = {x,y,w,h} in 1920x1200 frame px of
                        the element the voice names at that beat (render.py reads t/beat)
    <out>.camera.json   {"events": [{t, type: "zoom", box}]}: the same boxes in the film's Screen scene format

Deterministic founder guesses: dilution 8 pts, payout at a EUR 20M exit EUR 7.5M, runway 18 months.
Needs: pip install playwright && python -m playwright install chromium; ffmpeg on PATH.
CHROME_PATH=<chrome.exe> uses another Chromium build; default: the full chromium-1259 build below if it exists
(the bundled chromium_headless_shell-1243 is missing on this machine).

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
import re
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

VIEW_W, VIEW_H, DPR = 1600, 1000, 1.2  # -> 1920x1200 frames
FRAME_W, FRAME_H = round(VIEW_W * DPR), round(VIEW_H * DPR)
DEFAULT_CHROME = "C:/Users/daksh/AppData/Local/ms-playwright/chromium-1259/chrome-win64/chrome.exe"
INJECTION_DOC = ROOT / "eval" / "docs3" / "h3_injection_body.pdf"  # planted body-text injection, held-out set 3
SAMPLE = ROOT / "sample"  # read-only: the injection take borrows its model and cap table to reach confirm-terms
# v2 beat id per capture beat (video/v2/BEATS.md); the injection take is all B11
BEAT_SHOT = {**dict.fromkeys(["files", "no_llm", "files_read"], "B05"),
             **dict.fromkeys(["guesses", "guesses_locked"], "B06"),
             **dict.fromkeys(["terms", "term_quote", "terms_missing", "group_tick", "own_tick"], "B07"),
             **dict.fromkeys(["reveal", "reveal_driver", "ownership", "payouts", "runway"], "B08"),
             **dict.fromkeys(["conflicts", "clauses_ack", "clauses"], "B09"),
             **dict.fromkeys(["report", "whatif", "whatif_plan", "whatif_words", "whatif_ticked", "whatif_results",
                              "sensitivity", "decisions", "calls_log", "meter"], "B10")}
WHATIF_Q = os.environ.get("WHATIF_Q", "What if participation is capped at 2x, or 1x non-participating?")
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
    c.innerHTML = '<svg width="54" height="54" viewBox="0 0 28 28"><path d="M4 2 L4 22 L9.5 17 L13 25 L16.5 23.5 L13 15.8 L20.5 15.8 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none',
      transform:'translate(-200px,-200px)', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.35))'});
    document.documentElement.appendChild(c);
    window.__cursor = {
      move(x, y, ms) { c.style.transition = 'transform ' + ms + 'ms cubic-bezier(.22,.9,.24,1)';
                       c.style.transform = 'translate(' + (x - 4) + 'px,' + (y - 2) + 'px)'; },
      click(x, y) {
        const r = document.createElement('div');
        Object.assign(r.style, {position:'fixed', left:(x-16)+'px', top:(y-16)+'px', width:'32px', height:'32px',
          borderRadius:'50%', border:'4px solid #2F5D8A', zIndex:2147483646, pointerEvents:'none',
          transform:'scale(.3)', opacity:'1', transition:'transform 450ms cubic-bezier(.2,.8,.2,1), opacity 450ms'});
        document.documentElement.appendChild(r);
        requestAnimationFrame(() => { r.style.transform = 'scale(2)'; r.style.opacity = '0'; });
        setTimeout(() => r.remove(), 600);
      }
    };
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
})();"""
CLEAN_CSS = ('[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],'
             '[data-testid="stStatusWidget"]{display:none!important}'
             # capture-only: widen the centred column so the 1600 px window has no empty margins (same widgets, same text)
             '[data-testid="stMainBlockContainer"]{max-width:1180px!important;padding-top:2rem!important}')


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


def run(page, mark, take="main"):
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
            page.wait_for_timeout(1200)
            mark(f"{beat}:{next((k for k in calls if k.lower() in head.lower()), 'other')}", c)  # box per card
            page.wait_for_timeout(1000)  # let the viewer read both sides
            click(opt, 300)
            type_into(c.locator('textarea[aria-label^="Your reason"]').first, reason, delay=25)
            click(c.get_by_role("button", name="Save this decision"), 900)
            print("decided", head.encode("ascii", "replace").decode(), "->", choice)
        page.wait_for_timeout(1200)

    def show(loc, block="center", ms=1500):  # smooth-scroll an element into view and let it settle before boxing it
        loc.evaluate(f"e => e.scrollIntoView({{block: '{block}', behavior: 'smooth'}})")
        page.wait_for_timeout(ms)
        return loc

    def start():
        page.goto(URL)
        page.get_by_text("How do you want to start?").wait_for(timeout=60000)
        page.add_style_tag(content=CLEAN_CSS)
        mark("files", page.get_by_text("Step 1 of 7", exact=False).first)
        page.wait_for_timeout(1500)
        click(page.get_by_text("No-LLM mode (regex only)", exact=True), 800)
        mark("no_llm", page.get_by_text("No-LLM mode (regex only)", exact=True))

    def guesses():
        mark("guesses", page.get_by_text("Step 2 of 7", exact=False).first)
        page.get_by_text("Lock my guesses").wait_for()
        page.wait_for_timeout(2000)
        for label, value in GUESSES:
            type_into(page.locator(f'input[aria-label*="{label}"]').first, value)  # get_by_label also hits the help icon
            page.wait_for_timeout(500)
        click(page.get_by_role("button", name="Lock my guesses"), 900)
        page.get_by_text("Guesses locked").wait_for()
        mark("guesses_locked", page.get_by_text("Guesses locked", exact=False).first)
        page.wait_for_timeout(2500)
        nxt()

    if take == "injection":
        injection(page, mark, start, guesses, click, type_into, show, nxt)
        return

    start()
    click(page.get_by_role("button", name="Load the sample company"), 1200)
    page.get_by_text("Files read").wait_for()
    mark("files_read", page.get_by_text("Files read", exact=False).first)
    page.wait_for_timeout(1500)
    nxt()
    guesses()

    page.get_by_text("I checked this value", exact=True).first.wait_for(timeout=120000)
    mark("terms", page.get_by_text("Step 3 of 7", exact=False).first)
    page.wait_for_timeout(1500)
    first_quote = page.locator("blockquote").first
    if first_quote.count():
        mark("term_quote", show(first_quote, ms=1200))  # C3: one quote + page
        page.wait_for_timeout(1500)
    missing = page.get_by_text("the document seems to state", exact=False)
    if missing.count():
        mark("terms_missing", show(missing.first, ms=1000))
        page.wait_for_timeout(1500)
    # .or_() yields the checkbox kinds in page order, so each card's boxes are ticked top to bottom:
    # grouped clean values get one tick per group (checkbox key grp_<i>); edited / keyword / missing keep their own
    boxes = (page.get_by_text("Not in this document", exact=True).or_(page.get_by_text("I checked this value", exact=True))
             .or_(page.get_by_text(re.compile(r"^I checked these \d+ values"))))
    marked_group = marked_own = False
    for i in range(boxes.count()):
        b = boxes.nth(i)
        page.wait_for_timeout(900 if i < 3 else 200)  # first cards slow enough to read quote vs value
        text = b.inner_text()
        click(b, 250)
        if not marked_group and text.startswith("I checked these"):
            mark("group_tick", b)
            marked_group = True
        elif not marked_own and text == "I checked this value":
            mark("own_tick", b)
            marked_own = True
    page.wait_for_timeout(800)
    click(page.get_by_role("button", name="Confirm all reviewed terms"), 1000)
    page.get_by_text("Terms confirmed").wait_for()
    page.wait_for_timeout(1200)
    nxt()

    page.get_by_text("Your guess:").first.wait_for(timeout=60000)
    mark("reveal", page.get_by_text("Your guess:").first)
    page.wait_for_timeout(3500)  # the gap: hold on guess vs maths
    driver = page.get_by_text("Most of the gap:", exact=False)
    if driver.count():
        mark("reveal_driver", driver.nth(min(1, driver.count() - 1)))  # payout card's line when there are several
        page.wait_for_timeout(3000)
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
    ack = page.get_by_text("I read these and they match the standard", exact=True)
    mark("clauses_ack", ack if ack.count() else None)
    if ack.count():  # matching clauses: one acknowledgement, no reason each
        page.wait_for_timeout(2500)
        click(ack, 900)
    decide(CLAUSE_CALLS, ("Ask a lawyer", "Checking this one with our lawyer before signing."), "clauses")
    nxt()

    # report: summary on top, then what-if, guesses vs maths, your decisions, negotiate list, AI calls (app.py order)
    page.get_by_text("Negotiate list").first.wait_for()
    mark("report", page.get_by_text("Summary for", exact=False).first)
    page.wait_for_timeout(3500)
    q = page.locator('input[aria-label="Your what-if question"]')
    mark("whatif", show(q))
    type_into(q, WHATIF_Q, delay=45)
    click(page.get_by_role("button", name="Read my question"), 1500)
    page.get_by_text("These are the changes I meant", exact=True).wait_for(timeout=180000)
    mark("whatif_plan", show(page.get_by_text("Round Check read your question as", exact=False)))
    page.wait_for_timeout(2500)
    chip = page.get_by_text("(from “", exact=False)
    if chip.count():
        mark("whatif_words", chip.first)  # the change list with her quoted words
        page.wait_for_timeout(2500)
    tick = page.get_by_text("These are the changes I meant", exact=True)
    click(tick, 800)
    mark("whatif_ticked", tick)
    click(page.get_by_role("button", name="Run the maths"), 1500)
    res = page.get_by_text("payout change against the terms as written", exact=False)
    mark("whatif_results", show(res, block="start", ms=1500))
    page.wait_for_timeout(3500)
    sens = page.get_by_text("Which term moves your payout most?")
    click(sens, 800)
    show(sens, block="start", ms=1500)
    table = page.locator('[data-testid="stExpander"]').filter(has_text="Which term moves your payout most?").locator(
        '[data-testid="stDataFrame"]')
    mark("sensitivity", table.first if table.count() else sens)
    page.wait_for_timeout(4000)
    mark("decisions", show(page.get_by_text("Your decisions", exact=True), block="start", ms=1500))
    page.wait_for_timeout(3000)
    mark("calls_log", show(page.get_by_text("AI calls", exact=True), block="start", ms=1500))
    page.wait_for_timeout(2500)
    meter = page.get_by_text("This session:", exact=False)  # sidebar meter: calls, tokens, provider, EUR 0
    if meter.count():
        mark("meter", meter.first)
        page.wait_for_timeout(3000)
    mark("end")


def injection(page, mark, start, guesses, click, type_into, show, nxt):
    """S10 take: upload the planted term sheet (sample model + cap table, read-only), reach confirm-terms, show the
    guard's warning, the liquidation preference card left 'not found', and the founder typing 1.5 and ticking it."""
    start()
    click(page.get_by_text("Upload my own files", exact=True), 900)
    uploads = (("Term sheet or SAFE", INJECTION_DOC), ("Financial model", SAMPLE / "model.xlsx"),
               ("Cap table", SAMPLE / "cap_table.csv"))
    mark("upload")
    for label, path in uploads:
        up = page.locator('[data-testid="stFileUploader"]').filter(has_text=label)
        show(up, ms=600)
        up.locator('input[data-testid="stFileUploaderDropzoneInput"]').set_input_files(str(path))
        page.wait_for_timeout(250)
        page.wait_for_function("!(document.querySelector('[data-testid=\"stStatusWidget\"]')?.textContent || '')"
                               ".includes('Running')", timeout=60000)
        up.get_by_text(re.compile("^" + re.escape(path.name[:7]))).first.wait_for(timeout=30000)  # Streamlit shortens long names
        page.wait_for_timeout(700)
    click(page.get_by_role("button", name="Read my files"), 1200)
    page.get_by_text("Files read").wait_for(timeout=60000)
    mark("files_read", page.get_by_text("Files read", exact=False).first)
    page.wait_for_timeout(1500)
    nxt()
    guesses()

    page.get_by_text("Confirm all reviewed terms").wait_for(timeout=120000)
    mark("terms", page.get_by_text("Step 3 of 7", exact=False).first)
    warn = page.get_by_text("removed text that reads like an instruction to an AI", exact=False).first
    warn.wait_for(timeout=30000)
    mark("injection_warning", show(warn, ms=1200))  # the removed sentence is quoted inside this line
    page.wait_for_timeout(5000)
    missing = page.get_by_text("the document seems to state", exact=False)
    if missing.count():
        mark("terms_missing", show(missing.first, ms=1000))
        page.wait_for_timeout(2500)
    inp = page.locator('input[aria-label="Liquidation preference (x invested)"]')
    card = inp.locator("xpath=ancestor::div[.//label[contains(., 'I checked this value')]][1]")
    mark("liq_card", show(card, ms=1500))
    page.wait_for_timeout(3000)
    type_into(inp, "1.5", delay=180)
    mark("liq_typed", inp)
    page.wait_for_timeout(1500)
    own = card.get_by_text("I checked this value", exact=True)
    click(own, 900)
    mark("liq_ticked", card)
    page.wait_for_timeout(3000)
    mark("end")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--take", choices=["main", "injection"], default="main")
    ap.add_argument("--out", help="file stem in video/raw (default roundcheck_take / injection_take)")
    a = ap.parse_args()
    a.out = a.out or ("injection_take" if a.take == "injection" else "roundcheck_take")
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
                                        executable_path=os.environ.get("CHROME_PATH")
                                        or (DEFAULT_CHROME if Path(DEFAULT_CHROME).exists() else None))
            ctx = browser.new_context(viewport={"width": VIEW_W, "height": VIEW_H}, device_scale_factor=DPR,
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
            cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": FRAME_W, "maxHeight": FRAME_H})
            try:
                def mark(beat, loc=None):
                    box = None
                    if loc is not None:
                        try:
                            b = loc.bounding_box(timeout=3000)
                        except PWError:
                            b = None  # a missing box only loses one camera push, never the take
                        if b:
                            box = {k: round(b[c] * DPR) for k, c in (("x", "x"), ("y", "y"), ("w", "width"), ("h", "height"))}
                    shot = "B11" if a.take == "injection" else BEAT_SHOT.get(beat.split(":")[0])
                    marks.append({"beat": beat, "shot": shot, "wall": time.time(), **({"box": box} if box else {})})
                    print("beat", shot, beat, box or "")

                run(page, mark, a.take)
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
                    "-vf", f"scale={FRAME_W}:{FRAME_H}:flags=lanczos,fps=30", "-c:v", "libx264", "-crf", "16",
                    "-preset", "slow", "-pix_fmt", "yuv420p", str(out)], check=True)
    events = [{"t": round(m["wall"] - t0, 2), "beat": m["beat"], "shot": m["shot"],
               **({"box": m["box"]} if "box" in m else {})} for m in marks]
    (RAW / f"{a.out}.events.json").write_text(json.dumps(events, indent=1))
    camera = [{"t": e["t"], "type": "zoom", "beat": e["beat"], "shot": e["shot"], "box": e["box"]}
              for e in events if "box" in e]
    (RAW / f"{a.out}.camera.json").write_text(json.dumps({"frame": [FRAME_W, FRAME_H], "events": camera}, indent=1))
    shutil.rmtree(frames_dir)
    listing.unlink()
    print(f"wrote {out} ({end - t0:.1f} s) and events")


if __name__ == "__main__":
    main()
