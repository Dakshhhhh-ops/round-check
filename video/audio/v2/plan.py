#!/usr/bin/env python3
"""The v2 sound plan: beat times, music hit points and the SFX cue list, all from ONE source.

Source of times: video/v2/timing.json (written by the narration step) when it exists, else the target times in
video/v2/BEATS.md. Everything downstream (score.py, the SFX track, mix.json) reads plan() so a re-fit is one command.

  python plan.py            -> writes video/v2/sound_map.json and video/sfx_cues.json, prints the plan
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.normpath(os.path.join(HERE, "..", ".."))
TIMING = os.path.join(VIDEO, "v2", "timing.json")
CAPTIONS = os.path.join(VIDEO, "film", "public", "captions", "captions.json")  # word-level times, same clock
FPS = 30

# BEATS.md target times (seconds). Used only until v2/timing.json exists.
TARGET = {"B01": (0, 8), "B02": (8, 17), "B03": (17, 22), "B04": (22, 30), "B05": (30, 40), "B06": (40, 52),
          "B07": (52, 66), "B08": (66, 80), "B09": (80, 94), "B10": (94, 114), "B11": (114, 126),
          "B12": (126, 142), "B13": (142, 154), "B14": (154, 165), "B15": (165, 174)}
ENERGY = {"B01": 2, "B02": 3, "B03": 3, "B04": 2, "B05": 3, "B06": 3, "B07": 3, "B08": 4, "B09": 3, "B10": 4,
          "B11": 2, "B12": 3, "B13": 4, "B14": 5, "B15": 4}


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _words(node, out):
    """Collect every (word, time) pair anywhere under a beat entry, whatever shape timing.json uses."""
    if isinstance(node, dict):
        w = node.get("word") or node.get("text") or node.get("key")
        t = _num(node.get("t", node.get("time", node.get("start"))))
        if isinstance(w, str) and t is not None and len(w.split()) <= 4:
            out.append((w.lower(), t))
        for k, v in node.items():
            if _num(v) is not None and k not in ("start", "end", "t", "time", "duration", "dur") and not k.startswith("_"):
                out.append((k.lower(), float(v)))
            elif isinstance(v, (dict, list)):
                _words(v, out)
    elif isinstance(node, list):
        for v in node:
            _words(v, out)


def load_timing():
    """-> (beats {id: (start, end)}, words {id: [(word, t)]}, source)"""
    if not os.path.exists(TIMING):
        return dict(TARGET), {}, "BEATS.md targets"
    j = json.load(open(TIMING, encoding="utf-8"))
    items = j.get("beats", j.get("scenes", j)) if isinstance(j, dict) else j
    if isinstance(items, dict):
        items = [dict(v, id=k) if isinstance(v, dict) else {"id": k} for k, v in items.items()]
    beats, words = {}, {}
    for it in items:
        if not isinstance(it, dict):
            continue
        bid = str(it.get("id", it.get("beat", ""))).upper()
        m = re.match(r"B?(\d+)", bid)
        if not m:
            continue
        bid = f"B{int(m.group(1)):02d}"
        s = _num(it.get("start", it.get("t0")))
        e = _num(it.get("end", it.get("t1")))
        if e is None and s is not None and _num(it.get("duration")) is not None:
            e = s + float(it["duration"])
        if s is None or e is None:
            continue
        beats[bid] = (s, e)
        w = []
        _words({k: v for k, v in it.items() if k not in ("start", "end", "id", "beat", "duration")}, w)
        words[bid] = w
    if os.path.exists(CAPTIONS):  # every spoken word, so hits can land on words timing.json does not key ("less")
        for c in json.load(open(CAPTIONS, encoding="utf-8")):
            t = c.get("startMs", 0) / 1000
            for b, (s, e) in beats.items():
                if s <= t < e:
                    words[b].append((str(c.get("text", "")).strip().lower(), t))
        for b in words:
            words[b].sort(key=lambda x: x[1])
    missing = [b for b in TARGET if b not in beats]
    if missing:  # shortcut: missing beats keep target times; fine while the script agent fills all 15
        for b in missing:
            beats[b] = TARGET[b]
    return beats, words, f"v2/timing.json ({len(TARGET) - len(missing)}/15 beats)"


def snap(t):
    return round(round(t * FPS) / FPS, 3)


def plan():
    beats, words, source = load_timing()
    S = {b: beats[b][0] for b in beats}
    E = {b: beats[b][1] for b in beats}
    dur = round(E["B15"], 3)

    def at(beat, default_offset, *keys, frac=None):
        """time of the first matching key word in that beat, else start + offset (or start + frac*len)."""
        for k in keys:
            for w, t in words.get(beat, []):
                if k in w:
                    return snap(t)
        if frac is not None:
            return snap(S[beat] + frac * (E[beat] - S[beat]))
        return snap(min(E[beat] - 0.2, S[beat] + default_offset))

    h = {
        "slam": snap(0.5),
        "glass_short": at("B02", 6.0, "less", "short", "stops"),
        "title": at("B03", 0.6, "round check", "round"),
        "trados_zero": at("B04", 4.5, "nothing", "common", "zero"),
        "lock": at("B06", 8.5, "locks", "lock"),
        "reveal": at("B08", 0.0, "reveal"),
        "whatif_drop": snap(S["B10"]),
        "warning": at("B11", 3.0, "cuts", "warns", "instruction"),
        "zero_cost": at("B12", 13.0, "€0", "zero", "free"),
        "recap": snap(S["B14"]),
        "recap_last": snap(E["B14"] - 1.8),
        "swell": snap(S["B15"]),
        "end_card": snap(max(S["B15"], E["B15"] - 3.0)),
    }
    # the reveal hit lands on the beat start (reveal cards appear) unless a key word says otherwise
    sections = [{"id": b, "start": round(S[b], 3), "end": round(E[b], 3), "energy": ENERGY[b]} for b in TARGET]

    C = []  # SFX cue list: (t, sfx, db, align)
    def cue(t, sfx, db, align="peak"):
        C.append({"t": snap(t), "sfx": sfx, "db": db, "align": align})

    cue(h["slam"], "impact", -6); cue(h["slam"] + 0.15, "glass_shatter", -12); cue(h["slam"] + 1.2, "pour", -15, "start")
    cue(S["B02"], "pour_wipe", -12)                                  # pour wipe into the waterfall
    cue(at("B02", 2.0, "guessed", "seven"), "ui_tick", -14)          # amber guess line appears
    cue(h["glass_short"], "impact", -8)                              # her glass stops short
    cue(h["glass_short"] + 0.8, "ui_tick", -14)                      # chip: maths €6.68M
    cue(S["B03"], "pour_wipe", -13); cue(h["title"], "shimmer", -16, "start"); cue(h["title"] + 0.9, "hit", -10)
    cue(S["B04"], "whoosh", -14); cue(at("B04", 1.2, "sixty", "60", "sale"), "hit", -10)
    cue(h["trados_zero"], "impact", -9)
    cue(S["B05"], "pour_wipe", -12); cue(S["B05"] + 1.5, "whoosh_heavy", -15)  # tilted frame flies in
    cue(at("B05", 5.0, "loads", "sample"), "click", -12)
    cue(S["B06"], "whoosh", -15)
    for k in range(3):
        cue(at("B06", 2.5 + 2.0 * k), "ui_tick", -14)                # three guesses typed
    cue(h["lock"], "lock_click", -8); cue(h["lock"] + 0.12, "ping", -16)
    cue(S["B07"], "pour_wipe", -13); cue(at("B07", 3.5, "quote"), "scan", -14, "start")
    cue(at("B07", 6.5, "word for word", "word"), "ui_tick", -13); cue(at("B07", 10.5, "confirms", "confirm"), "click", -11)
    cue(h["reveal"], "impact", -6); cue(h["reveal"] + 4.0, "whoosh", -15)  # 3D bar splits guess vs maths
    cue(S["B09"], "pour_wipe", -13); cue(at("B09", 2.5, "deck"), "ui_tick", -13); cue(at("B09", 8.0, "clause"), "ui_tick", -13)
    cue(at("B09", 11.5, "reason"), "click", -12)
    cue(S["B10"], "whoosh_heavy", -10)                               # the what-if drop
    cue(at("B10", 2.5, "what if"), "ui_tick", -14); cue(at("B10", 8.0, "scenarios"), "shimmer", -17, "start")
    cue(at("B10", 11.5, "confirms"), "click", -11); cue(at("B10", 15.0, "maths runs", "runs"), "hit", -12)
    cue(S["B11"], "whoosh", -15)
    cue(h["warning"] - 0.1, "glitch", -10, "start"); cue(h["warning"], "warning_sting", -7)
    cue(at("B11", 8.5, "1.5"), "click", -12)
    cue(S["B12"], "whoosh_heavy", -12)
    for k in range(5):                                               # pipeline nodes light up in turn
        cue(S["B12"] + 1.5 + k * 2.2, "ui_tick", -15)
    cue(h["zero_cost"], "hit", -9)
    cue(S["B13"], "pour_wipe", -13); cue(S["B13"] + 1.5, "shimmer", -17, "start"); cue(E["B13"] - 1.5, "hit", -11)
    cue(h["recap"], "impact", -8)
    for k in range(1, 4):
        cue(h["recap"] + k * (h["recap_last"] - h["recap"]) / 4, "flash", -14)
    cue(h["recap_last"], "impact", -7)                               # strongest number lands
    cue(h["swell"], "pour", -14, "start"); cue(h["end_card"], "chime", -12); cue(h["end_card"], "hit", -11)

    return {"source": source, "duration": dur, "sections": sections, "hits": h,
            "cues": sorted(C, key=lambda c: c["t"])}


def write_all(p=None):
    p = p or plan()
    sm = {"duration": p["duration"], "source": p["source"],
          "beats": [{"t": s["start"], "energy": s["energy"], "name": s["id"]} for s in p["sections"]],
          "hits": {"glass_short": p["hits"]["glass_short"], "reveal": p["hits"]["reveal"],
                   "whatif_drop": p["hits"]["whatif_drop"], "recap": p["hits"]["recap"], "swell": p["hits"]["swell"]},
          "silence": [round(p["hits"]["warning"] - 1.0, 3), p["hits"]["warning"]]}
    json.dump(sm, open(os.path.join(VIDEO, "v2", "sound_map.json"), "w"), indent=1)
    json.dump({"duration": p["duration"], "dir": "audio/v2/sfx", "source": p["source"], "cues": p["cues"]},
              open(os.path.join(VIDEO, "sfx_cues.json"), "w"), indent=1)
    return p


if __name__ == "__main__":
    p = write_all()
    print(f"source: {p['source']}  duration {p['duration']}s  {len(p['cues'])} cues")
    for k, v in p["hits"].items():
        print(f"  {k:12s} {v:7.2f}s  {int(v // 60)}:{v % 60:05.2f}")
