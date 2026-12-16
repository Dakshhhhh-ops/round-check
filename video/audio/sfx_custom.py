"""The film's own two sounds, synthesised (nothing licensed):
  tink.wav  struck glass: inharmonic partials, fast attack, ~1.2 s ring (every confirm/tick, quieter)
  fill.wav  the signature: a rising pour (band-passed noise whose centre climbs like a filling glass) landing on a tink

    python audio/sfx_custom.py
"""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SR = 48000
OUT = Path(__file__).resolve().parent / "sfx"


def tink(f0=1760.0, dur=1.2, amp=0.5):
    t = np.arange(int(dur * SR)) / SR
    parts = [(1.0, 1.0, 3.2), (2.76, 0.45, 5.0), (5.40, 0.25, 8.0), (8.93, 0.12, 12.0)]  # glass-like ratios
    s = sum(a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * d) for r, a, d in parts)
    return amp * s * np.minimum(1, t / 0.002) / 1.8


def fill(dur=0.9, amp=0.35):
    n = int(dur * SR)
    noise = np.random.default_rng(3).standard_normal(n)
    out = np.zeros(n)
    hop = 960
    for i in range(0, n, hop):  # filter centre climbs 300 Hz -> 2.4 kHz as the glass fills
        c = 300 * (8 ** (i / n))
        sos = butter(2, [c * 0.8, c * 1.25], "band", fs=SR, output="sos")
        out[i:i + hop] = sosfilt(sos, noise[i:i + hop])
    env = np.minimum(1, np.arange(n) / (0.05 * SR)) * (0.6 + 0.4 * np.arange(n) / n)
    pour = amp * out * env / (np.abs(out).max() + 1e-9)
    end = tink(2093.0, 1.2, 0.45)
    x = np.zeros(n + len(end))
    x[:n] += pour
    x[n - int(0.03 * SR):n - int(0.03 * SR) + len(end)] += end
    return x


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, x in (("tink", tink()), ("tink_soft", tink(2349.0, 0.9, 0.25)), ("fill", fill())):
        assert np.isfinite(x).all() and np.abs(x).max() < 1.0
        sf.write(OUT / f"{name}.wav", x.astype(np.float32), SR)
        print(name, f"{len(x) / SR:.2f}s")
