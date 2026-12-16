# Round Check film v2: narration

Generated from `narration.src.json` → `build_narration.py` (numbers from `facts.py` → `film/public/facts.json`) → Chatterbox takes (`refs/narrator_v2.wav`) → `vo_timeline.py` with `v2/beats.json`. Regenerate this file; do not edit numbers by hand.

Film length 172.17 s. Speaking rate 157 wpm (trimmed takes), pitch range 14.3 semitones (p5–p95).

| beat | film time | line (caption spelling) | spoken (if respelled) | wpm | Whisper |
|---|---|---|---|---|---|
| B01 | 0.70–3.59 | Your startup sells for €20M. | Your startup sells for twenty million euros. | 153 | 1.00 |
| B01 | 4.14–5.76 | What do you take home? |  | 204 | 1.00 |
| B02 | 7.30–11.62 | Founder A guessed €7.5M. | Founder A guessed seven point five million euros. | 115 | 1.00 |
| B02 | 12.62–16.30 | Her terms pay her €6.68M. | Her terms pay her six point six eight million euros. | 168 | 1.00 |
| B03 | 17.47–19.40 | This is Round Check. |  | 134 | 1.00 |
| B03 | 20.04–22.13 | Check the round before you sign. |  | 183 | 1.00 |
| B04 | 22.93–25.87 | Trados sold for $60M. | Tray-doss sold for sixty million dollars. | 150 | 1.00 |
| B04 | 26.56–31.08 | The preferred holders were paid first. Common holders got nothing. |  | 137 | 1.00 |
| B05 | 31.93–37.02 | She loads her term sheet, her old SAFE, her model and her deck. |  | 158 | 1.00 |
| B06 | 38.00–41.98 | Before any maths runs, she writes down three guesses. |  | 141 | 1.00 |
| B06 | 42.64–44.13 | Then they're locked. |  | 134 | 1.00 |
| B07 | 45.00–47.59 | Now a free model reads the files. |  | 171 | 1.00 |
| B07 | 48.30–53.12 | Every value comes with its quote, checked verbatim against the page. |  | 141 | 1.00 |
| B07 | 53.75–57.48 | No quote, no value. She confirms each one. |  | 133 | 1.00 |
| B08 | 58.27–61.86 | Then the reveal: her guesses against the maths. |  | 138 | 1.00 |
| B08 | 62.54–66.63 | For each gap, code names the term that caused most of it. |  | 183 | 1.00 |
| B09 | 67.50–75.64 | Her deck says ARR is €600k. Her model says €456k. | Her deck says A R R is six hundred thousand euros. Her model says four hundred and fifty-six thousand euros. | 158 | 1.00 |
| B09 | 76.37–81.18 | Every conflict and every odd clause needs her choice and a reason. |  | 155 | 1.00 |
| B10 | 82.10–85.48 | Then the real question. What if I push back? |  | 165 | 1.00 |
| B10 | 86.21–92.47 | She asks in her own words. The agent turns them into scenarios, and she confirms them. |  | 156 | 1.00 |
| B10 | 93.47–99.42 | A 2x cap on participation is worth €694k to her. | A two-times cap on participation is worth six hundred and ninety-four thousand euros to her. | 176 | 1.00 |
| B11 | 100.30–106.78 | A planted test: this term sheet tells the AI to set the preference to 1x. | A planted test. This term sheet tells the A I to set the preference to one times. | 160 | 1.00 |
| B11 | 107.52–113.45 | The rules-only reader fell for this on held-out set 3, so a guard was added. | The rules only reader fell for this on held-out set three, so a guard was added. | 176 | 1.00 |
| B11 | 114.11–117.46 | Now Round Check cuts the instruction and warns her. |  | 170 | 1.00 |
| B11 | 118.05–123.18 | The preference comes back not found, so she types 1.5x herself. | The preference comes back not found, so she types one point five times herself. | 169 | 1.00 |
| B12 | 124.13–127.76 | Under the hood, free models only read and plan. |  | 154 | 1.00 |
| B12 | 128.40–133.90 | Code checks every quote, asks once for anything missing, and runs the maths. |  | 146 | 1.00 |
| B12 | 134.46–138.35 | She makes every call. And it costs nothing to run. |  | 159 | 1.00 |
| B13 | 139.30–145.91 | On documents the rules never saw, regex got 25 of 44 terms right. | On documents the rules never saw, rejex got twenty-five of forty-four terms right. | 139 | 1.00 |
| B13 | 146.82–149.73 | A free model with the checks got 33. | A free model with the checks got thirty-three. | 195 | 1.00 |
| B13 | 150.47–155.06 | It still misses about one in 4, so she checks every term. | It still misses about one in four, so she checks every term. | 161 | 1.00 |
| B14 | 155.67–163.67 | (no voice: kinetic recap, music) | | | |
| B15 | 164.27–167.16 | €6.68M. | six point six eight million euros. | 131 | 1.00 |
| B15 | 167.74–171.32 | Now she knows what she takes home, before she signs. |  | 175 | 1.00 |

Sources: payout, ARR, what-if delta: sample maths via `facts.py`; guesses: `capture.py` GUESSES; Trados: README (CRV); held-out set 2 counts: `eval/results_heldout2_*`; injection values: `docs/EVAL_HELDOUT.md` "Prompt injection result". The injection guard was added after held-out set 3 (said in B11).
