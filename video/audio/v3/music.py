#!/usr/bin/env python3
"""Round Check v3 score (paper ledger), composed in code (numpy/scipy only, nothing sampled, nothing licensed).

  python music.py music_plan.json [--out music_bed.wav] [--stems stems/] [--sections music_sections.json]
  python music.py music_plan.json --sections music_sections.json --sections-only   (just the bar map, no audio)

The plan names each section and the second it should start (from the film's scene starts). Every section start is
snapped to the bar grid (half-bar steps allowed) so the music is always "edited on bars"; to re-time the score to
the final scene starts, change the "target" seconds in the plan and render again (about a minute).

Instruments
  harp   Karplus-Strong plucked string (lfilter, exact tuning via an allpass), kora-like rolling ostinato
  bass   the same string, low and dark: the "low plucked string" motif
  pad    additive, detuned, soft; low drone + high air, nothing in the 250-500 Hz voice body
  sea    filtered noise: low rumble + a wash whose brightness follows a slow aperiodic swell
  swell  noise + air crescendos into the Cloud lift, the recap and the final pluck
Output: 48 kHz stereo 24-bit, peak-normalised to about -1.5 dBTP, no limiter. Stems sum to the bed.
"""
import json, os, sys
import numpy as np
from scipy.signal import lfilter, butter, sosfilt, oaconvolve
import soundfile as sf

SR = 48000
rng = np.random.default_rng(7)
PC = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7,
      'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}


def m(s):
    return 12 * (int(s[-1]) + 1) + PC[s[:-1]]


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


# chord: bass note, chord pitch classes (with a colour tone last), pad voicing
CHORDS = {
    'Dm': ('D2', ['D', 'F', 'A', 'E'], ['D2', 'A2', 'D5', 'F5', 'A5']),
    'C':  ('C2', ['C', 'E', 'G', 'D'], ['C2', 'G2', 'E5', 'G5', 'D5']),
    'Bb': ('Bb1', ['Bb', 'D', 'F', 'C'], ['Bb1', 'F2', 'D5', 'F5', 'C6']),
    'F':  ('F2', ['F', 'A', 'C', 'G'], ['F2', 'C3', 'C5', 'F5', 'A5']),
    'Gm': ('G1', ['G', 'Bb', 'D', 'A'], ['G1', 'D2', 'D5', 'G5', 'Bb5']),
    'A':  ('A1', ['A', 'C#', 'E', 'G'], ['A1', 'E2', 'C#5', 'E5', 'A5']),
    'D':  ('D2', ['D', 'F#', 'A'], ['D2', 'A2', 'D5', 'F#5', 'A5']),
}

COUNTER = {  # high harp counter-melody per chord for the lifts: (beat, note, beats)
    'F':  [(0, 'A5', 2), (2, 'C6', 1), (3, 'A5', 1)],
    'C':  [(0, 'G5', 2), (2, 'E5', 2)],
    'Bb': [(0, 'F5', 2), (2, 'D5', 1), (3, 'E5', 1)],
    'Dm': [(0, 'F5', 2), (2, 'A5', 2)],
    'Gm': [(0, 'D5', 2), (2, 'G5', 2)],
    'A':  [(0, 'E5', 2), (2, 'C#5', 2)],
}

# ---------------------------------------------------------------- instruments


_ks_cache = {}


def ks(midi, dur, bright, t60, variant=0, pos=0.13, S=0.5):
    """Karplus-Strong string, exactly tuned. Returns a peak-normalised mono note."""
    key = (midi, round(dur, 2), round(bright, 2), round(t60, 1), variant % 3, S)
    if key in _ks_cache:
        return _ks_cache[key]
    f = hz(midi)
    P = SR / f - S                         # loop delay minus the loop lowpass's delay (S samples)
    N = int(np.floor(P - 0.2))
    d = P - N                              # 0.2..1.2 fractional delay via a first-order allpass
    c = (1 - d) / (1 + d)
    g = 10 ** (-3 / (f * t60))             # per-period loss for the wanted T60
    a = np.zeros(N + 3)
    a[0] = 1.0
    a[1] += c
    # loop lowpass (1-S) + S z^-1: S=0.5 is the classic averager (dark), smaller S keeps the highs ringing
    a[N] -= g * (1 - S) * c
    a[N + 1] -= g * ((1 - S) + S * c)
    a[N + 2] -= g * S
    b = np.array([1.0, c])
    n = int(dur * SR)
    r = np.random.default_rng(1000 * midi + variant)
    burst = r.uniform(-1, 1, N)
    cut = min(0.45 * SR, f * (1.5 + 14 * bright))
    burst = sosfilt(butter(2, cut, fs=SR, output='sos'), burst)
    k = max(1, int(pos * N))
    burst = burst - np.concatenate([np.zeros(k), burst[:-k]])   # pluck position comb
    x = np.zeros(n)
    x[:N] = burst
    y = lfilter(b, a, x)
    rel = int(0.25 * SR)
    y[-rel:] *= np.linspace(1, 0, rel) ** 2
    y[:32] *= np.linspace(0, 1, 32)
    y = y / (np.max(np.abs(y)) + 1e-12)
    _ks_cache[key] = y
    return y


def place(buf, x, t, gain, pan):
    i = int(round(t * SR))
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    seg = x[:j - i] * gain
    lg, rg = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[i:j, 0] += seg * lg
    buf[i:j, 1] += seg * rg


def render_plucks(notes, total, kind):
    buf = np.zeros((total, 2))
    for k, nt in enumerate(notes):
        midi = nt['midi']
        if kind == 'bass':
            t60 = nt.get('t60', 6.0)
            x = ks(midi, nt.get('dur', 5.0), 0.25 + 0.2 * nt['vel'], t60, k)
            f = hz(midi)
            tt = np.arange(len(x)) / SR
            x = x + 0.35 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3 / t60) * np.minimum(1, tt / 0.01)
            x /= np.max(np.abs(x))
        else:
            t60 = nt.get('t60', float(np.clip(5.5 - (midi - 60) * 0.12, 2.0, 5.5)))
            x = ks(midi, nt.get('dur', 4.0), 0.55 + 0.4 * nt['vel'], t60, k, S=0.3)
        place(buf, x, nt['t'], nt['vel'] ** 1.6, nt.get('pan', 0.0))
    return buf


def render_pad(segs, total):
    """segs: (t0, t1, [midi], gain, bright). Additive detuned voices, slow attack, long release."""
    buf = np.zeros((total, 2))
    for t0, t1, notes, gain, bright in segs:
        att, rel = min(1.6, (t1 - t0) * 0.4), 2.2
        n = int((t1 - t0 + rel) * SR)
        i0 = int(t0 * SR)
        n = min(n, total - i0)
        if n <= 0:
            continue
        tt = np.arange(n) / SR
        env = np.minimum(1, tt / att) * np.where(tt < t1 - t0, 1.0, np.clip(1 - (tt - (t1 - t0)) / rel, 0, 1)) ** 2
        out = np.zeros((n, 2))
        for midi in notes:
            f = hz(midi)
            low = midi < 55
            amp = 1.0 if low else 0.45
            for ch, det in ((0, -5), (1, 4)):
                for dd in (det, -det * 0.6):
                    ff = f * 2 ** (dd / 1200)
                    ph = rng.uniform(0, 2 * np.pi)
                    vib = (0.001 * ff / 0.17) * np.sin(2 * np.pi * 0.17 * tt + ph)   # phase deviation, radians
                    for h in range(1, 7):
                        fh = ff * h
                        if fh > 7000:
                            break
                        ah = h ** -1.8 * np.exp(-fh / (900 + 2600 * bright))
                        if low and h > 3:
                            ah *= 0.4            # keep the drone's upper harmonics out of the voice body
                        out[:, ch] += amp * ah * np.sin(2 * np.pi * fh * tt + h * vib + ph * h)
        buf[i0:i0 + n] += out * env[:, None] * gain
    return buf


def bandnoise(n, lo, hi, order=2):
    x = rng.standard_normal(n)
    sos = butter(order, [lo, hi], btype='band', fs=SR, output='sos')
    return sosfilt(sos, x)


def lowpass(x, f, order=2):
    return sosfilt(butter(order, f, fs=SR, output='sos'), x, axis=0)


def highpass(x, f, order=2):
    return sosfilt(butter(order, f, btype='high', fs=SR, output='sos'), x, axis=0)


def render_sea(total):
    t = np.arange(total) / SR
    out = np.zeros((total, 2))
    for ch in range(2):
        ph = rng.uniform(0, 2 * np.pi, 4)
        s = (np.sin(2 * np.pi * t / 9.7 + ph[0]) + 0.7 * np.sin(2 * np.pi * t / 13.3 + ph[1])
             + 0.5 * np.sin(2 * np.pi * t / 6.1 + ph[2]) + 0.3 * np.sin(2 * np.pi * t / 21.0 + ph[3]))
        s = (s - s.min()) / (s.max() - s.min())
        s = s ** 1.8                                   # crests are short, troughs long
        w = rng.standard_normal(total)
        rumble = lowpass(w, 160, 4) * (0.35 + 0.65 * s)
        dark = sosfilt(butter(2, [300, 1600], btype='band', fs=SR, output='sos'), w)
        brightn = sosfilt(butter(2, [2500, 9000], btype='band', fs=SR, output='sos'), rng.standard_normal(total))
        wash = dark * (0.15 + 0.5 * s) + brightn * (0.05 + 0.9 * s ** 2)
        out[:, ch] = rumble / (np.std(rumble) + 1e-9) * 0.2 + wash / (np.std(wash) + 1e-9) * 0.22
    return out


def render_swells(swells, total):
    buf = np.zeros((total, 2))
    for sw in swells:
        L = sw['len']
        n = int(L * SR)
        tt = np.linspace(0, 1, n)
        env = tt ** 2.6
        tail = int(0.35 * SR)
        x = np.zeros((n + tail, 2))
        for ch in range(2):
            nz = bandnoise(n, 1200, 9000) * (0.3 + 0.7 * tt)
            x[:n, ch] = nz / (np.std(nz) + 1e-9) * env
        x[n:] = x[n - 1] * np.linspace(1, 0, tail)[:, None] ** 3
        i = int((sw['end'] - L) * SR)
        j = min(total, i + len(x))
        if i < 0:
            continue
        buf[i:j] += x[:j - i] * sw.get('gain', 1.0)
    return buf


def reverb_ir(sec=3.0, damp=4500):
    n = int(sec * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    for ch in range(2):
        nz = rng.standard_normal(n)
        lp = lowpass(nz, damp, 1)
        lp2 = lowpass(nz, 1200, 1)
        mix = np.clip(t / sec * 1.8, 0, 1)           # darker as it decays
        ir[:, ch] = (lp * (1 - mix) + lp2 * mix * 2.5) * np.exp(-6.9 * t / sec)
    ir[: int(0.012 * SR)] = 0                        # pre-delay
    return ir / np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))


def add_reverb(x, send, ir):
    wet = np.stack([oaconvolve(x[:, ch], ir[:, ch])[: len(x)] for ch in range(2)], 1)
    return x + send * wet


def peaking(f0, gain_db, q):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = np.array([1 + al * A, -2 * np.cos(w), 1 - al * A])
    a = np.array([1 + al / A, -2 * np.cos(w), 1 - al / A])
    return np.concatenate([b / a[0], a / a[0]])[None, :]


def eq(x, bands):
    for f0, g, q in bands:
        x = sosfilt(peaking(f0, g, q), x, axis=0)
    return x


def automation(points, total):
    """points [(t, db)] -> per-sample gain, linear in dB between points."""
    pts = sorted(points)
    ts = np.array([p[0] for p in pts])
    ds = np.array([p[1] for p in pts])
    t = np.arange(total) / SR
    return 10 ** (np.interp(t, ts, ds) / 20)

# ---------------------------------------------------------------- the score


def snap_sections(plan):
    beat = 60.0 / plan['bpm']
    secs = plan['sections']
    out, cur = [], 0.0
    for i, s in enumerate(secs):
        start = cur
        if i + 1 < len(secs):
            tgt = secs[i + 1]['target']
            nb = max(2, int(round((tgt - start) / beat / 2)) * 2)
        else:
            nb = int(np.ceil((plan['end'] - start) / beat))
        out.append({**s, 'start': round(start, 3), 'beats': nb, 'end': round(start + nb * beat, 3)})
        cur = start + nb * beat
    return out, beat


def treble_pool(pcs, lo, hi):
    want = {PC[p] for p in pcs}
    return [x for x in range(lo, hi + 1) if x % 12 in want]


def ostinato(chord, t0, beat, nbeats, vel, density, harp, bass, bar_i, lo=69, hi=84, style='kora'):
    root, pcs, _ = CHORDS[chord]
    r = m(root)
    pool = sorted(treble_pool(pcs, lo, hi), reverse=True)
    lilt = 0.03 * beat
    if style == 'kora':
        e = beat / 2
        steps = int(nbeats * 2)
        thumbs = {0: r, 3: r + 7, 6: r + 12}
        order = [0, 2, 1, 3, 2] if bar_i % 2 == 0 else [1, 3, 0, 2, 4]
        fingers = [1, 2, 4, 5, 7]
        keep = {'full': set(range(8)), 'half': {0, 2, 3, 5, 6}, 'thin': {0, 3, 5}}[density]
        for s in range(steps):
            p = s % 8
            if p not in keep:
                continue
            t = t0 + s * e + (lilt if s % 2 else 0) + rng.normal(0, 0.006)
            if p in thumbs:
                bass.append({'t': t, 'midi': thumbs[p], 'vel': vel * (1.0 if p == 0 else 0.72) * rng.uniform(.9, 1.05),
                             'pan': -0.1, 'dur': 3.5 if p == 0 else 2.2})
            else:
                idx = order[fingers.index(p)] % len(pool)
                harp.append({'t': t, 'midi': pool[idx], 'vel': vel * 0.62 * rng.uniform(.85, 1.05),
                             'pan': 0.35 if s % 2 else -0.25, 'dur': 3.2})
    else:  # 'lamp': quarter-note bass, triplet arpeggio rising and falling
        tr = beat / 3
        seq = sorted(treble_pool(pcs, 57, 76))
        cyc = seq + seq[-2:0:-1]
        bass.append({'t': t0, 'midi': r, 'vel': vel, 'dur': 5.0, 'pan': 0})
        for s in range(int(nbeats * 3)):
            if density == 'thin' and s % 3:
                continue
            if density == 'half' and s % 3 == 2:
                continue
            t = t0 + s * tr + rng.normal(0, 0.006)
            harp.append({'t': t, 'midi': cyc[(s + 2 * bar_i) % len(cyc)], 'vel': vel * 0.55 * rng.uniform(.85, 1.05),
                         'pan': 0.3 * np.sin(s), 'dur': 3.0})


def counter(chord, t0, beat, nbeats, vel, harp):
    for b, note, ln in COUNTER.get(chord, []):
        if b >= nbeats:
            continue
        harp.append({'t': t0 + b * beat + rng.normal(0, 0.004), 'midi': m(note), 'vel': vel, 'pan': 0.15,
                     'dur': min(4.0, ln * beat + 2.0)})
        harp.append({'t': t0 + b * beat + 0.012, 'midi': m(note) - 12, 'vel': vel * 0.55, 'pan': -0.2,
                     'dur': min(4.0, ln * beat + 2.0)})


def pad_voicing(chord, air=True):
    _, _, v = CHORDS[chord]
    return [m(x) for x in v if air or m(x) < 60]


def bars_of(sec, beat, prog):
    """[(chord, t0, nbeats, bar_index)] over the section, half bars allowed at the end."""
    out, b, i = [], 0, 0
    while b < sec['beats']:
        nb = min(4, sec['beats'] - b)
        out.append((prog[i % len(prog)], sec['start'] + b * beat, nb, i))
        b += nb
        i += 1
    return out


def compose(plan):
    secs, beat = snap_sections(plan)
    style = plan.get('style', 'kora')
    arc = plan.get('arc', {})
    harp, bass, pads, swells = [], [], [], []
    gains = {k: [] for k in ('sea', 'bass', 'harp', 'pad', 'swell')}
    final_t = None
    S = {s['name']: s for s in secs}

    def g(name, t, ramp, **db):
        # hold the previous level up to t, then ramp to the new one over `ramp` seconds
        for k, v in db.items():
            prev = gains[k][-1][1] if gains[k] else v
            gains[k].append((t, prev))
            gains[k].append((t + max(ramp, 0.01), v))

    for s in secs:
        nm, t0, nb = s['name'], s['start'], s['beats']
        lvl = arc.get(nm, {})
        if nm == 'intro':
            ev = [(0, 'D3', .85), (0, 'D2', .5), (2.5, 'A3', .5), (5, 'D4', .6), (7, 'C4', .45), (8, 'A3', .6),
                  (8, 'D2', .4), (11, 'F3', .5), (13, 'E4', .45), (16, 'D3', .8), (16, 'D2', .45), (18.5, 'A3', .5),
                  (21, 'F4', .5), (24, 'D4', .45), (28, 'A3', .45), (28, 'D2', .35), (32, 'C4', .4),
                  (36, 'D3', .7), (36, 'D2', .45), (38.5, 'A3', .5), (40, 'D4', .55), (42, 'F4', .5),
                  (44, 'E4', .5), (44, 'D2', .45), (46, 'C4', .45), (47, 'A3', .5)]
            for b, note, v in ev:
                if b + 1 >= nb - 1:
                    continue
                nt = {'t': t0 + (b + 1) * beat, 'midi': m(note), 'vel': v, 'pan': rng.uniform(-.3, .3), 'dur': 5.0}
                (bass if m(note) < 48 else harp).append(nt)
            drone_t = t0 + 36 * beat if nb > 40 else t0 + nb * beat * 0.7
            pads.append((drone_t, s['end'], [m('D2'), m('A2')], 1.0, 0.2))
            g('sea', 0, 0, sea=lvl.get('sea', -5))
            g('intro', 0, 0, harp=lvl.get('harp', -7), bass=lvl.get('bass', -9), pad=-14, swell=0)
        elif nm == 'myth':
            g('myth', t0, beat * 2, sea=lvl.get('sea', -7), harp=-9, bass=-8, pad=-12)
            for b, note, v in [(0, 'D2', .8), (4, 'Bb1', .7), (8, 'C2', .7)]:
                if b < nb - 1:
                    bass.append({'t': t0 + b * beat, 'midi': m(note), 'vel': v, 'dur': 5.0})
            for b, note, v in [(0, 'A3', .6), (1.5, 'D4', .5), (2, 'F4', .55), (4, 'F3', .55), (5.5, 'Bb3', .5),
                               (6, 'D4', .55), (8, 'E4', .5)]:
                if b < nb - 1:
                    harp.append({'t': t0 + b * beat, 'midi': m(note), 'vel': v, 'pan': rng.uniform(-.3, .3), 'dur': 4.5})
            pads.append((t0, s['end'] - 0.9 * beat, [m('D2'), m('A2'), m('D5'), m('A5')], 1.0, 0.3))
            # the breath: the last beat before the turn drops to sea only
            br = s['end'] - 1.3
            gains['pad'] += [(br, -12), (br + 0.6, -32)]
            gains['harp'] += [(br, -9), (br + 0.5, -26)]
            gains['bass'] += [(br, -8), (br + 0.5, -26)]
            gains['sea'] += [(br, lvl.get('sea', -7)), (br + 0.8, -15)]
        elif nm in ('voyage', 'voyage_b', 'proof', 'recap', 'cloud_lift'):
            prog = {'voyage': ['Dm', 'C', 'Bb', 'C'],
                    'cloud_lift': ['F', 'C', 'Bb', 'C'],
                    'voyage_b': ['Dm', 'Bb', 'Gm', 'A', 'Dm', 'F', 'C', 'Bb'],
                    'proof': ['Bb', 'C', 'Dm', 'C'],
                    'recap': ['F', 'C', 'Dm', 'Bb']}[nm]
            lift = nm in ('cloud_lift', 'recap')
            base_v = lvl.get('vel', {'voyage': .62, 'cloud_lift': .8, 'voyage_b': .6, 'proof': .6, 'recap': .85}[nm])
            entry = 0.08 if nm in ('voyage', 'cloud_lift', 'recap') else beat * 2
            g(nm, t0, entry, sea=lvl.get('sea', -14), harp=lvl.get('harp', 0 if lift else -1),
              bass=lvl.get('bass', 2 if lift else -2), pad=lvl.get('pad', -3 if lift else -8))
            bars = bars_of(s, beat, prog)
            for ch, bt, bn, bi in bars:
                dens = 'full'
                v = base_v
                if nm == 'proof':
                    dens = 'half' if bi == 0 else 'full'
                    v = base_v + 0.06 * bi
                if nm == 'voyage' and bi == 0:
                    v = base_v + 0.1                  # the turn's downbeat lands
                ostinato(ch, bt, beat, bn, v, dens, harp, bass, bi, style=style)
                if lift and style == 'kora':
                    counter(ch, bt, beat, bn, 0.6, harp)
                    bass.append({'t': bt + 0.01, 'midi': m(CHORDS[ch][0]) + 12, 'vel': 0.6, 'dur': 5.0, 't60': 7.0})
                pads.append((bt, bt + bn * beat + 0.3, pad_voicing(ch), 1.0, 0.55 if lift else 0.35))
            if nm == 'proof' and style == 'kora':    # a rising run into the recap
                last = bars[-1]
                run = [m(x) for x in ('A4', 'C5', 'D5', 'E5', 'F5', 'G5', 'A5', 'C6')]
                for k, nn in enumerate(run):
                    tt = s['end'] - (len(run) - k) * beat / 4
                    if tt > last[1]:
                        harp.append({'t': tt, 'midi': nn, 'vel': 0.45 + 0.05 * k, 'pan': -0.4 + 0.1 * k, 'dur': 3.0})
            if nm in ('voyage', 'voyage_b', 'proof'):
                nxt = {'voyage': 'cloud_lift', 'voyage_b': None, 'proof': 'recap'}[nm]
                if nxt and nxt in S:
                    swells.append({'end': S[nxt]['start'], 'len': 2 * beat * 2, 'gain': 0.5})
                    gains['pad'] += [(s['end'] - 4 * beat, lvl.get('pad', -7)), (s['end'] - 0.05, -2)]
        elif nm == 'hood':
            g('hood', t0, beat * 4, sea=lvl.get('sea', -11), harp=-6, bass=-13, pad=-10)
            prog = ['Dm', 'Dm', 'Bb', 'Bb']
            hi_notes = ['D5', 'A4', 'F5', 'E5', 'D5', 'C5', 'A4', 'F4']
            k = 0
            for ch, bt, bn, bi in bars_of(s, beat, prog):
                bass.append({'t': bt, 'midi': m(CHORDS[ch][0]), 'vel': 0.55, 'dur': 5.0})
                for hb in (0, 2):
                    if hb < bn:
                        harp.append({'t': bt + hb * beat + 0.4, 'midi': m(hi_notes[k % 8]), 'vel': 0.5,
                                     'pan': rng.uniform(-.4, .4), 'dur': 4.0})
                        k += 1
                pads.append((bt, bt + bn * beat + 0.3, pad_voicing(ch), 1.0, 0.3))
        elif nm == 'close':
            ft = plan.get('events', {}).get('final_pluck', t0 + 6 * beat)
            fb = max(2, int(round((ft - t0) / beat)))
            final_t = t0 + fb * beat
            g('close', t0, beat, sea=lvl.get('sea', -10), harp=-2, bass=-2, pad=-3)
            # swell: rolled Bb arpeggios crescendo, then C in sixteenths, into the D major pluck
            nb_bb = max(0, fb - 2)
            pads.append((t0, t0 + nb_bb * beat + 0.2, pad_voicing('Bb'), 1.0, 0.6))
            pads.append((t0 + nb_bb * beat, final_t + 0.1, pad_voicing('C'), 1.15, 0.75))
            up_bb = [m(x) for x in ('D4', 'F4', 'Bb4', 'C5', 'D5', 'F5')]
            for k in range(nb_bb * 2):
                harp.append({'t': t0 + k * beat / 2, 'midi': up_bb[k % 6], 'vel': 0.5 + 0.3 * k / max(1, nb_bb * 2),
                             'pan': -0.3 + 0.12 * (k % 6), 'dur': 3.0})
            up_c = [m(x) for x in ('C4', 'E4', 'G4', 'C5', 'D5', 'E5', 'G5', 'C6')]
            for k in range(8):
                harp.append({'t': t0 + nb_bb * beat + k * beat / 4, 'midi': up_c[k], 'vel': 0.55 + 0.04 * k,
                             'pan': -0.35 + 0.1 * k, 'dur': 3.0})
            bass.append({'t': t0, 'midi': m('Bb1'), 'vel': 0.75, 'dur': 5.0})
            bass.append({'t': t0 + nb_bb * beat, 'midi': m('C2'), 'vel': 0.8, 'dur': 4.0})
            swells.append({'end': final_t, 'len': max(2.0, fb * beat), 'gain': 0.8})
            # the last pluck: D major, rolled, left to ring
            roll = ['D3', 'A3', 'D4', 'F#4', 'A4', 'D5', 'F#5']
            bass.append({'t': final_t, 'midi': m('D2'), 'vel': 0.85, 'dur': 12.0, 't60': 9.0})
            bass.append({'t': final_t + 0.02, 'midi': m('A2'), 'vel': 0.7, 'dur': 10.0, 't60': 8.0})
            for k, nn in enumerate(roll):
                harp.append({'t': final_t + 0.03 + 0.03 * k, 'midi': m(nn), 'vel': 0.75 - 0.035 * k,
                             'pan': -0.4 + 0.13 * k, 'dur': 9.0, 't60': 7.0})
            pads.append((final_t, final_t + 6.0, pad_voicing('D'), 0.9, 0.4))
            end = plan['end']
            gains['pad'] += [(final_t - 0.2, -2), (final_t + 0.05, -5)]
            gains['sea'] += [(final_t, lvl.get('sea', -10)), (final_t + 4, -8), (end - 9, -12), (end, -60)]
            for k in ('harp', 'bass', 'pad'):
                gains[k] += [(end - 6, gains[k][-1][1]), (end, -60)]
    return secs, beat, harp, bass, pads, swells, gains, final_t


def render(plan, out, stems_dir=None, sections_out=None, sections_only=False):
    secs, beat, harp, bass, pads, swells, gains, final_t = compose(plan)
    if sections_only:
        return write_sections(plan, out, secs, beat, swells, final_t, sections_out)
    total = int(plan['end'] * SR)
    print(f"{plan.get('name', '?')}: {len(harp)} harp, {len(bass)} bass, {len(pads)} pad chords, bpm {plan['bpm']}")
    ir = reverb_ir(3.2)
    voice_clear = [(350, -4.0, 0.9), (2600, -2.0, 1.1)]
    st = {}
    st['harp'] = eq(highpass(add_reverb(render_plucks(harp, total, 'harp') * 1.23, 0.45, ir), 120), voice_clear)
    st['bass'] = eq(highpass(add_reverb(render_plucks(bass, total, 'bass') * 0.45, 0.25, ir), 35), [(350, -3.0, 0.9)])
    st['pad'] = eq(highpass(add_reverb(render_pad(pads, total) * 0.04, 0.35, ir), 40), voice_clear + [(1200, -2.0, 1.0)])
    st['sea'] = eq(highpass(render_sea(total) * 0.12, 30), [(2600, -2.0, 1.0)])
    st['swell'] = add_reverb(render_swells(swells, total) * 0.05, 0.3, ir)
    for k in st:
        pts = gains.get(k) or [(0, 0)]
        if k == 'swell':
            pts = [(0, 0)]
        st[k] = st[k] * automation(pts, total)[:, None]
    fade = np.ones(total)
    fi = int(1.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi) ** 2
    for k in ('sea', 'pad', 'swell'):           # plucks start clean so the cold open's first note is heard
        st[k] *= fade[:, None]
    mix = sum(st.values())
    peak = np.max(np.abs(mix))
    scale = 10 ** (-2.0 / 20) / peak                  # -2 dBFS sample peak ~= -1.5 dBTP after true-peak check
    mix *= scale
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sf.write(out, mix.astype(np.float32), SR, subtype='PCM_24')
    print(f"wrote {out} ({total / SR:.1f}s, peak scale {20 * np.log10(scale):+.1f} dB)")
    if stems_dir:
        os.makedirs(stems_dir, exist_ok=True)
        for k, x in st.items():
            sf.write(os.path.join(stems_dir, f"{k}.flac"), (x * scale).astype(np.float32), SR, subtype='PCM_24')
        print(f"stems -> {stems_dir}")
    write_sections(plan, out, secs, beat, swells, final_t, sections_out)


def write_sections(plan, out, secs, beat, swells, final_t, sections_out):
    if sections_out:
        res = {'file': os.path.basename(out), 'name': plan.get('name'), 'bpm': plan['bpm'],
               'beat_s': round(beat, 4), 'bar_s': round(4 * beat, 4), 'duration': plan['end'],
               'note': 'Section starts are snapped to the bar grid (half bars allowed) from each target. '
                       'To re-time, edit targets in the plan and re-render, or cut/repeat whole bars inside a '
                       'section (never across the close).',
               'sections': {}}
        for s in secs:
            nbars = s['beats'] / 4
            res['sections'][s['name']] = {
                'start': s['start'], 'end': min(s['end'], plan['end']), 'target': s['target'],
                'scenes': s.get('scene', ''), 'bars': nbars,
                'bar_starts': [round(s['start'] + 4 * beat * i, 3) for i in range(int(np.ceil(nbars)))
                               if s['start'] + 4 * beat * i < plan['end']]}
        ev = {}
        if 'myth' in {s['name'] for s in secs}:
            me = next(s for s in secs if s['name'] == 'myth')['end']
            ev['breath_before_turn'] = [round(me - 1.3, 3), round(me, 3)]
        ev['swell_peaks'] = [round(sw['end'], 3) for sw in swells]
        if final_t is not None:
            ev['final_pluck'] = round(final_t, 3)
        res['events'] = ev
        json.dump(res, open(sections_out, 'w'), indent=1)
        print(f"sections -> {sections_out}")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    a = sys.argv
    plan = json.load(open(a[1]))
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    render(plan, opt('--out', 'music_bed.wav'), opt('--stems'), opt('--sections'), '--sections-only' in a)
