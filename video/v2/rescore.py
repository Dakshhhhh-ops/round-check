"""Re-pick each line's take with a number-aware Whisper match (Whisper writes "7.5", the script says "seven point five").

    C:/Users/daksh/venvs/tts/Scripts/python.exe video/v2/rescore.py [--only b02a,b04a] [--seeds 3]
Recomputes tts_takes.py's cache keys, transcribes every seed, copies the best to narration/takes/<id>.wav and
updates report.json with "score_num" (the number-aware match)."""
import soundfile as sf
import hashlib, json, re, subprocess, sys, difflib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build_narration import say_int, ONES  # noqa: E402

V = Path(__file__).resolve().parent.parent
T = V / "narration/takes"
DROP = {"euros", "euro", "dollars", "dollar", "and", "a", "the"}


def num_words(m):
    s = m.group(0).replace(",", "").lstrip("$€")
    w, _, frac = s.partition(".")
    return " " + say_int(int(w)) + ("".join(" point " + " ".join(ONES[int(d)] for d in frac)) if frac else "") + " "


def norm(t):
    t = t.lower().replace("%", " percent").replace("-", " ")
    t = re.sub(r"[$€]?\d[\d,]*(?:\.\d+)?", num_words, t)
    t = re.sub(r"\b([a-z]) (?=[a-z]\b)", r"\1", t)  # "a r r" / "a i" -> "arr" / "ai"
    t = t.replace("regix", "regex").replace("rejex", "regex").replace("tray doss", "trados").replace("trey doss", "trados").replace("roundcheck", "round check").replace("guest", "guessed")
    return [w for w in re.findall(r"[a-z']+", t) if w not in DROP]


def trim(path, pad=0.06):
    """Cut Chatterbox's leading/trailing silence (pauses live in the timeline, not in the take)."""
    import librosa
    y, sr = sf.read(str(path))
    _, (a, b) = librosa.effects.trim(y, top_db=40)
    sf.write(str(path), y[max(0, a - int(pad * sr)): b + int(pad * sr)], sr)


def score(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


if __name__ == "__main__":
    opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    only = set(opt("--only", "").split(",")) - {""}
    seeds = int(opt("--seeds", 3))
    if "--trim-only" in sys.argv:  # takes already picked: just cut their edge silence
        for ln in json.loads((V / "narration.json").read_text(encoding="utf-8")):
            trim(T / f"{ln['id']}.wav")
        sys.exit()
    lines = json.loads((V / "narration.json").read_text(encoding="utf-8"))
    rep = json.loads((T / "report.json").read_text(encoding="utf-8"))
    refsig = open(V / "refs/narrator_v2.wav", "rb").read()[:4096].hex()
    import torch  # noqa: F401  loads the CUDA dlls ctranslate2 needs on Windows
    from faster_whisper import WhisperModel
    asr = WhisperModel("small.en", device="cuda", compute_type="float16")
    for ln in lines:
        if only and ln["id"] not in only:
            continue
        sp = ln.get("spoken", ln["caption"])
        ex, cfg, temp = ln.get("exaggeration", 0.6), ln.get("cfg", 0.4), ln.get("temperature", 0.7)
        best = None
        for seed in range(seeds):
            key = hashlib.sha1(json.dumps([sp, seed, ex, cfg, temp, False, refsig]).encode()).hexdigest()[:16]
            p = T / "cache" / f"{ln['id']}_{key}.wav"
            if not p.exists():
                continue
            heard = " ".join(s.text for s in asr.transcribe(str(p), language="en", beam_size=5)[0])
            sc = max(score(sp, heard), score(ln["caption"], heard))
            dur = sf.info(str(p)).duration
            # among takes Whisper hears right (>= 0.97), keep the slowest: the film wants a calmer read
            rank = (sc >= 0.97, dur if sc >= 0.97 else sc)
            if not best or rank > best[3]:
                best = (sc, p, heard, rank)
        if not best:
            print(ln["id"], "no cached takes"); continue
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(best[1]), "-ar", "24000", "-ac", "1", str(T / f"{ln['id']}.wav")], check=True)
        trim(T / f"{ln['id']}.wav")
        rep[ln["id"]] = {"score": rep.get(ln["id"], {}).get("score"), "score_num": round(best[0], 3), "heard": best[2], "take": str(best[1])}
        print(f"{ln['id']:6} {best[0]:.3f}  {best[2].strip()[:90]}")
    (T / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
