"""Per-line delivery check for the v2 narration: words/min while speaking, pitch range (semitones), Whisper match.

    C:/Users/daksh/venvs/tts/Scripts/python.exe video/v2/voice_check.py   (after tts_takes.py)
"""
import json, re, sys
from pathlib import Path
import numpy as np, librosa

V = Path(__file__).resolve().parent.parent
lines = json.loads((V / "narration.json").read_text(encoding="utf-8"))
rep = json.loads((V / "narration/takes/report.json").read_text(encoding="utf-8"))
rows, tw, tt, allf0 = [], 0, 0.0, []
for ln in lines:
    y, sr = librosa.load(V / "narration/takes" / f"{ln['id']}.wav", sr=24000)
    yt, _ = librosa.effects.trim(y, top_db=35)
    dur = len(yt) / sr
    n = len(ln.get("spoken", ln["caption"]).replace("-", " ").split())
    f0, vf, _ = librosa.pyin(yt, fmin=60, fmax=400, sr=sr)
    f0 = f0[vf & ~np.isnan(f0)]
    allf0.append(f0)
    rng = 12 * np.log2(np.percentile(f0, 95) / np.percentile(f0, 5)) if len(f0) > 10 else 0
    tw, tt = tw + n, tt + dur
    rows.append({"id": ln["id"], "dur": round(dur, 2), "wpm": round(60 * n / dur), "semitones": round(float(rng), 1),
                 "match": rep[ln["id"]].get("score_num", rep[ln["id"]]["score"]), "heard": rep[ln["id"]]["heard"].strip()})
    flag = " <" if rows[-1]["match"] < 0.97 or not 125 <= rows[-1]["wpm"] <= 170 or rng < 6 else ""
    print(f"{ln['id']:6} {dur:5.2f}s {rows[-1]['wpm']:4d} wpm {rng:5.1f} st  match {rows[-1]['match']:.3f}{flag}")
f = np.concatenate(allf0)
tot = {"words": tw, "speech_s": round(tt, 1), "wpm_speaking": round(60 * tw / tt), "semitones_p5_p95": round(float(12 * np.log2(np.percentile(f, 95) / np.percentile(f, 5))), 1),
       "median_hz": round(float(np.median(f)))}
print(tot)
(V / "v2/voice_check.json").write_text(json.dumps({"total": tot, "lines": rows}, indent=1), encoding="utf-8")
