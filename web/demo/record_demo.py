"""Record the in-app walkthrough of the sample company, without AI and with sample data only.

From the repo root, after `npm run build` in web/frontend:
    python web/demo/record_demo.py

Needs Python Playwright, Microsoft Edge, and ffmpeg on PATH. It starts its own server on port 8602 with the AI keys
unset, drives the built app at a human pace and writes web/frontend/public/demo/:
    demo.mp4  H.264, 30 fps, no audio, faststart
    demo.vtt  the same captions as text (they are also burned in)
    demo.jpg  poster
The app runs in a frame above a caption strip, so a caption can never cover it. If the printed length is not
92 s, change LENGTH here and DEMO_LENGTH in web/frontend/src/plain.ts. Build the frontend again to ship the new files.
"""
from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Locator, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "frontend" / "public" / "demo"
PORT = 8602
BASE = f"http://127.0.0.1:{PORT}/"
W, H, STRIP, SCALE = 1120, 700, 84, 1.5
LENGTH = 92  # seconds; the last caption is held until then, so DEMO_LENGTH in the app stays right
QUESTION = "What if participation is capped at 2x, or 1x non-participating?"

STAGE = f"""<!doctype html><style>
  body {{ margin: 0; overflow: hidden; background: #1C2024; }}
  iframe {{ display: block; width: {W}px; height: {H - STRIP}px; border: 0; }}
  #cap {{ height: {STRIP}px; display: flex; align-items: center; justify-content: center; color: #fff;
    font: 600 31px/1.2 "IBM Plex Sans", "Segoe UI", sans-serif; }}
  #cur {{ position: fixed; left: {W * .7}px; top: 420px; width: 30px; height: 30px; margin: -15px; border-radius: 50%; pointer-events: none;
    border: 2px solid #1C2024; background: rgba(28,32,36,.14); transition: left .55s ease-in-out, top .55s ease-in-out, transform .15s; }}
  #cur.down {{ transform: scale(1.5); background: rgba(28,32,36,.34); }}
</style><iframe id="app" src="/"></iframe><div id="cap"></div><div id="cur"></div>"""


class Demo:
    def __init__(self, page: Page, frames_dir: Path):
        self.page, self.dir = page, frames_dir
        self.app = page.frame_locator("#app")
        self.frames: list[tuple[float, str]] = []
        self.cues: list[tuple[float, str]] = []
        self.cdp = page.context.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", self.on_frame)

    def start(self):
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": int(W * SCALE), "maxHeight": int(H * SCALE)})
        self.wait(.3)

    def on_frame(self, f: dict):
        name = f"{len(self.frames):05d}.jpg"
        (self.dir / name).write_bytes(base64.b64decode(f["data"]))
        self.frames.append((f["metadata"]["timestamp"], name))
        self.cdp.send("Page.screencastFrameAck", {"sessionId": f["sessionId"]})

    def wait(self, s: float):
        self.page.wait_for_timeout(s * 1000)  # not time.sleep: frames only arrive while Playwright is running

    def cap(self, text: str, hold: float = 0):
        self.cues.append((time.time(), text))
        self.page.evaluate("t => { document.getElementById('cap').textContent = t }", text)
        self.wait(hold)

    def scroll(self, loc: Locator, top: int):
        """Bring the element to `top` px below the top of the app, at a readable speed."""
        loc.first.evaluate("""(e, top) => new Promise(done => {
            const from = scrollY, to = Math.max(0, Math.min(from + e.getBoundingClientRect().top - top, document.documentElement.scrollHeight - innerHeight));
            const ms = Math.min(1500, 350 + Math.abs(to - from) * .8), t0 = performance.now();
            const tick = t => { const p = Math.min(1, (t - t0) / ms), k = p < .5 ? 2*p*p : 1 - 2*(1-p)*(1-p);
              scrollTo(0, from + (to - from) * k); p < 1 ? requestAnimationFrame(tick) : done(); };
            requestAnimationFrame(tick); })""", top)

    def point(self, loc: Locator, pause: float = .2, below: bool = False):
        b = loc.first.bounding_box()
        if b["y"] < 8 or b["y"] + b["height"] > H - STRIP - 70:  # the terms page has a status line at the bottom
            self.scroll(loc, 300)
            b = loc.first.bounding_box()
        x, y = b["x"] + min(b["width"] / 2, 260), b["y"] + (b["height"] + 12 if below else b["height"] / 2)  # below: do not sit on the words being read
        self.page.evaluate("([x, y]) => { const c = document.getElementById('cur').style; c.left = x + 'px'; c.top = y + 'px' }", [x, y])
        self.wait(.6 + pause)

    def click(self, loc: Locator, pause: float = .7):
        self.point(loc)
        self.page.evaluate("document.getElementById('cur').className = 'down'")
        loc.first.click()
        self.wait(.18)
        self.page.evaluate("document.getElementById('cur').className = ''")
        self.wait(pause)

    def type(self, loc: Locator, text: str, delay: int):
        self.click(loc, .1)
        loc.first.fill("")
        loc.first.press_sequentially(text, delay=delay)
        self.wait(.35)


def run_flow(d: Demo):
    app, name = d.app, lambda n: d.app.get_by_role("button", name=n)
    d.cap("See what a funding round costs you, before you sign.", 3)
    d.cap("One click loads a sample company.", .6)
    d.click(name("Try the sample company"), .3)

    app.locator("#dilution_pts").wait_for()
    d.cap("First, write down your own guesses.", 1)
    for field, value in (("#dilution_pts", "8"), ("#payout_20m", "7500000"), ("#runway_months", "18")):
        d.type(app.locator(field), value, 90)
    d.cap("Lock them before you see any maths.", .5)
    d.click(name("Lock my guesses"), .3)

    app.locator("[data-flow=tick]").first.wait_for()
    d.cap("Three values were unclear. Compare each with its quote.", .8)
    d.scroll(app.get_by_role("heading", name="Needs your eye"), 24)
    for term in ("Instrument", "Participating preferred", "Anti-dilution"):
        d.wait(.9)
        d.click(name(f"Confirm {term}"), .4)
    d.cap("Then read the other quotes in each document.", .2)
    d.scroll(app.get_by_role("heading", name="Your term sheet"), 24)
    d.wait(2.2)
    ticks = app.locator(".doc-tick input")
    d.scroll(ticks.nth(0), 420)
    d.cap("One tick per document.", .6)
    d.click(ticks.nth(0), .5)
    d.scroll(app.get_by_role("heading", name="Your existing SAFE"), 24)
    d.wait(1.6)
    d.click(ticks.nth(1), .1)

    name("See my report").wait_for()
    d.cap("Your guesses, next to the real numbers.", 1)
    d.point(app.locator(".result-value").nth(1), 2.6, below=True)
    d.click(name("See my report"), .3)

    app.locator("[data-page=report]").wait_for()
    d.cap("The unusual clauses cost this founder €693,758.", .4)
    d.point(app.locator("h1 strong"), 3, below=True)

    point = lambda title: app.locator(".point").filter(has=app.get_by_role("heading", name=title, exact=True))
    d.cap("Each open point shows its quote. Decide in one click.", .2)
    d.scroll(point("Participation"), 16)
    d.wait(2.2)
    d.click(point("Participation").get_by_role("button", name="Negotiate"), 1)
    d.scroll(point("Option pool"), 16)
    d.cap("Accepting an unusual clause is refused without a reason.", .6)
    d.click(point("Option pool").get_by_role("button", name="Accept"), .4)
    d.click(point("Option pool").get_by_role("button", name="Save"), 1.8)
    d.type(point("Option pool").locator("textarea"), "A 12% pool fits our hiring plan.", 45)
    d.click(point("Option pool").get_by_role("button", name="Save"), 1)
    d.cap("Your deck and your model disagree? Pick the right one.", .2)
    d.scroll(point("Runway"), 100)
    d.wait(1.4)
    d.click(point("Runway").get_by_role("button", name="Model is right"), 1)

    d.cap("Ask for other terms in your own words.", .2)
    d.scroll(app.get_by_role("heading", name="What if you asked"), 24)
    d.type(app.locator("#wi-q"), QUESTION, 40)
    d.click(app.get_by_role("button", name="Ask", exact=True), .2)
    name("Yes, calculate this").wait_for()
    d.cap("It checks what you meant before it calculates.", .2)
    d.scroll(app.get_by_role("heading", name="What if you asked"), 24)
    d.point(app.get_by_role("heading", name="Is this what you meant?"), 2.4, below=True)
    d.click(name("Yes, calculate this"), .2)
    results = app.get_by_role("region", name="What-if results")
    results.wait_for()
    d.cap("What you would gain or lose at each sale price.", .2)
    d.scroll(results, 140)
    d.point(results.locator("tbody td").nth(3), 3, below=True)

    d.cap("Download the list for your investor or lawyer.", .2)
    d.scroll(app.get_by_role("heading", name="Take it with you"), 160)
    with d.page.expect_download():
        d.click(app.get_by_role("link", name="Download my list"), 1.5)
    d.cap("Not legal or financial advice. You decide.")
    d.wait(max(2.5, LENGTH - (time.time() - d.cues[0][0])))


def vtt(cues: list[tuple[float, str]], start: float, end: float) -> str:
    def ts(s: float) -> str:
        return f"00:{int(s // 60):02d}:{s % 60:06.3f}"
    stops = [t for t, _ in cues[1:]] + [end]
    return "WEBVTT\n\n" + "\n".join(f"{ts(max(0, t - start))} --> {ts(stop - start)}\n{text}\n" for (t, text), stop in zip(cues, stops))


def wait_up():
    for _ in range(120):
        try:
            with urllib.request.urlopen(BASE + "api/health", timeout=2):
                return
        except OSError:
            time.sleep(.5)
    raise SystemExit("server did not start")


def main():
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg must be on PATH")
    env = {k: v for k, v in os.environ.items() if k not in ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY")}
    env["OPENBLAS_NUM_THREADS"] = "1"
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.backend.main:app", "--port", str(PORT), "--log-level", "warning"], cwd=ROOT, env=env)
    tmp = Path(tempfile.mkdtemp(prefix="rc-demo-"))
    try:
        wait_up()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", args=[f"--force-device-scale-factor={SCALE}"])
            page = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE).new_page()
            page.route("**/stage", lambda r: r.fulfill(content_type="text/html", body=STAGE))
            page.goto(BASE + "stage")
            d = Demo(page, tmp)
            d.app.get_by_role("button", name="Try the sample company").wait_for()
            d.wait(1)
            d.start()
            try:
                run_flow(d)
            except Exception:
                page.screenshot(path=str(tmp / "failed.png"))
                print("failed; see", tmp / "failed.png")
                raise
            end = time.time()
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=20)

    OUT.mkdir(parents=True, exist_ok=True)
    start = d.cues[0][0]
    # frames arrive only when something changes: each one is held until the next
    shown = [f for i, f in enumerate(d.frames) if i + 1 == len(d.frames) or d.frames[i + 1][0] > start]
    stops = [t for t, _ in shown[1:]] + [end]
    listing = "".join(f"file '{n}'\nduration {max(stop - max(t, start), .001):.4f}\n" for (t, n), stop in zip(shown, stops))
    (tmp / "frames.txt").write_text(listing + f"file '{shown[-1][1]}'\n", encoding="utf-8")
    mp4 = OUT / "demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "frames.txt", "-vf", "scale=1440:900:flags=lanczos:out_range=tv,fps=30,format=yuv420p",
                    "-t", f"{end - start:.2f}", "-c:v", "libx264", "-preset", "slow", "-crf", "25", "-movflags", "+faststart", "-an", str(mp4)], cwd=tmp, check=True)
    poster = next(t for t, text in d.cues if "€693,758" in text) - start + 2.5
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{poster:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "4", str(OUT / "demo.jpg")], check=True)
    (OUT / "demo.vtt").write_text(vtt(d.cues, start, end), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(d.frames)} frames, {end - start:.1f} s, {mp4.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
