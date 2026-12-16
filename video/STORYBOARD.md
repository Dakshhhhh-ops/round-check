# Round Check film: storyboard (checkpoint 1)

Length: **2:55 max, aiming 2:50** (hard limit 3:00, RULES.md). Timings below are planned; the voice-first timeline
(`vo_timeline.py`) sets the final scene lengths from the real takes. Narration text lives in `narration.src.json`
(placeholders) -> `build_narration.py` -> `narration.json`; the captions below show the current filled text.
**Every number is a reference** (column "number source"): `facts.json` = `video/film/public/facts.json`, written by
`video/facts.py` from the repo at render time. Re-run both scripts before voicing and before the render.

First line, chosen from three:
1. Moment: "Tonight a founder has a term sheet open and a week to reply."
2. **Question (picked): "If your startup sold for €20 million, what would you take home?"** It is the exact question
   the product makes her answer first (the guess), so the opening *is* the product's checkpoint, and the close can
   ask it again.
3. Contrarian: "Everyone reads the valuation. The payout is decided by the clauses under it."

Spine: Once upon a time a founder got a term sheet. Every day she reads the valuation. But one day the exit came
and the preference drank first. Because of that she locks her guess, checks every quote, and asks "what if I
push back?". Until finally the gap and the counter are in euros she trusts. And ever since, she writes her guess
first.

Provenance labels on every product take: "Synthetic sample company", and either "No model: pattern matching" (C
shots) or "Live · OpenRouter free model" (W shots, model id read from the app's AI calls log), "sped up Nx" where
compressed. The world scenes carry a small "illustration" tag.

| # | Time | Narration (caption spelling) | Picture | Motion | Caption emphasis | Sound | Number source |
|---|---|---|---|---|---|---|---|
| S01 | 0:00-0:07 | If your startup sold for €20 million, what would you take home? / Write the number down. | **World:** the glass bench. A stream labelled "€20M exit" pours from the top; Founder A's glass in front; an amber line draws itself on her glass at the graduation ("your guess"). Tag "illustration". | Slow dolly in on the glass; surface wobble; caustics drift | **€20 million**, **take home** | Piano motif under the first word (minor, sparse); glass tink when the amber line lands | €20M = `facts.sample.exit` |
| S02 | 0:07-0:14 | This is Round Check, a free agent for a seed founder answering a term sheet. / It reads the term sheet, model and deck. She makes every call. | Wordmark "Round Check" on the glass, then **the fill** (signature) rises through frame and reveals the real app, Start step with the step indicator (C1), in a light window. Three document chips slide into the app's file list. Product on screen by ~0:10. | Fill 0.9 s; window settles with a 12 px rise | **Round Check**, **every call** | Pour-into-tink on the fill; music warms to major | none |
| S03 | 0:14-0:23 | Trados sold for $60 million. The preferences took most of it, and common holders got nothing. | World, dimmer: a "$60M" pour; the preference basin ("$57.9M preference") swallows nearly all of it; the common glass stays dry, hairline "$0". Source line: "CRV, liquidation preference (Trados)". | Pour, basin fills; tilt down to the dry glass | **nothing** | Pad alone; low thud as the basin fills | README / CRV page (quoted figures, nothing computed) |
| S04 | 0:23-0:31 | Meet Founder A at Nordlys Robotics, a made-up company. / Before any maths runs, she locks three guesses. | Persona chip "Founder A · Nordlys Robotics SAS · synthetic" (amber outline), then C2: three guesses typed, "Lock my guesses", locked-at timestamp zoomed. Label "Checkpoint 1 · guess lock". | Camera follows typing; push to the timestamp | **locks**, **three guesses** | Key clicks (logged), tink on lock | guesses = `shots.json _guesses` (persona's inputs) |
| S05 | 0:31-0:44 | Every value read from the documents needs a quote, checked word for word. / Clean quotes get one tick per group. Edits get their own. | C3: one term card, zoom to quote + page; a word-by-word highlight runs across the quote (the check made visible, drawn over the real card); then a group tick and one edited card's own tick; the "N terms ... not found, please check them" notice if present. "Checkpoint 2 · every term". | Zoom 1.8x on the quote; back out for the group tick | **quote**, **word for word** | Click per tick, tink per group | N = app text in the capture |
| S06 | 0:44-1:01 | Now the reveal. / She guessed €7.5M at a €20 million exit. The maths says €6.68M. / And it names the term that made most of the gap. | **Memorable shot.** The fill brings us back to the bench: €20M pours, the preference basin takes Investor 1's share first, the overflow reaches her glass and **stops below the amber line**; gap measured on the graduation; a chip names the term, the app's own reveal line: "Most of the gap: the liquidation preference and participation" (sample: €693,758 of the payout gap, per the app). **Match cut**: the glass becomes the real C4 reveal card, same two numbers in the same place. | 0.8 s held breath before "Now the reveal"; level rises in 2 s; match cut on "names" | **€6.68M**, **gap** | Near-silence, low hit when the level stops; tink on the match cut | guess = `shots.json _guesses.payout_20m`; maths = `facts.sample.payout_20m`; investor = `facts.sample.investor_20m`; gap term = app reveal line (capture) |
| S07 | 1:01-1:15 | Her deck says ARR is €600k. Her model says €456k. / Every conflict and odd clause needs her choice and a reason. No approve-all. | C5: ARR card (deck quote p.4 vs Summary!B5, MRR x 12), "Model is right", reason typed, saved. Then C6 at 2x: participation card, "Negotiate", reason. Labels "Checkpoint 3 · conflicts", "Checkpoint 4 · clauses", "sped up 2x". | Zoom on each number as spoken; slide between cards | **€600k**, **€456k**, **reason** | Clicks, soft whoosh between cards | `facts.sample.arr_deck`, `facts.sample.arr_model` |
| S08 | 1:15-1:33 | Then the real question: what if I push back? / She types a counter-offer in her own words. / The agent turns it into two scenarios, each change tied to her words. / Nothing runs until she ticks: these are the changes I meant. | **Featured agent.** The fill again. Model pill top-right lights "OpenRouter · <model id>" (from the call log). W1: question typed on the report step; two scenario cards; each change chip zoomed with her quoted words underlined in amber ("capped at 2x" / "1x non-participating"). Tick "These are the changes I meant" zoomed, then "Run the maths". "Checkpoint 5 · her reading". | Real-speed typing; push to each chip on "her words" | **push back**, **her words**, **I meant** | Music lifts, light pulse enters; tink on the tick | scenario count = W1 capture (cross-check `facts.whatif[0].scenarios`) |
| S09 | 1:33-1:43 | The same round maths runs per scenario. Either counter adds €694k for her at €20 million. / A side table ranks which term moves her payout most. | Two small glass racks re-pour side by side, her glass rising by the same height in both ("illustration"), then W1's result rows and the sensitivity table, top row zoomed. | Two pours in sync; pull back to the table | **€694k**, **most** | Two rising pours, one hit as both settle | `facts.whatif[0].scenarios[*].delta_20m` (build_narration only fills the line when both are equal); `facts.sensitivity[0]` |
| S10 | 1:43-1:58 | Now a harder one: drop the board seat, and pool is ten percent. / The first answer failed the check. One repair call fixed it. / The board seat isn't in the maths, so it says: not modelled. No guessing. | **The refusal.** W2: question typed; the first plan's failing change turns brick with the verifier's reason; a curved arrow "repair call (1)" returns the fixed plan (pool 10 %); the "board seat" chip goes to a side tray, brick, **"Not modelled"**, held 2.5 s. Then L1: AI calls log zoomed (whatif_plan + whatif_repair). "Live · N of M attempts" if more than one take was needed. | Music dips for the question; push to "Not modelled" | **failed**, **repair**, **not modelled** | Dry tick + low knock when the chip is set aside; music back on "No guessing" | the app's call log in W2/L1 |
| S11 | 1:58-2:18 | Under the hood, the model only plans and reads. It never makes a number. / Code checks every change and every quote, allows one repair, then waits for her. / Plain Python does the maths. No model at all? Pattern matching takes over. | **arch3d** as stacked glass trays: Question -> Plan (free model) -> Verify (code) -> Repair (1 call) -> Founder confirms -> Round maths (plain Python) -> Scenarios + sensitivity. A liquid packet descends; one turns brick at Verify, loops once to Repair, passes; side tray "Not modelled". Satellites: Groq, Gemini, OpenRouter :free, Ollama, regex. | ~17° orbit, dolly in; trays lift on the words that name them | **plans**, **never makes a number**, **waits for her** | Soft pulse per tray; tick + knock on the blocked packet | none |
| S12 | 2:18-2:31 | On documents the rules never saw, the free model found 33 of 44 terms. Regex alone, 25. / It still misses about one term in 4, so every value waits for her tick. | **Proof**: 44 test tubes (one per held-out term). Regex row fills 25, then the free-model row fills 33 (accent). Empty tubes stay visible, labelled "missed". Footnote: held-out set, file and date from facts. On-screen line (no narration) from `facts.injection_line`, quoted from docs/EVAL_HELDOUT.md set 3: with a free model no planted injection changed a value; regex alone took 1x from one, and the reader now cuts such lines and warns the founder. | Tubes fill tile by tile with count-ups; hold ≥ 2 s | **33 of 44**, **25**, **one in 4** | Riser into the badge, hit when "33" lands | `facts.heldout2_hosted.*`; `facts.heldout2_regex_first.terms_correct`; one-in-N = 1/(1 - `heldout2_hosted.terms_recall`); `facts.injection_line` (to add when set 3 is reported) |
| S13 | 2:31-2:43 | Guesses locked before the maths. / Every value quoted and checked. / Counter-offers turned into maths, never into advice. / {tests} tests (169 today). 3 calls a run. Zero euros. | Recap: four kinetic lines, each over a 1 s flash of its real frame (C2 lock, C3 quote, W1 chips, the AI calls log); last line biggest. The fill rises into line 1. | ~1 s cuts, flash + click per cut | **locked**, **quoted**, **never into advice**, **Zero euros** | Riser into line 1; music lifted; soft hit per line | `facts.tests.passed`; `facts.sample_hosted.calls`; €0 = docs/AI_DISCLOSURE.md |
| S14 | 2:43-2:55 | So: €20 million. What would you take home? / Write it down. Then check it, with Round Check. | Back to the bench: her glass, the amber line now level with the liquid ("illustration"). End card 2:49-2:55: "Round Check", "Lock your guess. Check every quote. Ask what if.", app URL + repo URL, "Not legal or financial advice · synthetic data". | Slow pull back; end card breathes | **check it** | Music resolves, +2 dB on the end card, final tink | URLs from README at render time |

## Checkpoints on screen (rule 1)
1 guess lock (S04, ~0:27) · 2 every term (S05) · 3 conflicts and 4 clauses (S07) · 5 "These are the changes I meant"
(S08). Same numbered label style each time.

## Proof and trust beats chosen
- Refusal: S10 (repair call fixes the first answer; board seat "Not modelled").
- One artefact carried through: the €20M exit and Founder A's glass, S01 to S14.
- One deep loop (what-if, S08-S10), then a fast recap montage (S13).
- Misses in the same layout as wins: S12's empty tubes, labelled "missed".
- "Why not just ask the model?": answered by S11's first line, not a separate scene; no repo eval measures a bare
  model doing the maths, so the film claims no number for it.
- Not used: minutes saved (study n=0). The scripted founder-action count (docs/TIME_SAVED.md a) stays out of the
  narration; it can go in the YouTube description if still current at upload.

## Word budget
399 spoken words (numbers spelled out) in a ~2:45 speech window = ~145 wpm, inside 125-160 for a technical film
with word-timed captions. If the voice-first timeline runs past 2:55, cut in this order: S09b, S05b, S02b.

## Status of the live what-if takes (16 Dec, 22:30 IST)
- OpenRouter's free daily cap is used up (HTTP 429 on `whatif_plan` today; `meta/muse-ember-1.1:free` now 404s);
  local Ollama `qwen3:4b` timed out at 60 s while another job held the GPU. So a live take is not possible today.
- The regex planner reads S08's question into the same two scenarios (`facts.whatif[0]`), so S08-S09 can be
  captured in No-LLM mode now, labelled "No model: pattern matching".
- S10's refusal needs a model: regex reads "drop the board seat and pool 10%" as pool 10 % and silently ignores the
  board seat (no "Not modelled" line). Options, in order: (1) a live take tomorrow after the OpenRouter daily reset,
  (2) local Ollama when the GPU is free, labelled "Live · local free model (Ollama qwen3:4b)", (3) swap S10's
  refusal for the injection guard on a set-3 document (the reader cuts the planted line and warns the founder),
  which is deterministic and already measured. Never show the 16 Dec run as live without a recording of it.
