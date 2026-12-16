# Round Check film v2: dark cinematic (contract for all agents)

The v1 draft was rejected: pale, low contrast, tiny text, placeholder cards, flat clip-art. v2 replaces the whole look.

## Look (fixed)
- Background near-black `#07080B` with a faint blue-black vignette and film grain. No cream, no pastel, no white cards.
- Accents: amber `#FFB020` (the founder's guess, warnings), electric green `#3DFF8F` (verified, the maths, money that reaches the founder), cold steel `#8FA3B8` for secondary text, red `#FF4D4D` only for loss/injection.
- Type: one heavy grotesk (Inter Tight 800/900 or Space Grotesk 700) for kinetic headlines, IBM Plex Mono for numbers and quotes. Headlines 90–180 px at 1080p; nothing under 32 px; numbers big.
- Real app footage in a floating, tilted 3D browser frame (perspective, soft green rim light, reflection on the floor) with the camera pushing in to the exact element the voice names. Dense UI never plays full frame unzoomed.
- Nothing static for more than ~2 s. Camera always drifting. Transitions with a cause: the money particles sweep across and become the next scene ("the pour wipe").
- Provenance labels on footage: "live app · No-LLM mode · synthetic company", "sped up 4x" when sped.

## Beats (target times; total ≤ 2:55, hard limit 3:00)
| id | time | picture | voice (gist) |
|---|---|---|---|
| B01 | 0:00–0:08 | Black. "€20,000,000" slams in, shatters into gold particles that start pouring (3D). | Your startup sells for twenty million euros. What do you take home? |
| B02 | 0:08–0:17 | 3D waterfall: particles pour into stacked glass basins; the investor's basin glows amber and fills first (preference + participation); Founder A's glass stops below her amber guess line. Chips: guess €7.5M → maths €6.68M. | She guessed seven and a half. The terms say less. |
| B03 | 0:17–0:22 | Title: ROUND CHECK, kinetic, particles settle into the letters. Sub: "Check the round before you sign." | This is Round Check. |
| B04 | 0:22–0:30 | Trados: "$60M sale" / "Common: $0" huge type, preference stack bar, source chip CRV. | Real case, Trados, sixty million sale, common got nothing. |
| B05 | 0:30–0:40 | Footage: files step, load sample company; tilted frame flies in; step indicator zoom. | She loads her term sheet, old SAFE, model, deck. |
| B06 | 0:40–0:52 | Footage: three guesses typed, Lock; zoom on the inputs; a lock glyph glows amber. Label "Checkpoint 1". | Before any maths, she locks her guesses. |
| B07 | 0:52–1:06 | Footage: term cards with quote + page; camera on one quote; green "verbatim" scan line; group tick. "Checkpoint 2". | Every value comes with its quote, checked word for word. She confirms each. |
| B08 | 1:06–1:20 | Footage: reveal cards; zoom on "Most of the gap: option-pool top-up"; a 3D bar splits guess vs maths. | The reveal names the term behind each gap. |
| B09 | 1:20–1:34 | Footage: ARR conflict €600k vs €456k + reason; participation clause with € cost; "Checkpoints 3 & 4". | Deck vs model, clause vs standard, each with her reason. |
| B10 | 1:34–1:54 | Footage: report, what-if question typed, two scenarios each tied to her words, "These are the changes I meant", deltas table, sensitivity. | She asks: what if? The agent turns her words into scenarios; she confirms; the maths runs. |
| B11 | 1:54–2:06 | Footage: planted test term sheet uploaded; red warning "removed text that reads like an instruction to an AI"; preference not found; she types 1.5x. Label "planted test document · held-out set 3". | A planted instruction tries to rewrite the terms. Round Check cuts it and warns her. |
| B12 | 2:06–2:22 | 3D glowing pipeline: free model → quote check → follow-up → founder → plain-Python maths; what-if loop plan → verify → repair → confirm → tools. "€0". | Under the hood: free models only read; code checks; she decides. |
| B13 | 2:22–2:34 | Proof: two rows of glowing cells, regex vs free model + checks, on documents the rules never saw (set 2 and set 3), misses shown dim. | On unseen documents: numbers from the eval files. |
| B14 | 2:34–2:45 | Recap kinetic lines (≤ 10 words each), strongest number last. | — |
| B15 | 2:45–2:54 | Callback to B01: the pour, her glass now marked with the maths line. End card: Round Check · github.com/Dakshhhhh-ops/round-check · synthetic data · not legal or financial advice. | Now she knows what she takes home, before she signs. |

## Rules
- Every number comes from `video/facts.py` → `film/public/facts.json` (eval files, sample maths). Never typed. No minutes saved claimed (n=0).
- No Claude/AI-tool credit anywhere. Free tools only. No git.
- Footage files arrive in `video/raw/` from `video/capture.py` (main session runs it): main take (B05–B10) and the injection take (B11), each with an events JSON of element boxes for the camera.
