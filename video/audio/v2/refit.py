#!/usr/bin/env python3
"""One-command re-fit of the v2 sound to the narration's real times.

  python audio/v2/refit.py            (from video/ or anywhere)

Reads v2/timing.json (falls back to BEATS.md targets), then rebuilds:
  v2/sound_map.json, sfx_cues.json, audio/v2/sfx_track.wav (peaks on cue frames),
  audio/v2/music_edit.wav (the winning score re-composed so every section and hit lands on a downbeat),
  mix.json (duration and music end updated). Add --all to re-compose every candidate, --mix to also run mix.py.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan as PL  # noqa: E402

WINNER = "C"
SKILL = os.path.expanduser("~/.claude/skills/hackathon-video/scripts")
VIDEO = PL.VIDEO


def sh(*a):
    subprocess.run([sys.executable, *a], cwd=VIDEO, check=True)


def main():
    p = PL.write_all()
    print(f"timing source: {p['source']}  duration {p['duration']}s  {len(p['cues'])} cues")
    if not os.path.exists(os.path.join(HERE, "sfx", "warning_sting.wav")):
        sh(os.path.join(HERE, "sfx_kit.py"))
    sh(os.path.join(SKILL, "sfx_synth.py"), "track", "sfx_cues.json", "audio/v2/sfx_track.wav")
    variants = ["A", "B", "C"] if "--all" in sys.argv else [WINNER]
    for v in variants:
        sh(os.path.join(HERE, "score.py"), v, *(["--edit"] if v == WINNER else []))
    mp = os.path.join(VIDEO, "mix.json")
    m = json.load(open(mp))
    m["duration"] = p["duration"]
    m["music"][0]["end"] = p["duration"]
    json.dump(m, open(mp, "w"), indent=1)
    for k, v in p["hits"].items():
        print(f"  {k:12s} {int(v // 60)}:{v % 60:05.2f}")
    if "--mix" in sys.argv:
        sh(os.path.join(SKILL, "mix.py"), "mix.json")


if __name__ == "__main__":
    main()
