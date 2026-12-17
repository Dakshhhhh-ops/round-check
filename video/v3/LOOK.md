# Round Check film v3 look: the paper ledger (after the user's Ulysses film)

The user rejected the dark neon/glow look ("too bad, completely change, take reference from my Ulysses video").
The reference: `C:/Users/daksh/OneDrive/Desktop/togglewars/ulysses/video/ulysses-demo-final.mp4`.
Stills of it: `C:/Users/daksh/AppData/Local/Temp/uly/uly.jpg` (contact sheet, one frame every 4 s) and
`C:/Users/daksh/AppData/Local/Temp/uly/full.jpg` (four full frames). Its Remotion source:
`C:/Users/daksh/OneDrive/Desktop/togglewars/ulysses/video/film_v3/src` (components/Marks.tsx, Panels.tsx,
PaperChart.tsx, Needle.tsx, scenes/Proof.tsx, EndCard.tsx, Story2D.tsx...). Borrow its craft, not its ship/rope/siren.

## What the Ulysses film does (copy this language)
- Daylight, warm paper ground, dark ink type. No glow, no neon, no bloom, no dark backgrounds, no 3D lighting effects.
- Content sits on white sheets with thin crop marks at the corners, soft paper shadow.
- Provenance label top-left of every evidence shot: hatched kind box + mono text ("REPLAY | recorded run · ...",
  "LAB SIMULATION | ..."). Ours: "LIVE APP | No-LLM mode · synthetic company", "REAL CASE | Trados · source: CRV".
- Big mono numbers with a small mono caps label above ("FLAGSMITH SAYS WINNING / 97.39%"), coloured by meaning.
- Ink stamps that land with a spring and ink spread (TOO EARLY, REFUSED, BEFORE START, CLI, GROUNDED).
- Serif (Source Serif) for story lines and quotes; condensed sans (IBM Plex Sans Condensed) for headings; mono for data.
- The real product UI shown clean, flat, readable, un-tinted, zoomed to the one line the voice names, with a plain
  navy outline box around it. Charts and diagrams draw themselves in ink in the order they are spoken.
- Captions: a small paper chip at the bottom, ink text, the spoken word in navy (already done in global.tsx).
- Calm, steady motion: slow push-ins, lines drawing, numbers counting, things rising 12 px and fading in (300 ms),
  one ease (OUT = bezier .16,1,.3,1). Nothing static over ~3 s, nothing flashy.

## Round Check's own world
The term sheet on the founder's desk. Paper documents, a ledger, a red pen (her guesses and her decisions), navy ink
(values checked by code), green (money that reaches her), red ink stamps (refusals, removed text).
Signature transition (done, in FilmV2.tsx): a red-pen rule draws across the page and the next sheet slides up.

## Shared parts (already written; import, don't redefine). src/v2/look.ts and src/v2/global.tsx
- `L`: paper #F4F2EC, sheet #FBFAF7, hairline #CFCAB9, rule #8C8574, ink #121518, steel #4B525A (graphite),
  navy #1F4E8C (code-checked / product primary), amber #9A4F00 (her guess, her call), green #1E6B3A (verified money),
  red #A3361F (stamps, refusals, losses). Old keys gold/cyan/violet map to amber/navy/hairline. Fonts: L.font
  (Plex Cond 500/600), L.serif (Source Serif), L.mono (Plex Mono 400/500). Never use font weights 700-900 for
  Plex Cond (only 500/600 exist); serif can use 400-700.
- `F` facts.json, `GUESS`, `eurM`, `eur`, `pct`, `tpl`: every number comes from these. Never type a number.
- global.tsx: `Ground` (paper), `FilmLayer`, `Captions`, `ramp`, `env`, `OUT`, `Chip` (ledger figure on a sheet),
  `Tag` (provenance label, "KIND · rest" → hatched KIND box), `Stamp` ({text, at(frame), x, y (centre px), size,
  color, rotate, seed, sub}), `ModelPill` ({on, text}), `Sheet` ({x,y,w,h,k} white sheet with crop marks).
- Timing: src/v2/timing.ts (BEATS, key words) and ../v2/timing.json; keep every scene's timings and word cues.
- Type sizes at 1080p: nothing under 26 px; body 36-44; headings 64-112. Keep the bottom ~140 px clear (captions).

## Rules
- Only edit the files you own. Ask (in your report) for any shared change.
- No three.js glow look. If a scene used @react-three/fiber, replace it with 2D SVG/HTML ink drawing unless a flat
  paper 3D object is clearly better; plain SVG is preferred (faster render too).
- Honesty: keep every label that says what a shot is (live app, No-LLM mode, synthetic, sped up, planted test
  document, held-out set). No AI/Claude credit anywhere.
- Check with stills: from video/film, `npx remotion still src/index.ts Film out/v3/<name>.jpg --frame=<n> --gl=swiftshader --timeout=240000`.
  Look at every still. Compare against the Ulysses stills. Iterate until it would sit naturally in that film.
- `npx tsc --noEmit` must pass. Do NOT run `npm run render` or git.
