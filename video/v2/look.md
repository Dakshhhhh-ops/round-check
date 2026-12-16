# v2 look (visuals agent)

Code: `film/src/v2/` (registered as composition `Film` in `film/src/Root.tsx`; v1 scenes in `src/scenes/` are no longer registered).
Scene content: `film/film.json` (each scene spans beats, numbers are `{facts.path}` templates).

- Ground `#07080B` + blue-black vignette, drifting amber/green light leaks, animated grain (`global.tsx: FilmLayer`).
- Amber `#FFB020` = her guess, checkpoints, warnings. Green `#3DFF8F` = verified, maths, money that reaches her. Steel `#8FA3B8` secondary. Red `#FF4D4D` loss / injection only.
- Type: Inter Tight 900 for headlines (90–230 px), IBM Plex Mono for numbers/tags; nothing under 32 px.
- Captions: Inter Tight 800, 58 px, bottom-safe on a dark gradient, spoken word amber with glow.
- 3D (three via @remotion/three, all frame-driven): `Money3D` (B01/B02/B15 particle pour through glass basins, DOF-sized glow points), `Title` (particles settle into ROUND CHECK), `Pipeline3D` (B12 rail + what-if ring, slabs light on cue words, packets travel).
- Footage (`FootageFrame`): capture take in a tilted floating browser window, green rim light, floor reflection; one slot per focus beat, camera pushes to the beat's box (1.3–2.6x), rest dimmed, ring + scan line; provenance chip, "sped up Nx" while a compressed slot plays, Checkpoint badge.
- Transitions: "pour" (signature: gold particle sheet sweeps left to right, next scene behind its front) at B02→B03, B04→B05, B10→B11, B11→B12, B14→B15; "whip" (push + blur + amber flash) elsewhere.

Timing: `src/v2/timing.ts` reads `video/v2/timing.json` at bundle time (webpack alias in `remotion.config.ts`), accepts
`{beats:[{id,start,end,key_words|words:[{word|w,t}]}]}`; else BEATS.md times. Element cues use the `word` fields in film.json; a word not in timing.json falls back to a proportional time.

Checks: `cd film && npx remotion render src/index.ts Film out/v2chk --sequence --frames=a,b,c --image-format=jpeg && python sheet.py` → `out/v2_sheet.jpg`.
