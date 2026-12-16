#!/usr/bin/env python3
"""v2 SFX kit: the skill's synthesised kit plus the film's own sounds, all numpy (nothing licensed).

  python sfx_kit.py   -> audio/v2/sfx/*.wav

Added: impact (heavy trailer hit), glass_shatter (€20M shatters), pour (gold particles falling, long), pour_wipe
(the particle transition), lock_click (Checkpoint 1 lock), ui_tick (UI ticks), scan (verbatim scan line),
warning_sting (B11 red warning), glitch (the planted injection).
"""
import os
import sys

import numpy as np

SKILL = os.path.expanduser("~/.claude/skills/hackathon-video/scripts")
sys.path.insert(0, SKILL)
import sfx_synth as S  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SR = S.SR
rng = np.random.default_rng(23)


def T(d):
    n = int(d * SR)
    return n, np.arange(n) / SR


def custom():
    k = {}
    n, t = T(2.2)   # impact: sub drop + body thump + noise crack + long tail
    sub = np.sin(2 * np.pi * (38 * t + 110 / 18 * (1 - np.exp(-18 * t)))) * np.exp(-2.2 * t)
    body = np.sin(2 * np.pi * 95 * t) * np.exp(-14 * t) * 0.6
    crack = S.bandnoise(n, 400, 7000) * np.exp(-40 * t) * 0.7
    tail = S.bandnoise(n, 80, 900) * np.exp(-3 * t) * 0.15
    k["impact"] = S.norm(sub + body + crack + tail)
    n, t = T(1.6)   # glass shatter: many short bright inharmonic pings scattered over 0.5 s
    x = S.bandnoise(n, 3000, 15000) * np.exp(-9 * t) * 0.5
    for _ in range(40):
        st = rng.uniform(0, 0.5) ** 2
        f = rng.uniform(2500, 9000)
        i = int(st * SR)
        m = n - i
        tt = np.arange(m) / SR
        x[i:] += np.sin(2 * np.pi * f * tt) * np.exp(-rng.uniform(15, 40) * tt) * rng.uniform(0.2, 0.6)
    k["glass_shatter"] = S.norm(x) * 0.8
    n, t = T(4.0)   # pour: soft granular sparkle over a falling-sand hiss
    x = S.bandnoise(n, 1500, 9000) * 0.25 * np.sin(np.pi * t / t[-1]) ** 0.7
    for _ in range(260):
        i = int(rng.uniform(0, 3.8) * SR)
        m = int(0.03 * SR)
        tt = np.arange(m) / SR
        x[i:i + m] += np.sin(2 * np.pi * rng.uniform(3000, 10000) * tt) * np.exp(-120 * tt) * rng.uniform(0.1, 0.4)
    k["pour"] = S.norm(x * np.minimum(1, t / 0.3)) * 0.7
    whoosh = S.sweep_noise(0.9, 200, 4200, None)  # pour wipe: whoosh with sparkle riding on it
    n = len(whoosh)
    tt = np.arange(n) / SR
    sp = S.bandnoise(n, 6000, 14000) * np.sin(np.pi * tt / tt[-1]) ** 2 * (0.5 + 0.5 * np.sin(2 * np.pi * 23 * tt))
    k["pour_wipe"] = S.norm(S.norm(whoosh) + 0.35 * sp) * 0.85
    n, t = T(0.25)  # lock click: two-part mechanical latch + low thunk
    x = np.zeros(n)
    for st, f, a in ((0.0, 1800, 0.6), (0.045, 2600, 1.0)):
        i = int(st * SR)
        tt = t[: n - i]
        x[i:] += (np.sin(2 * np.pi * f * tt) + S.bandnoise(n - i, 2000, 10000)) * np.exp(-90 * tt) * a
    x += np.sin(2 * np.pi * 140 * t) * np.exp(-30 * t) * 0.5
    k["lock_click"] = S.norm(x) * 0.9
    n, t = T(0.06)  # ui tick: dry, short, glassy
    k["ui_tick"] = S.norm(np.sin(2 * np.pi * 4200 * t) * np.exp(-110 * t) + 0.2 * S.bandnoise(n, 5000, 14000) * np.exp(-200 * t)) * 0.6
    n, t = T(1.2)   # scan: rising filtered tone sweep, a little digital
    f = 600 + 2400 * (t / t[-1])
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.2 + np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * 0.5
    k["scan"] = S.norm(x * np.sin(np.pi * t / t[-1]) ** 1.5) * 0.5
    n, t = T(2.4)   # warning sting: tritone stab (D + G#) in saws, low hit under it, two alarm pulses
    x = np.zeros(n)
    for f in (146.8, 207.7, 293.7, 415.3):
        for h in range(1, 10):
            x += np.sin(2 * np.pi * f * h * t * (1 + 0.003 * h)) / h
    x *= np.exp(-1.6 * t) * 0.25
    x += np.sin(2 * np.pi * (40 * t + 80 / 20 * (1 - np.exp(-20 * t)))) * np.exp(-3 * t)
    for st in (0.0, 0.32):
        i = int(st * SR)
        m = int(0.2 * SR)
        tt = np.arange(m) / SR
        x[i:i + m] += np.sign(np.sin(2 * np.pi * 880 * tt)) * np.exp(-12 * tt) * 0.15
    k["warning_sting"] = S.norm(x)
    n, t = T(0.6)   # glitch: stuttered, bit-crushed noise + digital buzz, random gates
    x = S.bandnoise(n, 300, 12000) * 0.6 + np.sign(np.sin(2 * np.pi * 220 * t)) * 0.3
    x = np.round(x * 6) / 6                                   # bit crush
    hold = 12
    x = np.repeat(x[::hold], hold)[:n]                        # sample-rate crush
    gate = np.repeat(rng.random(n // 1200 + 1) > 0.4, 1200)[:n]
    k["glitch"] = S.norm(x * gate * np.exp(-2 * t)) * 0.8
    return k


if __name__ == "__main__":
    d = os.path.join(HERE, "sfx")
    os.makedirs(d, exist_ok=True)
    allk = {**S.kit(), **custom()}
    for name, x in allk.items():
        S.write(os.path.join(d, f"{name}.wav"), x)
    print(f"{len(allk)} sounds -> {d}: {', '.join(allk)}")
