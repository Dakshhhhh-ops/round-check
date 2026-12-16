"""Per-section loudness of each candidate vs the sound map, and the fit at offset 0 (the composed position)."""
import json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
m = json.load(open(os.path.join(H, "..", "..", "v2", "sound_map.json")))
D = int(m["duration"]); c = np.zeros(D); bs = m["beats"]
for i, b in enumerate(bs):
    c[int(b["t"]):int(bs[i + 1]["t"] if i + 1 < len(bs) else D)] = b["energy"]
fc = (c - c.mean()) / c.std()
for v in sys.argv[1:] or "ABC":
    e = np.array(json.load(open(os.path.join(H, "candidates", f"beats_{v}.json")))["energy_db_per_sec"][:D], float)
    r = float(np.dot(fc[:len(e)], (e - e.mean()) / e.std()) / len(e))
    sec = " ".join(f"{b['name'][1:]}:{e[int(b['t']):int(bs[i+1]['t'] if i+1 < len(bs) else D)].mean():.0f}" for i, b in enumerate(bs))
    print(f"{v}: fit at 0 s = {r:+.2f} | {sec}")
