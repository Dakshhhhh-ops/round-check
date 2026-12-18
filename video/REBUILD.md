# Rebuild the film

Run from `round-check/` (Git Bash). Needs Python + Playwright, ffmpeg, Node (video/film has its node_modules).
The React app must be built (`web/frontend/dist`). `capture.py` starts its own server on :8604 and stops it; it
refuses to run if that port is taken. Run captures and the voice step one at a time: together they run out of memory.

```bash
# 1. record the takes -> video/raw/<take>_take.mp4 + .events.json
python video/capture.py --take main                             # the 5 steps, AI off
python video/capture.py --take phone                            # the report at 375 px, AI off
python video/capture.py --take whatif --ai --out whatif_ai_take # only the what-if question uses a free AI model (needs a key)
python video/capture.py --take goal --url https://round-check.onrender.com  # the goal scene (1:19), on the live site
for t in main phone whatif_ai goal; do cp video/raw/${t}_take.{mp4,events.json} video/film/public/captures/; done

# 2. only if the words change: numbers, narration, voice, captions, timing
cd video
bash v2/build_audio.sh <ids of changed lines>   # no ids: no new voice, only re-time. Log: narration/build_audio.log, ends AUDIODONE 0

# 3. render (1080p, ~25 min), mix to -14 LUFS, mux
(cd film && npm run render && npm run thumb)
python ~/.claude/skills/hackathon-video/scripts/mix.py mix.json   # writes master.wav
# the limiter keeps the AAC encode's true peak under -1 dBFS
ffmpeg -y -i film/out/film.mp4 -i master.wav -map 0:v -map 1:a -c:v copy -af "alimiter=limit=0.76:level=0" -c:a aac -b:a 320k -ar 48000 -movflags +faststart final.mp4

# 4. small copy and QA frames (one every 5 s)
ffmpeg -y -i final.mp4 -vf scale=-2:720 -c:v libx264 -b:v 760k -preset slow -c:a aac -b:a 128k -movflags +faststart final_720p.mp4
ffmpeg -i final.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -12   # expect I ~ -14 LUFS, true peak <= -1 dBFS
```

The camera in each footage scene pushes to the `box` of the beat named in `film/film.json` (`focus`), read from
`captures/<take>.events.json`. `film/src/v2/FootageFrame.tsx` never zooms past the scale at which that whole box fits,
so headings and numbers are not cropped. If a beat is missing in a take, the film shows a red "beat missing" tag.

## Progress, 18 Dec 2026 (final 5-step UI)

- [x] takes `main`, `phone`, `whatif_ai` recorded on the shipped build
- [x] narration, voice, captions, timing, music bed
- [x] camera and transitions reworked: one paper world, one app sheet, varied moves and emphasis (list below)
- [x] rendered, mixed (-14 LUFS, true peak under -1 dBFS), QA frame every 5 s; film is `final.mp4`, 171.7 s; the old Streamlit cut is `old/final_v3_streamlit.mp4`

### Every scene change and emphasis, with its device

| Film time | Change into the scene | Emphasis inside it |
|---|---|---|
| 0:00 money | opens on the figure | count-up, ledger bars, her guess mark |
| 0:17 title | red-pen rule | name wipes in |
| 0:20 Trados | camera moves down | bar fills, ink stamp |
| 0:29 one click | camera moves right | the pointer, then a travel to the guesses |
| 0:36 guesses | same sheet, page changes | typing, then the LOCKED stamp |
| 0:43 terms | same sheet, pulls back | margin bar, outline, dimmed surroundings, the tick itself |
| 1:00 reveal | same sheet, pulls back | none, then dimmed surroundings |
| 1:09 cost | same sheet | one figure card: her actions, 11 |
| 1:19 goal agent | same sheet | typing, pointer, dimmed surroundings, margin bar |
| 1:34 slider | same sheet, pulls back | the drag itself, then a close view of the two rows |
| 1:48 decisions | same sheet | outline, pointer, margin bar, dimmed surroundings |
| 2:02 the list | same sheet | none |
| 2:07 phone | leans through the sheet | none |
| 2:10 pipeline | camera moves down | boxes draw on their words |
| 2:25 results | camera moves right | cells fill, handwritten note |
| 2:44 ending | red-pen rule | guess struck out, end card |

Whooshes: four in the whole film (0:17, 0:29, 2:10, 2:44). Two stamps, one quieter. One bell.

`final_goal.mp4` (18 Dec, evening) is `final.mp4` with the goal scene and the set 5 results. Only frames 2297-3078 and 4165-5150
were rendered again (`remotion render ... --muted --frames=a-b`, cut at keyframes) and joined without re-encoding the rest.
The files from before are in `old/pre_goal/`.
