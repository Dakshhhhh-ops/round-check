"""Cut the demo film from the capture.py take: local Windows SAPI narration, ffmpeg edit, captions per checkpoint.

    python video/capture.py              # first: raw/roundcheck_take.mp4 + roundcheck_take.events.json
    python video/render.py               # then: video/round-check-demo.mp4 (1920x1080, H.264 + AAC)

Each paragraph of NARRATION.txt is one beat. Its shot is sped up or slowed to fit the spoken line.
Self-checks before rendering: the test count spoken in NARRATION.txt equals a fresh `python -m pytest -q`,
and the film is 180 s or less. Intermediates go to video/build/ (git-ignored).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V = ROOT / "video"
RAW = V / "raw"
BUILD = V / "build"
NAME = sys.argv[1] if len(sys.argv) > 1 else "roundcheck_take"  # capture.py --out name
TAKE = RAW / f"{NAME}.mp4"
OUT = V / "round-check-demo.mp4"
ARCH = ROOT / "docs" / "img" / "architecture.png"
FONT = "C\\:/Windows/Fonts/segoeui.ttf"
FONT_B = "C\\:/Windows/Fonts/segoeuib.ttf"
VOICE = "Microsoft Zira Desktop"
PAD = 0.7  # silence after each line, seconds
LABEL = "Synthetic sample company  |  No-LLM mode (regex), no key  |  Not legal or financial advice"

# One entry per NARRATION.txt paragraph: (id, source, caption). source = (from_event, to_event) in the take,
# "arch" for the architecture still, "end" for the end card.
BEATS = [
    ("hook", ("reveal", "ownership"), "The gap: her guess vs the maths"),
    ("files", ("files", "guesses"), "Round Check  |  sample company, made up"),
    ("cp1", ("guesses", "terms"), "Checkpoint 1: lock your guess"),
    ("cp2", ("terms", "reveal"), "Checkpoint 2: confirm every term, quote and page"),
    ("reveal", ("reveal", "conflicts"), "Reveal: guess vs maths"),
    ("cp3", ("conflicts", "clauses_ack"), "Checkpoint 3: deck vs model, decide with a reason"),
    ("cp4", ("clauses_ack", "report"), "Checkpoint 4: clauses vs public standards, you decide"),
    ("report", ("report", "end"), "Report: negotiate list, decision log, AI call log"),
    ("arch", "arch", ""),
    ("end", "end", ""),
]
END_LINES = [("Round Check", 110, FONT_B), ("github.com/Dakshhhhh-ops/round-check", 46, FONT),
             ("Free models only  |  Synthetic data", 46, FONT),
             ("Not legal or financial advice. You decide.", 40, FONT)]


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def duration(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         check=True, capture_output=True, text=True).stdout
    return float(out.strip())


def fresh_test_count() -> int:
    out = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, capture_output=True, text=True).stdout
    m = re.search(r"(\d+) passed", out)
    assert m, f"pytest printed no pass count:\n{out[-800:]}"
    print("pytest:", out.strip().splitlines()[-1])
    return int(m.group(1))


def tts(text: str, wav: Path):
    """Windows SAPI (System.Speech), fully offline. Text goes through a file, so no quoting issues."""
    txt = wav.with_suffix(".txt")
    txt.write_text(text, encoding="utf-8")
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SelectVoice('{VOICE}'); $s.Rate = 1; $s.SetOutputToWaveFile('{wav}'); "
          f"$s.Speak([IO.File]::ReadAllText('{txt}')); $s.Dispose()")
    sh(["powershell", "-NoProfile", "-Command", ps])


def esc(s: str) -> str:  # drawtext text= escaping
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def overlays(caption: str, speed: float) -> str:
    f = [f"drawbox=x=0:y=ih-54:w=iw:h=54:color=0x1F2933@0.82:t=fill",
         f"drawtext=fontfile='{FONT}':text='{esc(LABEL)}':x=24:y=h-40:fontsize=26:fontcolor=white"]
    if caption:
        f += [f"drawbox=x=0:y=0:w=iw:h=86:color=0x2F5D8A@0.93:t=fill",
              f"drawtext=fontfile='{FONT_B}':text='{esc(caption)}':x=(w-tw)/2:y=20:fontsize=46:fontcolor=white"]
    if speed > 1.3:
        f.append(f"drawtext=fontfile='{FONT}':text='sped up {speed:.1f}x':x=w-tw-24:y=h-40:fontsize=26:"
                 "fontcolor=0xFFD08A")
    return ",".join(f)


ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
       "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


def segment(i, beat, src, caption, wav, ev, out):
    d = duration(wav) + PAD
    audio = ["-i", str(wav)]
    af = ["-af", f"apad=whole_dur={d:.3f}"]
    if src == "arch":
        vin = ["-loop", "1", "-t", f"{d:.3f}", "-i", str(ARCH)]
        vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xFAFAF7"
    elif src == "end":
        vin = ["-f", "lavfi", "-t", f"{d + 1.5:.3f}", "-i", "color=c=0xFAFAF7:s=1920x1080:r=30"]
        d += 1.5
        y, parts = 330, []
        for text, size, font in END_LINES:
            parts.append(f"drawtext=fontfile='{font}':text='{esc(text)}':x=(w-tw)/2:y={y}:fontsize={size}:"
                         "fontcolor=0x1F2933")
            y += size + 44
        vf = ",".join(parts)
    else:
        a, b = ev[src[0]], ev[src[1]]
        speed = (b - a) / d
        vin = ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(TAKE)]
        # speed < 1 slows a mostly still screen; tpad holds the last frame if rounding leaves a gap
        vf = (f"setpts=PTS/{speed:.5f},tpad=stop_mode=clone:stop_duration=2,"
              f"scale=1920:1080,{overlays(caption, speed)}")
    sh(["ffmpeg", "-v", "error", "-y", *vin, *audio, "-vf", vf, *af, "-t", f"{d:.3f}",
        "-map", "0:v", "-map", "1:a", *ENC, str(out)])
    return d


def main():
    BUILD.mkdir(exist_ok=True)
    paras = [p.strip() for p in (V / "NARRATION.txt").read_text(encoding="utf-8").split("\n\n") if p.strip()]
    assert len(paras) == len(BEATS), f"NARRATION.txt has {len(paras)} paragraphs, BEATS has {len(BEATS)}"
    n = fresh_test_count()
    assert f"{n} passing tests" in paras[8], f"update NARRATION.txt beat 'arch' to '{n} passing tests'"
    ev = {e["beat"]: e["t"] for e in json.loads((RAW / f"{NAME}.events.json").read_text())}
    ev["end"] = min(ev["end"], duration(TAKE))
    segs, t, cues = [], 0.0, []
    for i, ((beat, src, cap), text) in enumerate(zip(BEATS, paras)):
        wav = BUILD / f"{i:02d}_{beat}.wav"
        tts(text, wav)
        seg = BUILD / f"{i:02d}_{beat}.mp4"
        d = segment(i, beat, src, cap, wav, ev, seg)
        cues.append({"beat": beat, "start": round(t, 2), "end": round(t + d, 2), "caption": cap})
        t += d
        segs.append(seg)
        print(f"{beat:7s} {d:6.2f} s  (film {t:6.2f} s)")
    assert t <= 180, f"film is {t:.1f} s, over 3:00: trim NARRATION.txt"
    lst = BUILD / "concat.txt"
    lst.write_text("\n".join(f"file '{s.as_posix()}'" for s in segs))
    sh(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
        "-movflags", "+faststart", str(OUT)])
    (BUILD / "cues.json").write_text(json.dumps(cues, indent=1))
    print(f"wrote {OUT} ({duration(OUT):.2f} s, {OUT.stat().st_size / 1e6:.1f} MB); cues in {BUILD / 'cues.json'}")


if __name__ == "__main__":
    main()
