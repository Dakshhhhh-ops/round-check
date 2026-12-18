"""Builds the architecture diagram, Devpost cover and thumbnail as SVG, then PNG via Playwright.

Run: python docs/img/make_images.py   (needs `pip install playwright`; uses installed Edge, else `playwright install chromium`)
Payout numbers on the cover come from roundcheck.maths on the synthetic sample company.
"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

PRIMARY, BG, SECOND, TEXT = "#2F5D8A", "#FAFAF7", "#EEF1F4", "#1F2933"
MUTED, LINE = "#52606D", "#C9D3DD"
LLM_FILL, LLM_EDGE, LLM_TEXT = "#FFF4E2", "#C27A0E", "#8A5300"
DEMO_GUESS_20M = 7.5e6  # demo guesses: 8 pts dilution / EUR 7.5M at 20M / 18 months
FONT = "'Segoe UI', Inter, 'Helvetica Neue', Arial, sans-serif"


def t(x, y, s, size=22, color=TEXT, weight=400, anchor="start", italic=False):
    st = ' font-style="italic"' if italic else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}"{st}>{escape(s)}</text>')


def lines(x, y, rows, size=22, gap=None, color=TEXT, weight=400):
    gap = gap or round(size * 1.38)
    out = []
    for r in rows:  # an empty row is a half-height spacer
        if r:
            out.append(t(x, y, r, size, color, weight))
        y += gap if r else gap // 2
    return "".join(out)


def rect(x, y, w, h, fill="#fff", stroke=LINE, sw=2, rx=14, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def arrow(points, color=MUTED, sw=3, halo=False):
    p = " ".join(f"{a},{b}" for a, b in points)
    under = f'<polyline points="{p}" fill="none" stroke="{BG}" stroke-width="{sw + 12}"/>' if halo else ""
    return under + (f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{sw}" '
                    f'stroke-linejoin="round" marker-end="url(#ah)"/>')


def badge(x, y, label, fill, color="#fff", size=17):
    w = round(len(label) * size * 0.62) + 22
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{size + 13}" rx="{(size + 13) / 2}" fill="{fill}"/>'
            + t(x + w / 2, y + size + 3, label, size, color, 700, "middle"))


def person(cx, cy, color="#fff", s=1.0):
    return (f'<circle cx="{cx}" cy="{cy - 9 * s}" r="{7 * s}" fill="{color}"/>'
            f'<path d="M{cx - 13 * s},{cy + 14 * s} a{13 * s},{12 * s} 0 0 1 {26 * s},0 z" fill="{color}"/>')


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="{FONT}"><defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" '
            f'markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
            f'fill="{MUTED}"/></marker></defs><rect width="{w}" height="{h}" fill="{BG}"/>{body}</svg>')


# ------------------------------------------------------------------ architecture
def code_box(x, y, w, h, title, rows, tag="code", size=21):
    return (rect(x, y, w, h) + t(x + 24, y + 44, title, 27, PRIMARY, 700)
            + (badge(x + w - 24 - (len(tag) * 16 * 0.62 + 22), y + 20, tag, SECOND, PRIMARY, 16) if tag else "")
            + lines(x + 24, y + 86, rows, size))


def architecture() -> str:
    b = []
    b.append(t(60, 78, "Round Check: how it works", 44, TEXT, 700))
    b.append(t(60, 122, "One AI step reads the documents. Plain Python does every number. "
                        "The founder checks, then decides.", 24, MUTED))
    # legend
    lx, ly = 1290, 46
    b.append(rect(lx, ly, 34, 26, LLM_FILL, LLM_EDGE, 2.5, 6) + t(lx + 46, ly + 21, "Uses an LLM (extraction only)", 20))
    b.append(rect(lx, ly + 40, 34, 26, "#fff", LINE, 2.5, 6) + t(lx + 46, ly + 61, "Deterministic Python, no LLM", 20))
    b.append(rect(lx, ly + 80, 34, 26, PRIMARY, PRIMARY, 2, 6) + t(lx + 46, ly + 101, "Founder: a human decides", 20))

    top, bot = 200, 668
    # 1 inputs
    b.append(t(60, top - 14, "INPUTS", 18, MUTED, 700))
    docs = [("Term sheet or SAFE", "PDF / DOCX"), ("Financial model", "XLSX"),
            ("Pitch deck", "PDF, optional"), ("Cap table", "CSV")]
    for i, (name, kind) in enumerate(docs):
        y = top + i * 98
        b.append(rect(60, y, 300, 82, "#fff", LINE, 2, 10))
        b.append(f'<path d="M80,{y + 16} h26 l10,10 v40 h-36 z" fill="{SECOND}" stroke="{PRIMARY}" stroke-width="2"/>')
        b.append(t(132, y + 36, name, 22, TEXT, 600) + t(132, y + 64, kind, 19, MUTED))
    for i in range(4):
        y = top + i * 98 + 41
        b.append(f'<line x1="360" y1="{y}" x2="392" y2="{y}" stroke="{MUTED}" stroke-width="3"/>')
    b.append(f'<line x1="392" y1="{top + 41}" x2="392" y2="{top + 335}" stroke="{MUTED}" stroke-width="3"/>')
    b.append(arrow([(392, top + 188), (424, top + 188)]))

    # 2 parse
    b.append(code_box(430, top, 300, 380, "Parse", [
        "PDF / DOCX", "→ text, page by page", "",
        "XLSX → label search:", "cash, burn, ARR, MRR,", "headcount, each with", "its cell reference", "",
        "CSV → holders"]))
    b.append(arrow([(730, top + 120), (796, top + 120)]))
    b.append(t(763, top + 104, "text", 17, MUTED, 400, "middle"))

    # 3 LLM extraction
    x3, w3 = 802, 500
    b.append(rect(x3, top, w3, 380, LLM_FILL, LLM_EDGE, 3))
    b.append(t(x3 + 24, top + 44, "LLM extraction", 27, LLM_TEXT, 700) + badge(x3 + w3 - 92, top + 18, "LLM", LLM_EDGE))
    b.append(lines(x3 + 24, top + 84, ["Terms from the term sheet or SAFE,", "claims from the deck. Each comes",
                                       "back as JSON with a quote and page."], 21))
    b.append(t(x3 + 24, top + 190, "Free models, first one that answers:", 21, TEXT, 600))
    chain = [("Groq", "openai/gpt-oss-120b"), ("Gemini", "gemini-2.5-flash-lite"),
             ("OpenRouter", "google/gemma-4-31b-it:free"), ("Ollama, local", "qwen3:4b")]
    for i, (prov, model) in enumerate(chain):
        y = top + 226 + i * 37
        b.append(f'<circle cx="{x3 + 38}" cy="{y - 7}" r="13" fill="{LLM_EDGE}"/>' + t(x3 + 38, y - 1, str(i + 1), 16, "#fff", 700, "middle"))
        b.append(t(x3 + 62, y, prov, 20, TEXT, 600) + t(x3 + 214, y, model, 20, LLM_TEXT))
    b.append(arrow([(x3 + w3, top + 150), (1366, top + 150)]))
    # follow-up loop: grounding check (x = 1372) -> LLM, at most once per document, answers checked again
    b.append(f'<polyline points="1372,{top + 356} {x3 + w3 + 6},{top + 356}" fill="none" stroke="{LLM_EDGE}" '
             f'stroke-width="3" stroke-dasharray="8 6" marker-end="url(#ah)"/>')
    b.append(t(x3 + 24, top + 362, "← follow-up: at most 1 call, answers re-checked", 18, LLM_TEXT, 700))

    # 4 grounding checks
    x4, w4 = 1372, 488
    b.append(code_box(x4, top, w4, 380, "Grounding check", [], "code"))
    checks = [("The quote must appear verbatim", "on its page, or it is dropped"),
              ("The value must match the quote,", "or it is re-read from the quote"),
              ("Dropped or usually-stated keys", "missing: ONE follow-up LLM call"),
              ("Regex fallback fills anything", "missing; else it shows “not found”")]
    for i, (a, c) in enumerate(checks):
        y = top + 84 + i * 74
        b.append(f'<circle cx="{x4 + 40}" cy="{y + 6}" r="15" fill="{PRIMARY}"/>' + t(x4 + 40, y + 12, str(i + 1), 17, "#fff", 700, "middle"))
        b.append(lines(x4 + 68, y + 12, [a, c], 21))

    # bus back to the founder gate, and parse -> engines
    bus_y = 622
    b.append(arrow([(x4 + w4 / 2, top + 380), (x4 + w4 / 2, bus_y), (230, bus_y), (230, bot - 6)]))
    b.append(t(1100, bus_y - 12, "terms and deck claims, each with a quote and page", 19, MUTED, 400, "middle"))
    b.append(arrow([(580, top + 380), (580, bot - 6)], halo=True))
    b.append(t(592, bus_y + 30, "model facts + cap table (no LLM)", 18, MUTED))

    # 5 founder gate
    def gate(x, w, n, title, rows):
        g = rect(x, bot, w, 330, PRIMARY, PRIMARY, 2) + person(x + 40, bot + 44)
        g += t(x + 66, bot + 40, n, 18, "#D6E2EE", 700) + t(x + 66, bot + 70, title, 25, "#fff", 700)
        return g + lines(x + 24, bot + 120, rows, 20, 28, "#fff")

    b.append(gate(60, 340, "FOUNDER GATE", "Guess, then confirm", [
        "Lock your guesses first:", "dilution, payout at a €20M", "exit, runway bought", "",
        "Compare values with quotes:", "one tick per document, plus", "one per uncertain term that", "moves a number."]))
    b.append(arrow([(400, bot + 165), (454, bot + 165)]))

    # 6 engines
    xe, we = 460, 760
    b.append(rect(xe, bot, we, 330, SECOND, LINE, 2))
    b.append(t(xe + 24, bot + 40, "Engines: plain Python, same input gives the same output", 22, PRIMARY, 700))
    eng = [("Maths", ["SAFE conversion", "Option-pool top-up", "Payout waterfall", "at 5 exit values",
                      "Runway = (cash +", "raise) / burn"]),
           ("Reconciler", ["Deck claims vs", "model cells:", "ARR, cash, raise,", "headcount, runway", "5% tolerance"]),
           ("Clause compare", ["Each term vs a", "public standard", "(YC post-money", "SAFE, common seed", "terms), with links"])]
    for i, (name, rows) in enumerate(eng):
        x = xe + 20 + i * 245
        b.append(rect(x, bot + 62, 230, 250, "#fff", LINE, 2, 10) + t(x + 18, bot + 98, name, 23, PRIMARY, 700))
        b.append(lines(x + 18, bot + 134, rows, 19, 27))
    b.append(arrow([(xe + we, bot + 165), (1274, bot + 165)]))

    # 7 open points
    b.append(gate(1280, 330, "FOUNDER DECIDES", "Open points", [
        "Report comes first; decide", "each conflict and clause", "now or later, one click.", "", "Reason required to accept", "a non-standard clause or", "say the deck is right."]))
    b.append(arrow([(1610, bot + 165), (1654, bot + 165)]))

    # 8 report
    b.append(code_box(1660, bot, 200, 330, "Report", [
        "Guess vs maths", "", "Negotiate list", "(.md)", "", "Decision log", "(.json)", "", "AI call and", "token log"],
        "", 19))
    b.append(t(60, 1048, "Not legal or financial advice. Round Check states facts and shows its sources; "
                         "it never tells the founder what to do.", 19, MUTED))
    return svg(1920, 1080, "".join(b))


# ------------------------------------------------------------------ cover / thumbnail
def sample_payouts():
    """Founder A's payouts on the sample, in the app's call order (cap-only pass, then a re-run
    with that round price so the SAFE discount is tested; on the sample one re-run is already the fixed point)."""
    from roundcheck import maths
    from roundcheck.types import Holder
    cap = [Holder("Founder A", "common", 4.5e6), Holder("Founder B", "common", 4.5e6), Holder("ESOP", "pool", 1e6)]
    safes = [("Angel 1", 250_000, 6e6, 0.2)]

    def run(price):
        return maths.priced_round(maths.convert_post_money_safes(cap, safes, price).post, 8e6, 2e6, 0.12, 1.0, True, 3.0)

    rnd = run(run(None).price_per_share)
    exits = [2e6, 5e6, 10e6, 20e6, 50e6]  # the app's exit values (flow.EXITS)
    return exits, [row["Founder A"] for row in maths.waterfall_table(rnd.post, exits)], rnd.ownership_after["Founder A"]


def chart(x, y, w, h, s, exits, pays, guess):
    """Bar chart of one founder's payout per exit, with the guess as a dashed line on the EUR 20M bar."""
    top = max(pays) * 1.1
    sy = lambda v: y + h - v / top * h
    slot = w / len(exits)
    bw = slot * 0.64
    o = [f'<line x1="{x}" y1="{y + h}" x2="{x + w}" y2="{y + h}" stroke="{MUTED}" stroke-width="{2 * s}"/>']
    for i, (e, v) in enumerate(zip(exits, pays)):
        cx = x + slot * (i + 0.5)
        hit = e == 20e6
        o.append(f'<rect x="{cx - bw / 2}" y="{sy(v)}" width="{bw}" height="{y + h - sy(v)}" rx="{4 * s}" '
                 f'fill="{PRIMARY if hit else "#A9BED3"}"/>')
        o.append(t(cx, y + h + 34 * s, f"€{e / 1e6:g}M", 24 * s, TEXT, 600, "middle"))
        lab = "€0" if v < 1 else f"€{v / 1e6:.1f}M"
        if hit:
            o.append(t(cx, sy(v) + 30 * s, lab, 22 * s, "#fff", 700, "middle"))
            gy = sy(guess)
            o.append(f'<line x1="{cx - bw * 0.6}" y1="{gy}" x2="{cx + bw * 0.6}" y2="{gy}" stroke="{LLM_EDGE}" '
                     f'stroke-width="{4 * s}" stroke-dasharray="{9 * s} {6 * s}"/>')
            o.append(t(cx, gy - 12 * s, "your guess", 20 * s, LLM_TEXT, 700, "middle"))
        else:
            o.append(t(cx, sy(v) - 12 * s, lab, 21 * s, MUTED, 600, "middle"))
    return "".join(o)


def gap_panel(x, y, w, s, guess, maths):
    """Guess vs maths at a EUR 20M exit as two bars and the gap."""
    bar_w = w - 10 * s
    o = [t(x, y, "At a €20M exit", 26 * s, TEXT, 700)]
    for i, (name, v, col, tc) in enumerate([("Your guess", guess, LLM_EDGE, LLM_TEXT), ("The maths", maths, PRIMARY, PRIMARY)]):
        yy = y + 52 * s + i * 92 * s
        o.append(t(x, yy, name, 21 * s, MUTED, 600) + t(x + w, yy, f"€{v / 1e6:.1f}M", 24 * s, tc, 700, "end"))
        o.append(f'<rect x="{x}" y="{yy + 14 * s}" width="{bar_w * v / guess}" height="{28 * s}" rx="{4 * s}" fill="{col}"/>')
    yy = y + 268 * s
    o.append(f'<line x1="{x}" y1="{yy - 50 * s}" x2="{x + w}" y2="{yy - 50 * s}" stroke="{LINE}" stroke-width="{2 * s}"/>')
    o.append(t(x, yy + 10 * s, f"€{(guess - maths) / 1e6:.1f}M", 60 * s, TEXT, 800))
    o.append(t(x, yy + 48 * s, "less than the guess", 22 * s, MUTED, 600))
    return "".join(o)


def cover(w, h, exits, pays) -> str:
    guess = DEMO_GUESS_20M  # the demo guess locked at gate 1 (video and app walkthrough)
    if w >= 1000:
        b = [t(90, 150, "Round Check", 104, TEXT, 800),
             t(94, 222, "See what this round really buys you before you sign.", 42, PRIMARY, 600),
             t(94, 276, "Guess first. Then the maths: dilution, payout at each exit, runway.", 26, MUTED),
             rect(90, 330, w - 180, h - 420, "#fff", LINE, 2, 22),
             t(130, 390, "Founder A's payout at each exit value", 28, TEXT, 700),
             t(130, 426, "After a 1x participating preference with a 3x cap and a 12% pool top-up", 21, MUTED),
             chart(140, 470, 760, 340, 1.0, exits, pays, guess),
             f'<line x1="960" y1="370" x2="960" y2="870" stroke="{LINE}" stroke-width="2"/>',
             gap_panel(1010, 410, 350, 1.0, guess, pays[3]),
             t(w - 90, h - 40, "Numbers from the synthetic sample company in the app", 19, MUTED, 400, "end")]
    else:
        s = 0.6
        b = [t(32, 68, "Round Check", 56, TEXT, 800),
             t(34, 108, "See what this round really buys you", 24, PRIMARY, 600),
             t(34, 138, "before you sign.", 24, PRIMARY, 600),
             rect(24, 166, w - 48, h - 190, "#fff", LINE, 2, 14),
             t(44, 200, "Founder A's payout at each exit", 17, TEXT, 700),
             chart(44, 228, 330, 172, s, exits, pays, guess),
             f'<line x1="398" y1="188" x2="398" y2="436" stroke="{LINE}" stroke-width="2"/>',
             gap_panel(418, 206, 180, 0.72, guess, pays[3])]
    return svg(w, h, "".join(b))


def render(pairs):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            br = p.chromium.launch()
        except Exception:
            br = p.chromium.launch(channel="msedge")
        for svg_text, out, (w, h) in pairs:
            pg = br.new_page(viewport={"width": w, "height": h})
            pg.set_content(f'<html><body style="margin:0">{svg_text}</body></html>')
            pg.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": w, "height": h})
            pg.close()
        br.close()


if __name__ == "__main__":
    exits, pays, own_a = sample_payouts()
    assert pays[0] == 0 and abs(pays[3] - 6_677_419) < 1, pays  # matches sample/gold.json founder_a_at_20m
    assert abs(own_a - 0.324332) < 1e-6, own_a  # gold.json founder_a_after_round
    print("Founder A payouts:", {f"{e / 1e6:g}M": round(v) for e, v in zip(exits, pays)}, f"ownership {own_a:.4%}")
    arch = architecture()
    (HERE / "architecture.svg").write_text(arch, encoding="utf-8")
    render([(arch, HERE / "architecture.png", (1920, 1080)),
            (cover(1500, 1000, exits, pays), HERE / "cover.png", (1500, 1000)),
            (cover(640, 480, exits, pays), HERE / "thumbnail.png", (640, 480))])
    print("wrote", *(p.name for p in HERE.glob("*.png")), "architecture.svg")
