#!/usr/bin/env python3
"""Round Check score, composed in code (numpy/scipy only, nothing sampled or licensed).

  python compose.py candidates        -> candidates/composed_A.wav, _B.wav, _C.wav from ../sound_map.json

Struck-glass bells (2-operator FM, inharmonic ratio) + warm sine pad + an optional brushed pulse. The film's energy
map (sound_map.json) drives density per section: energy 1 = pad only, 2 = pad + sparse bells, 3 = arpeggio,
4 = arpeggio + pulse, 5 = everything + the rising three-note motif. Each section starts on a bar line with the tempo
nudged (<= 5 %) so section starts land on the map's times. After the voice-first timeline exists, re-run with the
real times written into sound_map.json.
"""
import json
import os
import sys

import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(7)

# variants: (bpm, progression as root midi + quality, bell FM ratio)
VARIANTS = {
    "A": (92, [(57, "m"), (53, "M"), (48, "M"), (55, "M")], 3.5),   # Am F C G
    "B": (88, [(50, "m"), (46, "M"), (53, "M"), (48, "M")], 2.76),  # Dm Bb F C
    "C": (96, [(52, "m"), (48, "M"), (55, "M"), (50, "M")], 4.1),   # Em C G D
}


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def chord(root, q):
    return [root, root + (3 if q == "m" else 4), root + 7]


def bell(f, dur, ratio, amp):
    t = np.arange(int(dur * SR)) / SR
    idx = 2.2 * np.exp(-t * 3.0)
    s = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * ratio * t)) * np.exp(-t * 1.6)
    s += 0.25 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 4)  # glassy upper partial
    a = np.minimum(1, t / 0.004)
    return amp * s * a


def pad(freqs, dur, amp):
    t = np.arange(int(dur * SR)) / SR
    s = sum(np.sin(2 * np.pi * f * (1 + d) * t) for f in freqs for d in (-0.002, 0.002))
    env = np.minimum(1, t / 0.8) * np.minimum(1, (dur - t) / 0.8)
    return amp * s * env / (2 * len(freqs))


def brush(dur, amp):
    n = int(dur * SR)
    s = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 18)
    return amp * sosfilt(butter(2, [2500, 9000], "band", fs=SR, output="sos"), s)


def add(buf, x, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    x = x[: len(buf) - i]
    buf[i:i + len(x)] += x


def render(variant, smap):
    bpm0, prog, ratio = VARIANTS[variant]
    D = smap["duration"]
    beats = sorted(smap["beats"], key=lambda b: b["t"])
    L = np.zeros(int((D + 3) * SR))
    R = np.zeros_like(L)
    bar_i = 0
    for k, b in enumerate(beats):
        t0, t1 = b["t"], (beats[k + 1]["t"] if k + 1 < len(beats) else D + 2)
        e = b["energy"]
        bar0 = 4 * 60 / bpm0
        nbars = max(1, round((t1 - t0) / bar0))
        bar = (t1 - t0) / nbars  # nudged so the next section starts on a bar line
        minor_only = e == 1
        for j in range(nbars):
            root, q = prog[(bar_i + j) % len(prog)] if not minor_only else prog[0]
            notes = chord(root, q)
            ts = t0 + j * bar
            p = pad([hz(n - 12) for n in notes], bar + 0.9, 0.16 if e > 1 else 0.12)
            add(L, p, ts); add(R, p, ts)
            beat = bar / 4
            if e >= 2:
                for s_, n in ((0, notes[0] + 12), (2, notes[2] + 12)) if e == 2 else \
                        [(i, notes[i % 3] + 12 + 12 * (i // 3)) for i in range(4)] + [(i + 0.5, notes[(i + 1) % 3] + 12) for i in range(4) if e >= 3]:
                    if e == 3 and s_ % 1:
                        continue
                    x = bell(hz(n), 2.2, ratio, 0.09 if e < 4 else 0.08)
                    pan = 0.5 + 0.3 * np.sin(n)
                    add(L, x * (1 - pan) * 2, ts + s_ * beat); add(R, x * pan * 2, ts + s_ * beat)
            if e >= 4:
                for i in range(8):
                    x = brush(0.2, 0.05 if i % 2 else 0.03)
                    add(L, x, ts + i * beat / 2); add(R, x, ts + i * beat / 2)
            if e == 5 and j % 2 == 0:  # the rising three-note motif
                for i, n in enumerate((notes[0] + 24, notes[1] + 24, notes[2] + 24)):
                    x = bell(hz(n), 1.6, ratio, 0.07)
                    add(L, x, ts + 2 * beat + i * beat / 2); add(R, x, ts + 2 * beat + i * beat / 2)
        bar_i += nbars
    out = np.stack([L, R], 1)[: int(D * SR)]
    fade = np.minimum(1, np.arange(len(out)) / (2 * SR))[:, None] * np.minimum(1, (len(out) - np.arange(len(out))) / (3 * SR))[:, None]
    out *= fade
    return out / (np.abs(out).max() + 1e-9) * 0.7


def main():
    if len(sys.argv) < 2 or sys.argv[1] != "candidates":
        sys.exit(__doc__)
    smap = json.load(open(os.path.join(HERE, "..", "sound_map.json")))
    os.makedirs(os.path.join(HERE, "candidates"), exist_ok=True)
    for v in VARIANTS:
        x = render(v, smap)
        assert x.shape[0] == int(smap["duration"] * SR) and np.isfinite(x).all()
        p = os.path.join(HERE, "candidates", f"composed_{v}.wav")
        sf.write(p, x, SR)
        print(p, f"{x.shape[0] / SR:.1f}s")


if __name__ == "__main__":
    main()
