# Devpost video fields: Round Check

Check the live form before pasting; field names vary. Times come from `video/v2/timing.json` (total 171.7 s = 2:52).

## Video demo link

[demo video - link after upload]

(Public or unlisted YouTube link, under 3:00: RULES.md row 1. The film runs 2:52.)

Live app: https://round-check.onrender.com

## What the video shows (paste into the video description field or "About" if asked)

A 2:52 walk-through of Round Check on a made-up company, Nordlys Robotics SAS. One click loads its documents. Founder A locks three guesses before any maths runs, then checks only the unclear terms that change her numbers, one by one; the clear ones get one tick per document, next to their quotes. The reveal puts her guess (€7.5M at a €20M sale) next to the maths (€6.68M) and names the term behind each gap. The report opens with the number that matters: unusual clauses cost her €693,758. She got there in 11 actions, typing her own guesses. Then she gives the agent a goal in her own words: at least €7.3M if the company sells for €20M. She confirms it, the agent tries changes and learns from the results, code calculates each one, and it finds two ways to get there. She moves the sale price: a 2x cap on participation is worth €694k to her at a €20M sale and nothing at €10M. Nine open points follow, biggest cost first. Most take one click, accepting an unusual clause needs a typed reason, and what she leaves open never counts as accepted. She downloads the list for her investor or lawyer. The film ends with how it is built and held-out results (55 of 60 terms with a free model and checks, 20 with regex alone), plus what is not known yet: no time study with founders has been run. Every product shot is the real app, labelled with its mode; the money scenes are drawn.

## Short version (for a 200-character field)

Founder A locks her guesses, checks the unclear terms, sees unusual clauses cost her €693,758, then asks the agent how to reach €7.3M and moves the sale price. Made-up data, €0 a run.

## Judging criteria -> where the film shows it

| Criterion (weight) | Time | What is on screen / said |
|---|---|---|
| Business value & time saved (25) | 0:00-0:17 | €20M sale: guess €7.5M, her terms pay €6.68M |
| | 0:20 | Trados: $60M sale, common holders got nothing (CRV source on screen) |
| | 1:09 | "Unusual clauses cost her €693,758"; 1:16 "Eleven actions got her here." (8 with the example guesses) |
| | 1:34-1:48 | The sale-price slider: a 2x cap is worth €694k to her at €20M and nothing at €10M |
| | 2:40 | "Time saved? Not measured yet." (n=0, docs/TIME_SAVED.md) |
| Human judgment (20) | 0:36-0:43 | Three guesses locked before any maths |
| | 0:48-1:00 | The unclear terms one by one, then one tick per document |
| | 1:24 | She confirms the agent's reading before anything is calculated |
| | 1:48-2:02 | Nine open points; a typed reason to accept an unusual clause; undecided is never accepted |
| Agent design & reliability (20) | 1:19-1:34 | Goal agent (free AI model, saved answer): her goal -> her yes -> it tries changes and learns from the results -> code calculates and keeps the smallest asks |
| | 2:10-2:22 | Free models read and plan; code checks every quote, asks once for anything missing, runs the maths |
| | 2:25-2:40 | Held-out set 5: regex 20 of 60 terms, free model with checks 55; misses about 1 in 12 |
| Frugality & accessibility (15) | 0:43 | It also works with AI off |
| | 2:22 | "And it costs nothing to run." |
| | 2:07 | The report on a phone, 375 px wide |
| UX (10) | 0:29-0:36 | One click loads the sample |
| | 1:48-1:54 | Biggest cost first, most decisions are one click |
| | 2:02 | One downloadable list |
| Docs & responsible AI (10) | 0:29 onward | Every app shot is labelled with its mode and "made-up company" |
| | 2:38 | "so compare the quotes" |
| | 2:48 | End card: live link, repo, made-up company, not legal or financial advice |

## Numbers used above and their files

See "Where each number comes from" in `youtube.md`.
