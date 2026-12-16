# Devpost video fields: Round Check

Check the live form before pasting; field names vary. Times are from `video/v2/timing.json` (beats B01-B15,
generated from `video/narration/timeline.json`, total 176.8 s = 2:57). Line seconds are the caption start times in
`narration/timeline.json` `lines`; beat ids match `video/v2/BEATS.md` and scene ids `video/film/film.json`.

## Video demo link

[demo video - link after upload]

(Public or unlisted YouTube link, under 3:00: RULES.md row 1. The film runs 2:57.)

## What the video shows (paste into the video description field or "About" if asked)

A 2:57 walk-through of Round Check on a synthetic company, Nordlys Robotics SAS. Founder A locks three guesses before any maths runs, then confirms every term a free model read from her term sheet, each with a quote that code checks word for word. The reveal puts her guess (€7.5M at a €20M exit) next to the maths (€6.68M) and names the term behind each gap. She decides each conflict (deck ARR €600k vs model €456k) and each odd clause with a reason. Then she asks "what if I push back?" in her own words: the what-if agent turns it into scenarios, she confirms them, and the same round maths runs each one (a 2x cap on participation is worth €694k to her at €20M). A planted test term sheet tells the AI to set the preference to 1x: Round Check cuts the instruction, warns her, and she types the real value herself. The film ends with the pipeline (free models read, code checks, she decides, Python does the maths, €0 a run) and held-out results (33 of 44 terms with a free model and checks, 25 with regex alone). Every product shot is the real app, labelled with its mode; the money scenes are labelled illustrations.

## Short version (for a 200-character field, 191 characters)

Founder A locks her guesses, confirms every quoted term, decides each flag with a reason, then asks "what if I push back?" and sees the maths for each counter-offer. Synthetic data, €0 a run.

## Judging criteria -> where the film shows it

| Criterion (weight) | Second(s) in the film | What is on screen / said | Source of the time |
|---|---|---|---|
| Business value & time saved (25) | 0:00 | "Your startup sells for €20M. What do you take home?" | b01a 0.7 s |
| | 0:07-0:16 | Guess €7.5M vs her terms €6.68M | b02a 7.3 s, b02b 12.6 s |
| | 0:22 | Trados: $60M sale, common holders got nothing (CRV source chip) | b04a 22.9 s |
| | 1:10 | Deck ARR €600k vs model €456k | b09a 70.0 s |
| | 1:36 | "A 2x cap on participation is worth €694k to her." | b10d 96.0 s |
| | (not in film) | No minutes-saved claim: human study n=0 (docs/TIME_SAVED.md). The 45-action count is in the YouTube notes only | BEATS.md rules |
| Human judgment (20) | 0:37-0:44 | Checkpoint 1: three guesses locked before any maths | B06 37.7-44.7 s |
| | 0:44-1:00 | Checkpoint 2: every value with its quote, "She confirms each one" | B07 44.7-60.5 s |
| | 1:05 | Reveal: code names the term behind each gap | b08b 65.1 s |
| | 1:19 | Checkpoints 3-4: every conflict and odd clause needs her choice and a reason | b09b 78.9 s |
| | 1:29 | Checkpoint 5: she confirms the scenarios before any maths | b10b 88.7 s |
| | 2:01 | Preference not found after the guard, so she types 1.5x herself | b11d 121.9 s |
| Agent design & reliability (20) | 1:24-1:43 | What-if agent: her words -> scenarios -> her confirmation -> round maths, deltas and sensitivity | B10 84.3-102.5 s |
| | 1:43-2:06 | Planted prompt injection (held-out set 3): the pattern reader copied it, a guard was added, now the instruction is cut and she is warned | B11 102.5-127.7 s |
| | 2:06-2:23 | Under the hood: free models read and plan, code checks every quote, one follow-up for missing terms, plan -> verify -> repair -> confirm -> tools loop | B12 127.7-142.9 s |
| | 2:23-2:34 | Held-out set 2: regex 25 of 44 terms, free model with checks 33 | b13a 143.2 s, b13b 150.7 s |
| Frugality & accessibility (15) | 0:45 | "Now a free model reads the files." | b07a 45.0 s |
| | 2:18 | "And it costs nothing to run." On screen: free models, 3 calls a run | b12c 138.4 s |
| | 2:39-2:48 | Recap line: 5 of 5 planted conflicts caught, €0 a run | B14 159.6-168.3 s |
| UX (10) | 0:31-0:37 | Real app in the tilted frame, step indicator, documents loaded | B05 31.6-37.7 s |
| | 0:44-1:00 | Quote + page on each card, word-by-word check made visible | B07 |
| | 1:00-1:09 | Reveal card, split bar guess vs maths | B08 60.5-69.7 s |
| Docs & responsible AI (10) | 0:31 onward | "live app · No-LLM mode · synthetic company" label on every product take | film.json S05-S10 |
| | 1:43-2:06 | Injection take labelled "planted test document · held-out set 3" | film.json S11 |
| | 2:34 | "It still misses about one in 4, so she checks every term." | b13c 154.4 s |
| | 2:48-2:57 | Callback €6.68M, "Now she knows what she takes home, before she signs." End card: synthetic data, not legal or financial advice | B15 168.3-176.8 s |

## Numbers used above and their files

- €7.5M guess: `video/shots.json` `_guesses.payout_20m`; docs/DEVPOST.md.
- €6.68M, €20M, €600k, €456k, €693,758: `video/film/public/facts.json` (`sample`, `whatif[0]`); docs/DEVPOST.md.
- 33 / 44, 25 / 44, 1 in 4: `facts.json` `heldout2_hosted`, `heldout2_regex`; docs/EVAL_HELDOUT.md; docs/DEVPOST.md.
- 3 calls, €0: docs/AI_DISCLOSURE.md "Cost per run" (`eval/results_sample_hosted_2026-12-15.json`).
- 5 of 5 planted conflicts, 3 calls a run: `facts.json` `sample_hosted` (eval/results_sample_hosted_2026-12-15.json).
- Planted injection (set 3): docs/EVAL_HELDOUT.md "Prompt injection result"; `facts.json` `injection_line`.
- n=0, 45 actions: docs/TIME_SAVED.md.
