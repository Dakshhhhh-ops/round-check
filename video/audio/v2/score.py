#!/usr/bin/env python3
"""Round Check v2 score: a finance-thriller cue composed in code (numpy + scipy only, nothing sampled, no piano).

  python score.py              -> candidates/{A,B,C}/{pulse,bass,fx,pad}.wav + mix.wav for every variant
  python score.py A            -> one variant only
  python score.py A --edit     -> also copies that variant's mix to music_edit.wav (the bed mix.json plays)

Stems: pulse (filtered-saw ostinato + the ticking-clock motif), bass (sub + kick), fx (risers, braams/hits,
the B15 swell), pad (dark detuned-saw strings). The film's sections come from plan.py (v2/timing.json when present,
else BEATS.md). Each section is a whole number of beats with the tempo nudged a few percent, so every section start
and every hit lands on a downbeat: that IS the bar edit, so a re-fit re-composes instead of cutting audio.
"""
import os
import shutil
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plan import plan, HERE  # noqa: E402

SR = 48000
STEMS = ("pulse", "bass", "fx", "pad")

# name: (bpm, minor progression as (root midi, quality), tonic midi, tick pitches, character)
VARIANTS = {
    "A": dict(name="Ledger", bpm=100, prog=[(50, "m"), (46, "M"), (43, "m"), (45, "M")], tonic=50,
              tick=(3300, 2500), pulse_div=(2, 4), braam=1.0),          # Dm Bb Gm A
    "B": dict(name="Countdown", bpm=90, prog=[(52, "m"), (53, "M"), (52, "m"), (48, "M")], tonic=52,
              tick=(2900, 2200), pulse_div=(2, 3), braam=1.3),          # Em F Em C, phrygian, heavier
    "C": dict(name="Margin Call", bpm=112, prog=[(48, "m"), (44, "M"), (51, "M"), (46, "M")], tonic=48,
              tick=(3600, 2700), pulse_div=(2, 4), braam=0.9),          # Cm Ab Eb Bb, pumping
}


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def triad(root, q):
    return [root, root + (3 if q == "m" else 4), root + 7]


def saw(f, n, harm, phase=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, harm + 1):
        if f * k > 16000:
            break
        out += np.sin(2 * np.pi * f * k * t + phase * k) / k
    return out


def adsr(n, a, r, sustain=1.0):
    e = np.full(n, sustain)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, sustain, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


rng = np.random.default_rng(11)


def noise_band(n, lo, hi):
    X = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, n)


class Track:
    def __init__(self, dur):
        self.N = int((dur + 4) * SR)
        self.s = {k: np.zeros((self.N, 2)) for k in STEMS}

    def add(self, stem, t, x, pan=0.0, gain=1.0):
        i = int(t * SR)
        if i >= self.N or len(x) == 0:
            return
        if i < 0:
            x, i = x[-i:], 0
        x = x[: self.N - i] * gain
        self.s[stem][i:i + len(x), 0] += x * (1 - max(0, pan))
        self.s[stem][i:i + len(x), 1] += x * (1 + min(0, pan))


def beat_grid(sections, bpm):
    """-> list of (section, beat times) with a whole number of beats per section (tempo nudged per section)."""
    b0 = 60 / bpm
    out = []
    for s in sections:
        L = s["end"] - s["start"]
        nb = max(2, int(round(L / b0)))
        out.append((s, [s["start"] + k * L / nb for k in range(nb)], L / nb))
    return out


def compose(v, P):
    V = VARIANTS[v]
    H = P["hits"]
    dur = P["duration"]
    T = Track(dur)
    grid = beat_grid(P["sections"], V["bpm"])
    chord_i = 0
    gates = [(H["glass_short"] - 0.32, H["glass_short"]), (H["reveal"] - 0.32, H["reveal"]),
             (H["warning"] - 1.0, H["warning"])]  # riser -> silence -> hit; silence beat before the B11 warning
    for s, beats, bl in grid:
        e, sid = s["energy"], s["id"]
        bpb = 4 if len(beats) >= 8 else 2             # short sections change chord every 2 beats
        for bi, bt in enumerate(beats):
            if bi % bpb == 0:
                root, q = V["prog"][chord_i % len(V["prog"])]
                if sid == "B15" and bi >= len(beats) - 2 * bpb:
                    root, q = V["tonic"], "M"          # resolve: tonic major under the end card
                chord_i += 1
                notes = triad(root, q)
                clen = bl * bpb
                # pad: three detuned voices per chord tone, darker when calm
                harm = 4 + 2 * e
                pg = 0.05 * (0.7 + 0.15 * e) * (1.8 if sid == "B15" else 1.0)
                n = int((clen + 0.8) * SR)
                env = adsr(n, min(0.6, clen / 3), 0.8)
                if sid == "B15":                       # the swell: crescendo across the beat
                    prog_ = (bt - s["start"]) / (s["end"] - s["start"])
                    env = env * (0.6 + 0.8 * prog_)
                for nn in notes + ([notes[0] + 12] if e >= 5 or sid == "B15" else []):
                    for d, pan in ((-0.08, -0.6), (0.0, 0.0), (0.08, 0.6)):
                        T.add("pad", bt, saw(hz(nn - 12) * 2 ** (d / 12), n, harm, rng.random() * 6) * env, pan, pg)
                # sub bass on the root, pumping on each beat from energy 3
                if e >= 2 and sid != "B01" or (sid == "B01" and bt > H["slam"]):
                    f = hz(root - 24)
                    for k in range(bpb):
                        nb = int(bl * SR)
                        t_ = np.arange(nb) / SR
                        pump = (1 - 0.7 * np.exp(-t_ * 12)) if e >= 3 else np.ones(nb)
                        x = (np.sin(2 * np.pi * f * t_) + 0.25 * np.sin(4 * np.pi * f * t_)) * pump * adsr(nb, 0.01, 0.05)
                        T.add("bass", bt + k * bl, x, 0, 0.32)
            if sid == "B01" and bt < H["slam"] + 0.3:
                continue
            # the ticking-clock motif: tick-tock on every beat, quieter as the pulse takes over
            tf = V["tick"][bi % 2]
            nt = int(0.04 * SR)
            t_ = np.arange(nt) / SR
            tick = np.sin(2 * np.pi * tf * t_) * np.exp(-t_ * 150) + 0.3 * noise_band(nt, 4000, 12000) * np.exp(-t_ * 300)
            T.add("pulse", bt, tick, 0.25 if bi % 2 else -0.25, 0.10 if e <= 3 else 0.06)
            # pulse ostinato: filtered saw, 8ths from energy 3, 16ths from energy 4
            if e >= 3:
                div = V["pulse_div"][1] if e >= 4 else V["pulse_div"][0]
                root, q = V["prog"][(chord_i - 1) % len(V["prog"])]
                if sid == "B15" and bi >= len(beats) - 2 * bpb:
                    root, q = V["tonic"], "M"
                tri = triad(root, q)
                patt = [tri[0], tri[0] + 12, tri[2], tri[0] + 12, tri[1] + 12, tri[0] + 12]
                for k in range(div):
                    nt = int(bl / div * SR * 0.9)
                    t_ = np.arange(nt) / SR
                    x = saw(hz(patt[(bi * div + k) % len(patt)]), nt, 3 + 2 * e, 0) * np.exp(-t_ * (14 - e)) * adsr(nt, 0.003, 0.01)
                    T.add("pulse", bt + k * bl / div, x, 0.3 if k % 2 else -0.3, 0.06 + 0.01 * e)
            # kick from energy 4, all quarters at 5
            if e >= 4 and (bi % 2 == 0 or e >= 5 or V["bpm"] > 105):
                nk = int(0.4 * SR)
                t_ = np.arange(nk) / SR
                T.add("bass", bt, np.sin(2 * np.pi * (45 * t_ + 90 / 25 * (1 - np.exp(-25 * t_)))) * np.exp(-t_ * 9), 0, 0.5)
            if e >= 5 and bi % 2 == 1:                 # low tom/snare body on 2 and 4 in the recap
                nk = int(0.3 * SR)
                t_ = np.arange(nk) / SR
                T.add("bass", bt, (np.sin(2 * np.pi * 110 * t_) * 0.6 + noise_band(nk, 200, 3000)) * np.exp(-t_ * 14), 0, 0.25)

    # fx: risers into the hard hits and lifts, braams on the hits
    tonic = hz(V["tonic"] - 24)

    def riser(t_end, length, gain):
        n = int(length * SR)
        t_ = np.arange(n) / SR
        p = t_ / length
        x = 0.5 * noise_band(n, 800, 9000) * p ** 2.5
        x += 0.25 * np.sin(2 * np.pi * (tonic * 2 * t_ + tonic * 6 * t_ * p / 2))  # rising tone
        T.add("fx", t_end - length, x * (np.exp(3 * p) - 1) / (np.e ** 3 - 1), 0, gain)

    def braam(t, gain, major=False):
        n = int(3.5 * SR)
        t_ = np.arange(n) / SR
        x = np.zeros(n)
        for st in (0, 7, 12, 15 if not major else 16):
            for d in (-0.1, 0.1):
                x += saw(tonic * 2 ** ((st + d) / 12), n, 14) * 0.25
        x = sosfilt(butter(2, 1800, fs=SR, output="sos"), x)
        sub = np.sin(2 * np.pi * (tonic / 2 * t_ + 40 / 4 * (1 - np.exp(-4 * t_)))) * 1.2
        T.add("fx", t, (x + sub) * np.exp(-t_ * 1.1) * adsr(n, 0.005, 0.3), 0, gain * V["braam"])

    braam(H["slam"], 0.45)
    for key, rl in (("glass_short", 2.0), ("reveal", 2.5)):
        riser(H[key] - 0.32, rl, 0.35)                  # riser ends, a breath of silence, then the hit
        braam(H[key], 0.5)
    riser(H["whatif_drop"], 2.0, 0.3)
    riser(H["recap"], 3.0, 0.35); braam(H["recap"], 0.4)
    braam(H["end_card"], 0.4, major=True)
    # B11: low tritone drone after the warning, the only dissonance in the film
    n = int(max(1.0, P["sections"][11]["start"] - H["warning"] + 0.5) * SR)
    if n > SR // 2:
        t_ = np.arange(n) / SR
        x = (np.sin(2 * np.pi * tonic * t_) + np.sin(2 * np.pi * tonic * 2 ** (6 / 12) * t_)) * adsr(n, 0.4, 1.5)
        T.add("fx", H["warning"], x, 0, 0.18)

    # section level: 3.5 dB per energy step on the music stems, 0.4 s ramps, so loudness follows the story
    lvl = np.zeros(T.N)
    for s in P["sections"]:
        lvl[int(s["start"] * SR):int(s["end"] * SR)] = (s["energy"] - 3) * 3.5
    lvl[int(P["sections"][-1]["end"] * SR):] = lvl[int(P["sections"][-1]["end"] * SR) - 1]
    r = int(0.4 * SR)
    cs = np.concatenate([[0], np.cumsum(lvl)])         # moving average via cumsum (np.convolve is O(N*r))
    idx = np.arange(T.N)
    lo, hi = np.clip(idx - r // 2, 0, T.N), np.clip(idx + r // 2, 0, T.N)
    lvl = (cs[hi] - cs[lo]) / np.maximum(1, hi - lo)
    for stem in ("pulse", "bass", "pad"):
        T.s[stem] *= (10 ** (lvl / 20))[:, None]

    # gates (riser -> silence -> hit; silence beat): zero every stem except fx, 15 ms fades
    for stem in ("pulse", "bass", "pad", "fx"):
        g = np.ones(T.N)
        for a, b in gates:
            if stem == "fx" and b - a < 0.5:
                continue                               # risers stay; their tail is already shaped
            ia, ib, f = int(a * SR), int(b * SR), int(0.015 * SR)
            g[ia:ib] = 0
            g[max(0, ia - f):ia] *= np.linspace(1, 0, min(f, ia))
        T.s[stem] *= g[:, None]

    # 2 s fade-in is mix.py's job; end: ring out 4 s after the film ends then cut
    n_end = int((dur + 3.0) * SR)
    for stem in STEMS:
        x = T.s[stem][:n_end]
        x[-int(3.0 * SR):] *= np.linspace(1, 0, int(3.0 * SR))[:, None] ** 2
        T.s[stem] = sosfilt(butter(2, 25, "highpass", fs=SR, output="sos"), x, axis=0)
    T.s["pulse"] = sosfilt(butter(2, 5000, fs=SR, output="sos"), T.s["pulse"], axis=0)
    mix = sum(T.s.values())
    k = 0.89 / (np.max(np.abs(mix)) + 1e-9)            # -1 dBFS peak; stems share the factor so they sum to mix
    d = os.path.join(HERE, "candidates", v)
    os.makedirs(d, exist_ok=True)
    for stem in STEMS:
        sf.write(os.path.join(d, f"{stem}.wav"), T.s[stem] * k, SR, subtype="PCM_16")
    sf.write(os.path.join(d, "mix.wav"), mix * k, SR, subtype="PCM_16")
    return os.path.join(d, "mix.wav")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    P = plan()
    for v in args or VARIANTS:
        out = compose(v, P)
        print(f"{v} ({VARIANTS[v]['name']}, {VARIANTS[v]['bpm']} bpm) -> {out}  [{P['source']}]")
        if "--edit" in sys.argv:
            shutil.copy(out, os.path.join(HERE, "music_edit.wav"))
            print(f"  -> {os.path.join(HERE, 'music_edit.wav')}")
