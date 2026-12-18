"""Move SFX cues, music sections and the mix length to the new film timing. Run from video/ after make_timing.py.

Reads v2/timing.json (beats) and film/film.json (scene order). Writes audio/v3/sfx_cues.json,
audio/v3/music_plan.json and mix.json. Levels stay as tuned in the v3 mix.
"""
import json

load = lambda p: json.load(open(p, encoding="utf-8"))
timing, film = load("v2/timing.json"), load("film/film.json")
beats = {b["id"]: b for b in timing["beats"]}
dur = timing["duration"]


def word_at(beat, word):
    for w in beats[beat]["key_words"]:
        if w["word"].lower().startswith(word):
            return w["t"]
    raise SystemExit(f"{beat}: key word {word!r} missing from timing.json")


# few whooshes: only where the camera leaves one sheet for another, and never the same sound twice in a row nearby
WHOOSH = {("S01", "S03"): ("paper_whoosh_long", .1, -18), ("S04", "S05"): ("paper_whoosh", .25, -22),
          ("S11P", "S12"): ("paper_whoosh", .2, -22), ("S13", "S15"): ("paper_whoosh_long", .1, -18)}
cues = []
for a, b in zip(film["scenes"], film["scenes"][1:]):
    if (a["id"], b["id"]) in WHOOSH:
        sfx, lag, db = WHOOSH[a["id"], b["id"]]
        cues.append({"sfx": sfx, "t": round(beats[b["beats"][0]]["start"] + lag, 3), "db": db})
assert len(cues) == len(WHOOSH), "a scene id in WHOOSH is gone from film.json"
cues += [{"sfx": "ink_stamp", "t": round(word_at("B04", "nothing"), 3), "db": -8},
         {"sfx": "ink_stamp", "t": round(word_at("B06", "locked") + 8 / 30, 3), "db": -14},
         {"sfx": "bell_toll_far", "t": round(dur - 2.2, 3), "db": -16}]
assert all(0 <= c["t"] < dur for c in cues)

plan = load("audio/v3/music_plan.json")
at = {"intro": ("B01", "question, guess vs terms"), "myth": ("B03", "title, Trados"),
      "voyage": ("B05", "one click, guesses, unclear terms"), "cloud_lift": ("B08", "the reveal, the cost headline"),
      "voyage_b": ("B10", "what-if agent, decisions, list"), "hood": ("B12", "under the hood"),
      "proof": ("B13", "held-out results"), "close": ("B15", "callback and end card")}
for s in plan["sections"]:
    beat, what = at[s["name"]]
    s.update(target=round(beats[beat]["start"], 2), scene=f"{beat}: {what}")
plan["end"] = dur
plan["events"]["final_pluck"] = round(dur - 4.23, 2)

mix = load("mix.json")
mix["duration"] = mix["music"][0]["end"] = dur
for p, d in [("audio/v3/sfx_cues.json", {"dir": "audio/v3/sfx", "duration": dur, "cues": cues}),
             ("audio/v3/music_plan.json", plan), ("mix.json", mix)]:
    json.dump(d, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(len(cues), "cues, film", dur, "s")
