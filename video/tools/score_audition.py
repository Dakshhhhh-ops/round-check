"""Score narrator auditions: Whisper match (from tts_takes report.json), pitch range (semitones, p5-p95 of voiced
f0), words per minute. Picks the best and copies its reference to refs/narrator.wav.

    python tools/score_audition.py narration/audition holdfast bagautopsy
"""
import json
import shutil
import sys
from pathlib import Path

import librosa
import numpy as np

V = Path(__file__).resolve().parent.parent


def main():
    root, names = V / sys.argv[1], sys.argv[2:]
    lines = {ln["id"]: ln for ln in json.loads((root.parent / "audition.json").read_text(encoding="utf-8"))}
    rows = []
    for n in names:
        rep = json.loads((root / n / "report.json").read_text())
        st, wpm, match = [], [], []
        for lid, r in rep.items():
            y, sr = librosa.load(root / n / f"{lid}.wav", sr=16000)
            f0, voiced, _ = librosa.pyin(y, fmin=60, fmax=400, sr=sr)
            f0 = f0[voiced & np.isfinite(f0)]
            st.append(12 * np.log2(np.percentile(f0, 95) / np.percentile(f0, 5)))
            yt, _ = librosa.effects.trim(y, top_db=35)
            wpm.append(len(lines[lid].get("spoken", lines[lid]["caption"]).split()) / (len(yt) / sr / 60))
            match.append(r["score"])
        rows.append({"voice": n, "match": round(min(match), 3), "pitch_range_st": round(float(np.mean(st)), 1),
                     "wpm": round(float(np.mean(wpm))), "median_f0_hz": None})
    # score: match must be >= 0.95; then pitch range (liveliness), then wpm closest to 150
    ok = [r for r in rows if r["match"] >= 0.95] or rows
    best = max(ok, key=lambda r: (r["pitch_range_st"] - abs(r["wpm"] - 150) / 10, r["match"]))
    (root / "RESULTS.json").write_text(json.dumps({"rows": rows, "pick": best["voice"]}, indent=1))
    shutil.copy(V / "refs" / f"cand_{best['voice']}.wav", V / "refs" / "narrator.wav")
    for r in rows:
        print(r)
    print("pick:", best["voice"])


if __name__ == "__main__":
    main()
