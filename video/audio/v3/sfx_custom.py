#!/usr/bin/env python3
"""Round Check v3 one-shots, synthesised in numpy (nothing sampled, nothing licensed).

  python sfx_custom.py [sfx/]

Writes 48 kHz stereo 24-bit WAVs next to the sfx_synth.py kit, so sfx_synth.py track can cue them by stem name.
Every file is peak-normalised to -1 dBFS; set the level per cue with "db" in sfx_cues.json. Pitched sounds are in
D minor, the score's key. Run from video/audio (it borrows the plucked string from music.py).
"""
import os, sys
import numpy as np
from scipy.signal import butter, sosfilt, oaconvolve
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from music import ks, hz, m, peaking  # noqa: E402

SR = 48000
rng = np.random.default_rng(23)


def T(d):
    return np.arange(int(d * SR)) / SR


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], btype='band', fs=SR, output='sos'), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, btype='high', fs=SR, output='sos'), x)


def reson(x, f0, q, gain_db=18):
    return sosfilt(peaking(f0, gain_db, q), x)


def ring(x, f0, q):
    """a narrow band-pass resonator: wood and rope fibres ringing"""
    return bp(x, f0 * (1 - 0.5 / q), f0 * (1 + 0.5 / q), 2)


def norm(x, peak_db=-1.0):
    return x / (np.max(np.abs(x)) + 1e-12) * 10 ** (peak_db / 20)


def stereo(x, width=0.0, delay_ms=0.0):
    if x.ndim == 2:
        return x
    d = int(delay_ms * SR / 1000)
    r = np.concatenate([np.zeros(d), x])[:len(x)] if d else x
    return np.stack([x * (1 + width), r * (1 - width)], 1)


def small_room(x, wet=0.12, sec=0.5):
    n = int(sec * SR)
    t = np.arange(n) / SR
    ir = lp(rng.standard_normal(n), 5000, 1) * np.exp(-6.9 * t / sec)
    ir /= np.sqrt(np.sum(ir ** 2))
    if x.ndim == 1:
        return x + wet * oaconvolve(x, ir)[:len(x)]
    return np.stack([x[:, c] + wet * oaconvolve(x[:, c], ir)[:len(x)] for c in range(2)], 1)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / max(d, 1e-4))

# ---------------------------------------------------------------- rope


def creak(dur, r0, r1, r2, amp_shape=None, jitter=0.18, seed=0):
    """Stick-slip friction: an irregular impulse train (rate r0 -> r1 -> r2 Hz) through wood/fibre resonances."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n)
    t = 0.0
    while t < dur:
        p = t / dur
        rate = r0 + (r1 - r0) * min(1, p / 0.6) if p < 0.6 else r1 + (r2 - r1) * (p - 0.6) / 0.4
        i = int(t * SR)
        g = r.uniform(0.5, 1.0)
        k = int(0.0018 * SR)
        if i + k < n:
            x[i:i + k] += g * r.standard_normal(k) * np.exp(-np.arange(k) / (0.0005 * SR))
        t += (1 / rate) * r.uniform(1 - jitter, 1 + jitter)
    y = (ring(x, 430, 9) + 0.8 * ring(x, 960, 11) + 0.5 * ring(x, 1850, 12)
         + 0.3 * ring(x, 3150, 14) + 0.6 * ring(x, 150, 4) + 0.08 * x)
    y = bp(y, 90, 7000)
    shape = amp_shape if amp_shape is not None else np.sin(np.pi * np.linspace(0, 1, n)) ** 0.7
    return y * shape


def rope_creak():
    n = int(1.2 * SR)
    sh = np.minimum(1, np.linspace(0, 1, n) / 0.15) * np.clip((1.2 - np.linspace(0, 1.2, n)) / 0.35, 0, 1) ** 1.5
    sh *= 0.75 + 0.25 * np.sin(2 * np.pi * 2.1 * np.linspace(0, 1.2, n))   # the rope works under load
    a = creak(1.2, 38, 72, 46, sh, seed=1)
    b = creak(1.2, 41, 66, 50, sh, seed=2)                                  # second strand: stereo
    return np.stack([a + 0.35 * b, b + 0.35 * a], 1)


def knot_cinch():
    d = 0.6
    n = int(d * SR)
    t = T(d)
    tight = creak(0.2, 120, 260, 300, np.linspace(0.3, 1, int(0.2 * SR)) ** 1.5, jitter=0.1, seed=3)
    rustle = bp(rng.standard_normal(int(0.16 * SR)), 1500, 6500) * env(int(0.16 * SR), 0.01, 0.05)
    x = np.zeros(n)
    x[:len(tight)] += tight
    x[int(0.06 * SR):int(0.06 * SR) + len(rustle)] += 0.6 * rustle / (np.std(rustle) + 1e-9) * np.std(tight)
    i = int(0.2 * SR)                                          # the cinch: a short, tight low thunk (the peak)
    k = n - i
    tk = t[:k]
    thunk = np.sin(2 * np.pi * (78 * tk + 60 * (1 - np.exp(-tk * 40)) / 40)) * np.exp(-tk * 28)
    knock = bp(rng.standard_normal(k), 250, 1500) * np.exp(-tk * 90)
    peak_tight = np.max(np.abs(tight))
    x[i:] += 2.2 * peak_tight * (thunk + 0.35 * knock / (np.max(np.abs(knock)) + 1e-9))
    return stereo(small_room(x, 0.08), 0.05, 0.4)


def rope_knot():
    """The signature transition in one file: the rope draws (creak), loops, and cinches (peak at 1.55 s)."""
    c = rope_creak()
    k = knot_cinch()
    n = int(2.4 * SR)
    out = np.zeros((n, 2))
    out[:len(c)] += c * 0.55
    i = int(1.35 * SR)                                         # cinch thunk lands at 1.35 + 0.2 = 1.55 s
    out[i:i + len(k)] += k[:n - i] / np.max(np.abs(k)) * np.max(np.abs(c)) * 1.3
    return out

# ---------------------------------------------------------------- stamp, whoosh, rumble, typing


def ink_stamp():
    d = 0.4
    t = T(d)
    n = len(t)
    body = np.sin(2 * np.pi * (62 * t + 45 * (1 - np.exp(-t * 35)) / 35)) * np.exp(-t * 22)
    knock = bp(rng.standard_normal(n), 280, 1300) * np.exp(-t * 70)
    slap = bp(rng.standard_normal(n), 1500, 5500) * np.exp(-t * 260)
    x = body + 0.5 * knock / np.max(np.abs(knock)) + 0.35 * slap / np.max(np.abs(slap))
    pi = int(0.19 * SR)                                        # the rubber lifting off the paper, very quiet
    peel = np.zeros(n)
    for _ in range(14):
        j = pi + int(rng.uniform(0, 0.06) * SR)
        if j + 40 < n:
            peel[j:j + 40] += rng.standard_normal(40) * rng.uniform(.3, 1)
    x += 0.05 * bp(peel, 2000, 7000) / (np.max(np.abs(bp(peel, 2000, 7000))) + 1e-9)
    x[:24] *= np.linspace(0, 1, 24)
    return stereo(x)                                            # dry: no room on purpose


def paper_whoosh(d=0.55, f0=700, f1=3800):
    n = int(d * SR)
    win, hop = 2048, 512
    out = np.zeros(n + win)
    w = np.hanning(win)
    for i in range(0, n, hop):
        p = i / n
        fc = f0 + (f1 - f0) * np.sin(np.pi * p)
        out[i:i + win] += bp(rng.standard_normal(win), fc * 0.55, min(fc * 1.7, 20000)) * w
    out = out[:n]
    grains = np.zeros(n)                                       # paper fibre crackle riding the sweep
    for _ in range(int(d * 90)):
        j = int(rng.uniform(0.15, 0.85) * n)
        if j + 60 < n:
            grains[j:j + 60] += rng.standard_normal(60) * rng.uniform(.2, 1)
    grains = bp(grains, 2500, 9000)
    shape = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.6
    x = (out / np.std(out) + 0.5 * grains / (np.std(grains) + 1e-9)) * shape
    xl = x
    xr = np.concatenate([np.zeros(int(0.004 * SR)), x])[:n]
    pan = np.linspace(-0.5, 0.5, n)                            # drifts left to right with the camera
    return np.stack([xl * (1 - pan), xr * (1 + pan)], 1)


def rumble_low():
    d = 3.2
    t = T(d)
    n = len(t)
    sh = np.minimum(1, t / 0.9) ** 2 * np.clip((d - t) / 2.0, 0, 1) ** 1.5
    nz = lp(rng.standard_normal(n), 110, 4)
    sub = np.sin(2 * np.pi * hz(m('D1')) * t) * 0.6 + 0.3 * np.sin(2 * np.pi * hz(m('A1')) * t)
    x = (nz / np.std(nz) * 0.5 + sub) * sh * (0.85 + 0.15 * np.sin(2 * np.pi * 1.3 * t))
    return stereo(hp(x, 22, 2), 0.0, 6)


def typing():
    d = 2.2
    n = int(d * SR)
    x = np.zeros((n, 2))
    t = 0.05
    while t < d - 0.1:
        i = int(t * SR)
        k = int(0.03 * SR)
        tk = np.arange(k) / SR
        space = rng.random() < 0.12
        body_f = 650 if space else rng.uniform(1100, 1500)
        c = (np.sin(2 * np.pi * body_f * tk) * np.exp(-tk * (110 if space else 220))
             + 0.6 * bp(rng.standard_normal(k), 2200, 6000) * np.exp(-tk * 600))
        g = rng.uniform(0.4, 1.0) * (1.2 if space else 1)
        pan = rng.uniform(-0.25, 0.25)
        x[i:i + k, 0] += c * g * (1 - pan)
        x[i:i + k, 1] += c * g * (1 + pan)
        t += rng.uniform(0.06, 0.15) + (0.25 if rng.random() < 0.08 else 0)
    return small_room(x, 0.06, 0.3)

# ---------------------------------------------------------------- bells, chime, sting


def bell(prime, d=7.0, dark=0.0, strike=1.0):
    """Tolling bell: hum, prime, minor-third tierce, quint, nominal and upper partials, each a slow-beating doublet."""
    t = T(d)
    parts = [(0.5, 0.55, 6.5), (1.0, 0.7, 4.5), (1.183, 0.6, 3.8), (1.506, 0.28, 2.6), (2.0, 1.0, 3.0),
             (2.662, 0.22, 1.6), (3.011, 0.38, 1.4), (4.166, 0.22, 0.9), (5.433, 0.12, 0.6)]
    L = np.zeros(len(t))
    R = np.zeros(len(t))
    for ratio, a, t60 in parts:
        f = prime * ratio
        a *= np.exp(-dark * (ratio - 1) * 0.8)
        beat = rng.uniform(0.3, 1.4)
        ph = rng.uniform(0, 2 * np.pi, 2)
        e = np.exp(-6.9 * t / t60)
        L += a * e * (np.sin(2 * np.pi * f * t + ph[0]) + 0.6 * np.sin(2 * np.pi * (f + beat) * t + ph[1]))
        R += a * e * (np.sin(2 * np.pi * f * t + ph[1]) + 0.6 * np.sin(2 * np.pi * (f + beat * 1.1) * t + ph[0]))
    k = int(0.006 * SR)                                        # clapper strike
    st = bp(rng.standard_normal(k), 1800, 7000) * np.exp(-np.arange(k) / (0.0012 * SR))
    L[:k] += strike * 0.8 * st
    R[:k] += strike * 0.8 * st
    x = np.stack([L, R], 1)
    att = int(0.002 * SR)
    x[:att] *= np.linspace(0, 1, att)[:, None]
    if dark:
        x = np.stack([lp(x[:, c], 2600 - 1200 * dark, 2) for c in range(2)], 1)
    return small_room(x, 0.18 + 0.25 * dark, 1.6)


def owner_chime():
    d = 2.0
    t = T(d)
    x = np.zeros((len(t), 2))
    for k, (note, delay, pan) in enumerate((('A5', 0.0, -0.25), ('D6', 0.11, 0.25))):
        f = hz(m(note))
        tt = np.maximum(0, t - delay)
        on = (t >= delay).astype(float)
        e = np.minimum(1, tt / 0.004) * np.exp(-tt * 2.6) * on
        tone = np.sin(2 * np.pi * f * tt) + 0.18 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)
        x[:, 0] += tone * e * (1 - pan) * (1.0 if k == 0 else 0.8)
        x[:, 1] += tone * e * (1 + pan) * (1.0 if k == 0 else 0.8)
    pl = ks(m('D5'), d, 0.5, 2.5, 1, S=0.3)                    # a soft pluck under it: the score's string
    x += 0.25 * pl[:len(t), None]
    return small_room(x, 0.2, 1.2)


def sting_minor():
    """S13 reversal: a short swell into a dark D-minor pluck with a flat-six clash, a low hit, then a falling A-F-D."""
    d = 3.6
    n = int(d * SR)
    x = np.zeros((n, 2))
    hit_t = 0.40
    sw = int(hit_t * SR)
    nz = bp(rng.standard_normal(sw), 300, 3000)
    x[:sw] += (nz / np.std(nz) * np.linspace(0, 1, sw) ** 3 * 0.12)[:, None]
    i = sw
    tt = np.arange(n - i) / SR
    low = np.sin(2 * np.pi * (55 * tt + 40 * (1 - np.exp(-tt * 25)) / 25)) * np.exp(-tt * 5)
    x[i:] += 0.9 * low[:, None]
    for k, (note, v, pan) in enumerate((('D2', 1.0, 0), ('A2', .7, -.1), ('D3', .7, .1), ('F3', .6, -.2),
                                         ('Bb3', .65, .25), ('D4', .5, -.3))):
        p = ks(m(note), d - hit_t, 0.6, 4.0, k, S=0.35 if m(note) > 50 else 0.5)
        j = i + int(0.012 * k * SR)
        L = min(n - j, len(p))
        x[j:j + L, 0] += v * p[:L] * (1 - pan) * 0.5
        x[j:j + L, 1] += v * p[:L] * (1 + pan) * 0.5
    for note, at in (('A4', 0.95), ('F4', 1.4), ('D4', 1.9)):
        p = ks(m(note), d - at, 0.55, 3.0, 5, S=0.3)
        j = int(at * SR)
        L = min(n - j, len(p))
        x[j:j + L] += (0.32 * p[:L])[:, None]
    fade = int(0.4 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2
    return small_room(x, 0.22, 1.8)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'sfx'
    os.makedirs(out, exist_ok=True)
    kit = {
        'rope_creak': rope_creak(),
        'knot_cinch': knot_cinch(),
        'rope_knot': rope_knot(),
        'ink_stamp': ink_stamp(),
        'bell_toll': bell(hz(m('D4'))),
        'bell_toll_far': bell(hz(m('A3')), d=7.0, dark=0.7, strike=0.5),
        'paper_whoosh': paper_whoosh(0.55),
        'paper_whoosh_long': paper_whoosh(0.95, 500, 3000),
        'sting_minor': sting_minor(),
        'owner_chime': owner_chime(),
        'rumble_low': rumble_low(),
        'typing': typing(),
    }
    for name, x in kit.items():
        x = stereo(x) if x.ndim == 1 else x
        sf.write(os.path.join(out, f'{name}.wav'), norm(x).astype(np.float32), SR, subtype='PCM_24')
        pk = np.argmax(np.abs(x).sum(1)) / SR
        print(f'{name:18} {len(x) / SR:5.2f}s  peak at {pk:5.3f}s')


if __name__ == '__main__':
    main()
