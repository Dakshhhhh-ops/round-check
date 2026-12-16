# Research: what winning agent-hackathon films do, and what this film borrows

## 1. Winners measured (16 Dec 2026)
Downloaded at 480p with yt-dlp, measured with ffmpeg (scene cuts > 0.3, ebur128) and faster-whisper (small), contact
sheets every 2.5 s read by eye (product-first second is ±2.5 s). Files deleted after measuring. These are the
placed winners from `../../idea_research.md` §7 that had a film, plus Crossbeam (the skill's "winner to beat").
This hackathon is a first edition, so it has no past winners of its own.

| Film | Prize | Length | Product first | Cuts / avg shot | wpm (speech / total) | LUFS | Music | First sentence | Checkpoint / proof moment |
|---|---|---|---|---|---|---|---|---|---|
| ClaimCheck AI | IBM pre-TechXchange agentic, 1st | 3:17 | 85 s | 2 / 65 s | 199 / 171 | -18.6 | unclear | "Hi, I'm Suthi." | 2:41 claims labelled supported/refuted with evidence |
| Sure AI | WeMakeDevs FutureStack, Meta track | 13:20 | 0 s (landing), app ~40 s | 28 / 28 s | 143 / 111 | -24.7 | unclear | "Hey there, introducing you Sure AI, where you can build..." | 4:15 a human takes over the chat |
| Alert X | IBM Call for Code Oct 2025, 1st | 2:58 | 40 s | 20 / 8.5 s | 142 / 126 | -17.4 | bed | "Across the globe, cities are facing a growing wave of climate-driven disasters..." | 1:42 / 2:05 "Would you like to inform the authorities?" yes/no on screen, "upon approval from the user" |
| MicroSitePilot | Agno global agent hackathon | 2:12 | 55 s | 4 / 26 s | 146 / 111 | -33.5 | none | "So, hello everyone, here is the submission for the hackathon..." | none; output page at 1:50 |
| Crossbeam | Anthropic hackathon, 1st | 3:00 | 67 s | 35 / 5.0 s | 206 / 179 | -17.5 | unclear | "Everyone thinks California has a housing crisis." | 1:17 "action plan for approval"; 2:02 "10/13" |

Meta Global AI Hackathon 2026 winner library (the skill's artifact): not reachable from this session (artifact
lookup returned "not found"); `~/Downloads/meta-winner-films/` does not exist. Its findings are taken from the
skill's own summary: 10 of 14 ran 2:47-3:00; product on screen within 10 s; one artefact carried through; one deep
loop then a fast montage; the demo moment is a refusal; every number beside its baseline; provenance labels; model
named on screen while it works; sound mastered badly by most (only 3 of 14 near -14 LUFS).

## 2. Patterns they share
1. Speech starts in the first second; no silent cold open.
2. The 1st-place films run 2:58-3:17: the full 3 minutes is used.
3. The best two (Alert X, Crossbeam) set the problem with the world before any UI, and cut every 5-8.5 s.
4. Each names its agents/steps one by one, and the approval moment is a visible on-screen question.
5. The proof is the product's own output (verdict table, "10/13"), not a benchmark chart.

## 3. Weak spots to beat
- Product late (4 of 5 after 40 s; ClaimCheck at 85 s). Ours: product by ~0:12.
- Rushed reads (~200 wpm) and quiet masters (-24 to -33 LUFS). Ours: 135-150 wpm, -14 LUFS, music ducked 8-12 dB.
- Long single screen takes with processing dead time. Ours: dense UI never full frame, zoom on the spoken line.
- None shows a number against a baseline on held-out data. Ours: free model vs regex on held-out set 2 (and set 3).

## 4. What this film borrows (one line each)
- From Crossbeam: a contrarian/question first line and a fast recap at the end with music lifted.
- From Alert X: the approval question as its own on-screen moment (our "These are the changes I meant").
- From the Meta winners: the refusal as the demo moment (board seat "Not modelled", repair call fixing the first answer).
- From the Meta winners: model pill naming the free model while it works; provenance labels (live, replay, sped up).
- From ClaimCheck: each value with its evidence; but shown in the first 40 s, not at 2:41.

## 5. The person and the scale
- The person: a pre-seed/seed founder replying to a term sheet in the next 7 days (the repo's named buyer).
  Persona on screen: "Founder A, Nordlys Robotics SAS (synthetic)".
- The incident (sourced): Trados sold for $60M; preferred holders had a $57.9M preference and took $52.2M; common
  got nothing. CRV, https://www.crv.com/content/liquidation-preference (quoted in README).
- No market-size number is used: none is sourced in the repo, and the film doesn't need one.
