# Shot plan

Nothing needs a human recording. Every product shot is scripted: `video/capture.py` drives the local app with
Playwright, in No-LLM mode (no key, nothing leaves the machine). There is no live-model take today (OpenRouter free
cap used up, Ollama timed out), so the what-if (B10) uses the regex planner and B11 is the injection guard, not the refusal. Beat ids follow
`video/v2/BEATS.md`.

## Capture commands (run from the `round-check/` folder; PowerShell)

```powershell
$env:CHROME_PATH = "C:/Users/daksh/AppData/Local/ms-playwright/chromium-1259/chrome-win64/chrome.exe"  # also the default if it exists
# optional: another port if 8601 is busy (capture.py starts and stops its own streamlit there)
# $env:CAPTURE_PORT = "8611"

python video/capture.py --headed                 # main take: B05-B10 -> video/raw/roundcheck_take.*
python video/capture.py --take injection --headed  # B11 take     -> video/raw/injection_take.*
```

Drop `--headed` to run without a window. Window 1600x1000 CSS at device scale 1.2, so each take writes
`<out>.mp4` at 1920x1200, 30 fps (the app's centred column is widened to fill the window, cursor 54 px). Also
`<out>.events.json` (`[{t, beat, shot, box}]`, `shot` = B05-B11, box in 1920x1200 frame px) and `<out>.camera.json`
(`{"frame": [1920, 1200], "events": [...]}`, boxes only). On a failure the page text goes to `<out>.fail.txt`.

## After capture
The film side (film/src, film/film.json) belongs to the visuals agent: it reads the two MP4s and the
`camera.json` boxes by `shot`.

Make a contact sheet of each take before it goes into the edit:
`ffmpeg -i video/raw/injection_take.mp4 -vf "fps=1/3,scale=480:-1,tile=4x4" -frames:v 1 video/raw/injection_sheet.png`

## Before upload (5 minutes, your ears)
Listen to B08 (the reveal), B11 (the injection guard) and B14 (recap); those are the seconds the
automated checks can't judge.
