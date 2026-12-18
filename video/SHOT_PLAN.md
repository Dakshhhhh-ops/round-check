# Shot plan

Nothing needs a human recording. Every product shot is the real app, driven by `video/capture.py` with Playwright on
the made-up sample company. Commands: `video/REBUILD.md`.

| Take | Mode | Film beats | What it records |
|---|---|---|---|
| `main_take` | AI off | B05-B09, B10S, B11, B11L | one click, three locked guesses, unclear terms, one tick per document, reveal, report, the sale-price slider from €20M to €10M (numbers asserted during the take), decisions, the list |
| `whatif_ai_take` | documents read without AI; the what-if question read by a free AI model | B10 | her question, the plan, her yes, the results table |
| `phone_take` | AI off | B11P | the report at 375 px |

Each take writes `raw/<take>.mp4` (1920x1200, 30 fps) and `raw/<take>.events.json` (`[{t, beat, box}]`, box in frame px).
Each shot carries a label saying which mode it was recorded in. Waits for the model and typing are cut or sped up in the film.

Before upload, listen to B08 (the reveal), B10 (the what-if agent) and B10S (the slider): those are the seconds the automated
checks cannot judge.
