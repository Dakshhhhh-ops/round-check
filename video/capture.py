"""Record the Round Check sample flow in the real app as crisp 1920x1200 takes for the film.

Run from the round-check/ folder (the React app must be built: web/frontend/dist):
    python video/capture.py                   # main take, AI off: files, guesses, terms, reveal, report, decisions, list
    python video/capture.py --take offers     # only the sale-price slider on the report, AI off
    python video/capture.py --take whatif     # what-if agent, AI off
    python video/capture.py --take whatif --ai  # same, free AI model on (needs a free key in the environment; one call)
    python video/capture.py --take goal --url https://round-check.onrender.com  # the goal agent on the live site; the
                                              # example goal is answered there from a saved free-model answer (no quota)
    python video/capture.py --take phone      # the report at 375 px
Then copy the takes into the film and rebuild (full chain: video/REBUILD.md).

capture.py starts its own server on CAPTURE_PORT (default 8604) and stops it after. Without --ai the server's
environment has no AI key, so a take never depends on a free quota. Keys are never printed or shown.

Output (video/raw/, <out> = <take>_take):
    <out>.mp4           30 fps CFR H.264, 1920x1200 (1120x700 CSS window at device scale 1.714; the phone take is
                        padded onto the page colour)
    <out>.events.json   [{t, beat, box?}] seconds from the first frame; box = {x,y,w,h} in frame px of the element the
                        voice names at that beat (film/src/v2/FootageFrame.tsx pushes the camera to it)

Founder guesses (GUESSES, also read by video/facts.py): 8 points, EUR 7.5M at a EUR 20M sale, 18 months.
Needs: pip install playwright; a Chromium (CHROME_PATH, else the ms-playwright chromium-1259 build, else Edge); ffmpeg.
Selectors are roles and visible text from web/frontend/src/pages (re-check after a UI change).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Error as PWError, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "video" / "raw"
PORT = int(os.environ.get("CAPTURE_PORT", 8604))
URL = f"http://127.0.0.1:{PORT}"

FRAME_W, FRAME_H = 1920, 1200  # film/src/v2/FootageFrame.tsx expects this
DEFAULT_CHROME = "C:/Users/daksh/AppData/Local/ms-playwright/chromium-1259/chrome-win64/chrome.exe"
WHATIF_Q = "What if participation is capped at 2x, or 1x non-participating?"
GOAL_Q = "I want at least €7.3M if we sell for €20M, and the investor won't move on the valuation."  # the app's "Example goal"
GUESSES = [("dilution_pts", "8"), ("payout_20m", "7500000"), ("runway_months", "18")]
KEYS = ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY")

CURSOR = """(() => {
  if (window.__cursor) return;
  const mk = () => {
    const c = document.createElement('div');
    c.innerHTML = '<svg width="40" height="40" viewBox="0 0 28 28"><path d="M4 2 L4 22 L9.5 17 L13 25 L16.5 23.5 L13 15.8 L20.5 15.8 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none',
      transform:'translate(-200px,-200px)', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.35))'});
    document.documentElement.appendChild(c);
    // heartbeat: screencast drops a frame while the last one is unacknowledged, so the final frame of a smooth scroll
    // never arrived and the take froze mid-scroll. A 1 px, near-invisible animation keeps fresh frames coming.
    const hb = document.createElement('div');
    Object.assign(hb.style, {position:'fixed', right:'0', bottom:'0', width:'1px', height:'1px', background:'#888',
      zIndex:2147483645, pointerEvents:'none', opacity:'.01'});
    document.documentElement.appendChild(hb);
    hb.animate([{transform:'translateX(0)'}, {transform:'translateX(-1px)'}], {duration: 400, iterations: Infinity, direction: 'alternate'});
    window.__cursor = {
      move(x, y, ms) { c.style.transition = 'transform ' + ms + 'ms cubic-bezier(.22,.9,.24,1)';
                       c.style.transform = 'translate(' + (x - 4) + 'px,' + (y - 2) + 'px)'; },
      click(x, y) {
        const r = document.createElement('div');
        Object.assign(r.style, {position:'fixed', left:(x-16)+'px', top:(y-16)+'px', width:'32px', height:'32px',
          borderRadius:'50%', border:'4px solid #1F4E8C', zIndex:2147483646, pointerEvents:'none',
          transform:'scale(.3)', opacity:'1', transition:'transform 450ms cubic-bezier(.2,.8,.2,1), opacity 450ms'});
        document.documentElement.appendChild(r);
        requestAnimationFrame(() => { r.style.transform = 'scale(2)'; r.style.opacity = '0'; });
        setTimeout(() => r.remove(), 600);
      }
    };
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
})();"""
# capture-only: no scrollbars; scrolled-to items keep some air above and clear the sticky status line below
CLEAN_CSS = ("html{scrollbar-width:none} ::-webkit-scrollbar{display:none}"
             " *{scroll-margin-top:40px;scroll-margin-bottom:90px}")


def server_up() -> bool:
    try:
        return urllib.request.urlopen(URL + "/api/health", timeout=2).status == 200
    except OSError:
        return False


def start_server(ai: bool):
    if server_up():
        sys.exit(f"port {PORT} is taken: set CAPTURE_PORT (the take needs a server with known AI settings)")
    if not (ROOT / "web" / "frontend" / "dist" / "index.html").exists():
        sys.exit("web/frontend/dist is missing: build the React app first (cd web/frontend && npm run build)")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.backend.main:app", "--port", str(PORT),
                             "--host", "127.0.0.1"], cwd=ROOT,
                            env={k: v for k, v in os.environ.items() if ai or k not in KEYS}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(90):
        if server_up():
            return proc
        time.sleep(1)
    proc.kill()
    sys.exit(f"the app did not answer on {URL} within 90 s")


def run(page, mark, take, ai):
    def glide(loc, ms=600):
        loc.scroll_into_view_if_needed()
        page.wait_for_timeout(120)
        b = loc.bounding_box()
        if b is None:
            raise PWError("element is not attached to the DOM")
        x, y = b["x"] + min(b["width"] / 2, 60), b["y"] + b["height"] / 2
        page.evaluate("([x,y,ms]) => window.__cursor && window.__cursor.move(x,y,ms)", [x, y, ms])
        page.wait_for_timeout(ms + 80)
        return x, y

    def click(loc, hold=500):
        x, y = glide(loc)
        page.evaluate("([x,y]) => window.__cursor && window.__cursor.click(x,y)", [x, y])
        loc.click()
        page.wait_for_timeout(hold)

    def type_into(loc, text, delay=60):
        click(loc, 150)
        loc.fill("")  # the guesses form comes pre-filled with example values
        loc.press_sequentially(text, delay=delay)
        page.wait_for_timeout(300)

    def park():  # rest the pointer in the empty right margin, off the text
        page.evaluate("window.__cursor && window.__cursor.move(1088, 330, 500)")

    def show(loc, block="center", ms=1300):  # smooth-scroll an element into view and let it settle before boxing it
        park()
        loc.evaluate(f"e => e.scrollIntoView({{block: '{block}', behavior: 'smooth'}})")
        page.wait_for_timeout(ms)
        prev = None
        for _ in range(20):  # smooth scroll runs slower than real time while recording: wait until the element stops
            b = loc.bounding_box()
            if b == prev:
                break
            prev = b
            page.wait_for_timeout(250)
        return loc

    def btn(name, exact=True):
        return page.get_by_role("button", name=name, exact=exact)

    h1 = page.locator("h1")
    page.goto(URL + "/#/step/1")
    btn("Try the sample company").wait_for(timeout=60000)
    page.add_style_tag(content=CLEAN_CSS)
    page.wait_for_timeout(900)
    quiet = page.locator(".quiet-line")
    assert take == "goal" or ("Reading with free AI models" if ai else "Reading without AI") in quiet.inner_text(), quiet.inner_text()
    if take == "goal":
        pass  # the live site as it opens
    elif ai:  # the documents are read without AI (repeatable, no quota); only the what-if question goes to the model
        set_mode(page, btn, "Without AI")
    mark("files", h1, page.locator(".start"))
    page.wait_for_timeout(2500)
    click(btn("Try the sample company"), 300)

    page.get_by_role("button", name="Lock my guesses").wait_for(timeout=60000)
    page.wait_for_timeout(700)
    form = page.locator("form.form")
    park()
    mark("guesses", h1, page.locator("#dilution_pts"))
    page.wait_for_timeout(1500)
    for key, value in GUESSES:
        type_into(page.locator(f"#{key}"), value)
        page.wait_for_timeout(400)
    mark("guesses_typed", form)
    page.wait_for_timeout(1200)
    mark("guesses_lock", page.locator("#runway_months"), page.locator(".action"))
    page.wait_for_timeout(400)
    click(btn("Lock my guesses"), 0)
    if take == "goal":
        goal(page, mark, btn, click, type_into, show, park)
        return

    page.locator("ul.eye li").first.wait_for(timeout=60000)
    page.wait_for_timeout(900)
    eye = page.locator("ul.eye")
    park()
    mark("terms", h1, page.locator(".lede"))
    page.wait_for_timeout(2500)
    mark("eye", show(eye), eye)
    page.wait_for_timeout(2500)
    for i in range(eye.locator("li").count()):
        click(eye.locator("li").nth(i).get_by_role("button", name=re.compile("^Confirm")), 500)
    mark("eye_done", eye)
    page.wait_for_timeout(1500)
    table = page.locator("table.terms").first
    rows = table.locator("tbody tr")
    show(table, block="start")
    mark("quotes", rows.nth(0), rows.nth(2))
    page.wait_for_timeout(5000)
    ticks = page.locator("label.doc-tick")
    show(ticks.nth(0))
    mark("doc_tick", ticks.nth(0))
    page.wait_for_timeout(1200)
    click(ticks.nth(0).locator("input"), 1800)
    click(ticks.nth(1).locator("input"), 0)  # the last check sends the terms and opens the reveal

    page.locator(".result").first.wait_for(timeout=60000)
    park()
    page.wait_for_timeout(1000)
    mark("reveal", h1, page.locator(".results"))
    page.wait_for_timeout(4000)
    mark("reveal_driver", page.locator(".result").nth(1))
    page.wait_for_timeout(5000)
    click(btn("See my report"), 0)

    page.locator("ol.points").wait_for(timeout=60000)
    park()
    page.wait_for_timeout(1000)
    if take == "phone":
        page.evaluate("window.__cursor.move(-200, -200, 0)")  # no mouse pointer on a phone
        page.wait_for_timeout(600)
        mark("phone")
        page.wait_for_timeout(2300)
        show(page.locator("li.point").first, block="start")  # a thumb scroll to the costliest open point
        page.wait_for_timeout(3000)
        mark("end")
        return
    if take == "offers":  # only the slider section
        offers(page, mark, glide, click, show, park)
        mark("end")
        return
    if take == "whatif":
        whatif(page, mark, ai, btn, click, type_into, show)
        return
    mark("report_cost", h1, page.locator(".lede"))
    page.wait_for_timeout(5500)
    mark("report", h1, page.locator(".results"))
    page.wait_for_timeout(5000)

    def point(name):
        return page.locator("li.point").filter(has=page.get_by_role("heading", name=name, exact=True))

    show(page.locator("#points"), block="start")
    part = point("Participation")
    mark("points", page.locator("#points"), part.locator(".point-head"))
    page.wait_for_timeout(3000)
    show(part)
    mark("decide_clause", part.locator(".point-head"), part.locator(".answer"))
    page.wait_for_timeout(800)
    click(part.get_by_role("button", name="Negotiate", exact=True), 0)
    part.get_by_text("Saved").wait_for(timeout=30000)
    page.wait_for_timeout(2500)
    arr = point("ARR")
    show(arr)
    mark("decide_conflict", arr.locator(".point-head"), arr.locator(".answer"))
    page.wait_for_timeout(1200)
    click(arr.get_by_role("button", name="Model is right", exact=True), 0)
    arr.get_by_text("Saved").wait_for(timeout=30000)
    page.wait_for_timeout(2500)
    pool = point("Option pool")
    show(pool)
    mark("accept_form", pool.locator(".point-head"), pool.locator(".answer"))
    page.wait_for_timeout(500)
    click(pool.get_by_role("button", name="Accept…", exact=True), 600)
    mark("accept_reason", pool.locator(".answer"), pool.locator("form.editor"))
    page.wait_for_timeout(3000)
    click(pool.get_by_role("button", name="Cancel"), 500)
    cash = point("Cash")
    show(cash)
    mark("undecided", cash.locator(".point-head"), cash.locator(".answer"))
    page.wait_for_timeout(4000)

    offers(page, mark, glide, click, show, park)

    take_h = page.locator("#take")
    sec = page.locator("section").filter(has=take_h)
    show(take_h, block="start")
    mark("take", take_h, sec.locator(".row"))
    page.wait_for_timeout(1000)
    glide(page.get_by_role("link", name="Download my list"))
    page.wait_for_timeout(2500)
    click(sec.locator("summary"), 500)
    park()
    show(sec.locator("summary"), block="start")
    mark("list", sec.locator("summary"), sec.locator("pre"))
    page.wait_for_timeout(5000)
    mark("end")


# extra for Founder A, (sale price) -> (participation removed, capped at 2x); the film says these, so the take checks them
OFFERS = {"€20M": ("+€693,758", "+€693,758"), "€10M": ("+€737,118", "€0")}


def offers(page, mark, glide, click, show, park):
    """The sale-price slider: pick the 2x cap, hold at €20M, drag to €10M, add the stronger offer to the list."""
    sec = page.locator("section[aria-labelledby=offers]")
    row = lambda text: sec.locator("ul.offers li").filter(has_text=text)
    remove, cap = row("Remove the investor's participation right"), row("Cap participation at 2x")
    slider, label = sec.locator("input[type=range]"), sec.locator("output")

    def check(price):
        got = (remove.locator("strong").inner_text(), cap.locator("strong").inner_text())
        print("offers", label.inner_text(), got)
        assert label.inner_text() == price and got == OFFERS[price], f"the app says {got} at {label.inner_text()}"

    show(sec.locator(".price"), block="start")
    mark("offers", sec.locator(".price"), sec.locator("ul.offers"))
    page.wait_for_timeout(700)
    click(cap.get_by_role("button", name="Cap participation at 2x", exact=True), 400)
    check("€20M")
    b, i, last = slider.bounding_box(), int(slider.input_value()), int(slider.get_attribute("max"))
    x = lambda k: b["x"] + 8 + k / last * (b["width"] - 16)  # the thumb is 16 px wide
    y = b["y"] + b["height"] / 2
    page.evaluate("([x,y]) => window.__cursor.move(x,y,600)", [x(i), y])
    page.mouse.move(x(i), y)
    page.wait_for_timeout(1800)
    mark("offers_drag", sec.locator(".price"), sec.locator("ul.offers"))
    page.wait_for_timeout(300)
    page.mouse.down()
    k = float(i)
    while label.inner_text() != "€10M" and k > 0:
        k -= 0.2
        page.evaluate("([x,y]) => window.__cursor.move(x,y,40)", [x(k), y])
        page.mouse.move(x(k), y)
        page.wait_for_timeout(25)
    page.mouse.up()
    check("€10M")
    mark("offers_10", sec.locator(".price"), sec.locator("ul.offers"))
    page.wait_for_timeout(2500)
    click(remove.get_by_role("button", name=re.compile("add to my list")), 0)
    remove.get_by_text("On your list").wait_for(timeout=30000)
    park()
    page.wait_for_timeout(2500)


def set_mode(page, btn, label):
    """Menu > Settings > reading mode. These seconds are never used in the film."""
    btn("Menu").click()
    btn("Settings").click()
    page.get_by_role("radio", name=re.compile("^" + label)).click()
    page.wait_for_timeout(1200)
    page.keyboard.press("Escape")
    page.wait_for_timeout(600)


def goal(page, mark, btn, click, type_into, show, park):
    page.wait_for_timeout(1500)
    for _ in range(30):  # confirm the terms; the film never shows these seconds
        if page.locator('[data-page="report"]').count():
            break
        page.locator('[data-flow]:visible:not([disabled]):not([data-flow="choice"])').first.click(timeout=40000)
        page.wait_for_timeout(700)
    h, q, plan = page.locator("#whatif"), page.locator("#wi-q"), page.locator("section[aria-labelledby=whatif] .plan")
    h.wait_for(timeout=60000)
    page.wait_for_timeout(1500)
    show(h, block="start")
    mark("goal", h, page.locator("form.form").filter(has=q))
    page.wait_for_timeout(1200)
    type_into(q, GOAL_Q, delay=40)
    mark("goal_typed", h, page.locator("form.form").filter(has=q))
    page.wait_for_timeout(1500)
    click(btn("Ask"), 0)
    yes = btn("Yes, find a way")
    yes.wait_for(timeout=90000)
    page.wait_for_timeout(500)
    show(plan)
    mark("goal_confirm", plan)
    page.wait_for_timeout(3000)
    mark("goal_yes", plan)
    click(yes, 0)
    page.get_by_text("to reach your goal").first.wait_for(timeout=120000)
    page.wait_for_timeout(400)
    show(plan, block="start")
    mark("goal_found", plan)
    page.wait_for_timeout(3000)
    d = plan.locator("details")
    click(d.locator("summary"), 600)
    show(plan, block="start")
    text = plan.inner_text()
    print(text)
    for x in (" ways to reach your goal", "€7,300,000", "No participation: €7,371,177", "Participation cap: 2x: €7,371,177", "What the agent tried"):
        assert x in text, f"the app no longer shows {x}"
    mark("goal_result", plan.locator("h3"), plan.locator("ul").first)
    mark("goal_trace", d)
    mark("goal_card", plan)
    page.wait_for_timeout(9000)
    show(d, block="end")
    mark("goal_trace_low", d)
    page.wait_for_timeout(6000)
    mark("end")


def whatif(page, mark, ai, btn, click, type_into, show):
    if ai:
        set_mode(page, btn, "Free AI models")
        page.locator(".quiet-line").filter(has_text="Reading with free AI models").wait_for(timeout=15000)
    h = page.locator("#whatif")
    q = page.locator("#wi-q")
    show(h, block="start")
    mark("whatif", h, page.locator("form.form").filter(has=q))
    page.wait_for_timeout(1200)
    type_into(q, WHATIF_Q, delay=40)
    page.wait_for_timeout(500)
    click(btn("Ask"), 0)
    plan = page.locator(".plan")
    plan.wait_for(timeout=120000)
    page.wait_for_timeout(500)
    show(plan)
    mark("whatif_plan", plan)
    print("plan:", plan.inner_text().encode("ascii", "replace").decode())
    page.wait_for_timeout(5000)
    yes = btn("Yes, calculate this")
    mark("whatif_yes", plan)
    click(yes, 0)
    res = page.locator("section").filter(has=h).locator("table.data").first
    res.wait_for(timeout=60000)
    page.wait_for_timeout(400)
    show(res)
    mark("whatif_results", res)
    page.wait_for_timeout(7000)
    page.evaluate("window.scrollTo({top:0, behavior:'smooth'})")
    page.wait_for_timeout(1500)
    mark("mode", page.locator(".shell"))
    page.wait_for_timeout(1500)
    mark("end")


MARKS: list[dict] = []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--take", choices=["main", "offers", "whatif", "phone", "goal"], default="main")
    ap.add_argument("--ai", action="store_true", help="free AI model on for the what-if question")
    ap.add_argument("--url", help="record this running site instead of starting a local server")
    ap.add_argument("--out", help="file stem in video/raw (default <take>_take)")
    a = ap.parse_args()
    global URL
    URL = a.url or URL
    a.out = a.out or f"{a.take}_take"
    # the phone window is padded onto the app's own page colour so every take is 1920x1200
    view = {"width": 375, "height": 640} if a.take == "phone" else {"width": 1120, "height": 700}
    dpr = FRAME_H / view["height"]
    off_x = (FRAME_W - view["width"] * dpr) / 2
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH")
    out = RAW / f"{a.out}.mp4"
    # frames go straight into ffmpeg as a 30 fps CFR stream (each screencast frame repeated until the next one):
    # nothing is written per frame, so a long take needs no free disk beyond the mp4
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", "30",
                            "-i", "-", "-vf", f"scale={round(view['width'] * dpr / 2) * 2}:{FRAME_H}:flags=lanczos,pad={FRAME_W}:{FRAME_H}:(ow-iw)/2:0:color=0xE5E0D5", "-c:v", "libx264", "-crf", "16",
                            "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    pipe = {"t0": None, "last": None, "n": 0}

    def emit_until(ts):
        k = round((ts - pipe["t0"]) * 30) - pipe["n"]
        for _ in range(max(0, k)):
            enc.stdin.write(pipe["last"])
        pipe["n"] += max(0, k)
    proc = None if a.url else start_server(a.ai)
    marks = MARKS
    try:
        with sync_playwright() as p:
            exe = os.environ.get("CHROME_PATH") or (DEFAULT_CHROME if Path(DEFAULT_CHROME).exists() else None)
            browser = p.chromium.launch(headless=not a.headed, args=["--hide-scrollbars"],
                                        **({"executable_path": exe} if exe else {"channel": "msedge"}))
            ctx = browser.new_context(viewport=view, device_scale_factor=dpr,
                                      color_scheme="light", reduced_motion="no-preference")
            ctx.add_init_script(CURSOR)
            page = ctx.new_page()
            page.on("dialog", lambda d: d.accept())
            cdp = ctx.new_cdp_session(page)

            def on_frame(ev):
                ts = ev["metadata"]["timestamp"]
                # Chrome's frame clock is not time.time(): the smallest arrival lag measures the offset between them
                pipe["off"] = min(pipe.get("off", 1e9), time.time() - ts)
                if pipe["t0"] is None:
                    pipe["t0"] = ts
                else:
                    emit_until(ts)
                pipe["last"] = base64.b64decode(ev["data"])
                cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

            cdp.on("Page.screencastFrame", on_frame)
            cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": FRAME_W, "maxHeight": FRAME_H})
            try:
                def mark(beat, *locs):
                    """Box = union of the locators' boxes (a heading plus its card), clipped to the frame."""
                    bs = []
                    for loc in locs:
                        try:
                            b = loc.bounding_box(timeout=3000)
                        except PWError:
                            b = None  # a missing box only loses one camera push, never the take
                        if b:
                            bs.append(b)
                    box = None
                    if bs:
                        x0 = max(0, min(b["x"] for b in bs)); y0 = max(0, min(b["y"] for b in bs))
                        x1 = min(view["width"], max(b["x"] + b["width"] for b in bs))
                        y1 = min(view["height"], max(b["y"] + b["height"] for b in bs))
                        if x1 > x0 and y1 > y0:
                            box = {"x": round(x0 * dpr + off_x), "y": round(y0 * dpr), "w": round((x1 - x0) * dpr),
                                   "h": round((y1 - y0) * dpr)}
                    marks.append({"beat": beat, "wall": time.time(), **({"box": box} if box else {})})
                    print("beat", beat, box or "", flush=True)

                run(page, mark, a.take, a.ai)
            except Exception:
                (RAW / f"{a.out}.fail.txt").write_text(page.inner_text("body"), encoding="utf-8")  # what the page said
                page.screenshot(path=str(RAW / f"{a.out}.fail.png"))
                raise
            finally:
                page.wait_for_timeout(500)
                cdp.send("Page.stopScreencast")
                end = time.time()
                browser.close()
    finally:
        if proc:
            proc.terminate()
    assert pipe["last"], "no frames captured"
    emit_until(end - pipe["off"])
    enc.stdin.write(pipe["last"])
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed to encode the take")
    t0 = pipe["t0"] + pipe["off"]  # first frame, on the wall clock the marks use
    events = [{"t": round(m["wall"] - t0, 2), "beat": m["beat"],
               **({"box": m["box"]} if "box" in m else {})} for m in marks]
    (RAW / f"{a.out}.events.json").write_text(json.dumps(events, indent=1))
    print(f"wrote {out} ({end - t0:.1f} s) and events; frame clock offset {pipe['off']:+.3f} s")


if __name__ == "__main__":
    main()
