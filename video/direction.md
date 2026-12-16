# Round Check film: creative direction

**Style: hybrid, built-world opening (3D world explainer) + Apple-minimal product beats.** Reason: the pain (a
liquidation preference) is invisible maths and the user may not record anything, so a built world explains it in
seconds and needs no footage; the product beats stay the real app, flat and readable.

**Idea in one sentence.** An exit is a pour of money down a waterfall; the founder marks where she thinks her glass
will fill, and Round Check shows where it really stops, and why.

## 1. The world: the liquidation waterfall, as glassware
The term "waterfall" is literal in venture finance (the payout order at an exit). The film builds it: a clean lab
bench of clear glass vessels on the app's off-white ground.
- At the top, the **exit** pours in (a stream of the app's blue liquid, labelled "EUR 20M exit").
- First basin: **the preference** (Investor 1's 1x, then participation up to the cap) fills first.
- Overflow runs to a rack of **holders' glasses**: Founder A, Founder B, ESOP, Angel 1, sized by ownership.
- On Founder A's glass, a thin **amber guess line**: what she locked before the maths.
- Palette from the app (`.streamlit/config.toml`): ground `#FAFAF7`, surface `#EEF1F4`, ink `#1F2933`, the liquid
  and brand `#2F5D8A`. Amber `#C98A2B` only ever means *the founder's own guess or choice*. Muted brick `#9B3B2E`
  only ever means *not modelled / dropped / refused*. Nothing else gets colour.
- Texture: glass caustics (soft moving light patterns on the bench), a fine measuring-cylinder graduation on every
  vessel (hairline ticks), no paper, no ink.

## 2. Signature transition: "the fill"
The liquid level rises up through the whole frame as a moving meniscus line with graduation ticks riding on it
(like the inside of a measuring cylinder); the old scene is below the surface (refracted, darkened, slightly
wobbling), and the next scene is revealed above the line as the surface passes the top. Frame-driven sine wobble
on the surface. Used at the four section changes: world -> product (0:12), checkpoints -> reveal (0:50),
reveal/decisions -> what-if (1:22), proof -> recap (2:32). Sound: a short pour rising in pitch (a filling glass),
ending on a soft glass "tink".

## 3. The moment people remember (~0:52-1:04)
The €20M pours. The preference basin swallows the first stream; the overflow reaches Founder A's glass and **stops
below her amber guess line**. The gap between line and liquid is measured on the glass graduation (guess vs maths,
from facts.json), and a label names the term that drained it. Then the glass **match-cuts** into the real Reveal
step in the app: the same two numbers in the same place on screen.
Callback in the what-if beat: the same rack re-pours twice side by side ("capped at 2x" / "1x non-participating");
both glasses rise by the same amount, each change chip carrying her quoted words. The "board seat" chip stays dry
and brick-red: **Not modelled**. Close: her glass, her line, and the question again.

## 4. 3D places (at least three)
1. The waterfall bench (bespoke `Waterfall.tsx`; built as 2.5D layered SVG with a moving camera for now, frame-driven liquid levels and wobble; a true R3F glass pass is a later upgrade if time allows).
2. Under the hood (arch3d restyled as stacked glass trays, liquid packets descending): Founder's question ->
   Plan (free model) -> Verify (code) -> Repair (1 call) -> Founder confirms -> Round maths (plain Python) ->
   Scenarios + sensitivity. A packet that fails Verify turns brick and is sent back to Repair once; the "board seat"
   packet is set aside on a side tray labelled "Not modelled". Satellites: Groq, Gemini, OpenRouter :free, Ollama,
   regex.
3. The number made physical in the proof: held-out terms as 44 small test tubes filling (regex vs free model).

## 5. Look and motion
- Fonts: the app uses Streamlit's sans; the film uses **Inter Tight** (display, OFL) and **IBM Plex Mono** (numbers,
  quotes, OFL). Mono is for anything quoted from a document or computed by code.
- Story beats: warm light, slow (600 ms moves), shallow depth of field on glass. Product beats: flat, crisp, the
  real app in a light window on the ground, zoomed to the one line the voice names.
- One ease (`OUT` = cubic-bezier(0.16,1,0.3,1)), durations 150/300/600 ms, every label enters with a 12 px rise.
- Nothing static > 2 s: liquid always moving (surface wobble, slow pour), caustics drifting, camera drifting.

## 6. Sound identity
- Instrument: struck-glass bells (FM synthesis, slightly inharmonic, like a vibraphone played on wine glasses) over
  a warm low sine pad, ~92 bpm; a soft brushed pulse enters only for the what-if lift. Composed in code
  (`audio/compose.py`), so nothing to license and nothing for Content ID to match.
- Motif: three rising glass notes (the level rising). The signature fill is a rising pour that lands on a glass
  "tink"; every confirm/tick gets a quieter tink.
- Minor and sparse under the Trados line; warmer (major) from "This is Round Check"; the lift with the pulse under
  the what-if; ~1 s near-silence before the refusal line; the lift for the recap; resolve on the end card.
- Not the last films' sound: Holdfast was felt piano + strings at 84 bpm, Bag Autopsy cello drone + piano,
  Headcount plucked synth + clock tick at 96 bpm, Ulysses harp. No piano, no strings, no tick here.

## 7. Not repeating the last films
Holdfast: security paper, pen-stroke transition, strike-through. Bag Autopsy: dark morgue, lamp-pass sweep, toe
tags. Headcount: brass counting wheel, conic-hand sweep. Ulysses: paper sea chart, rope-and-knot, ink stamp.
This film: light glass and liquid, a rising-fill transition, no paper, no ink, no stamp, no dark room, no sweep.
The memorable shot is a *gap* (line vs level), not a strike or a stamp.
