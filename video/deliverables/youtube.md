# YouTube upload kit: Round Check demo film

Settings: audience "No, it's not made for kids"; visibility Public or Unlisted (RULES.md row 9); upload `film.srt`
as English captions once the final render writes it; thumbnail `thumbnail_1280x720.png` (this folder). After a few
minutes, check Content -> Restrictions says None. Music is composed in code (audio/MUSIC.md), so no Content ID
claim is expected.

## Title (56 characters)

Round Check: check your seed term sheet before you reply

Spare options (both under 70):
- Round Check: your real payout from a seed term sheet (52)
- Round Check: guess your payout, then check the term sheet (57)

## Description

```
Round Check reads a seed term sheet or SAFE, your financial model and your deck, then shows what you give up, what you take home at each sale price, how long the money lasts, and where your documents disagree.
It is for a pre-seed or seed founder who has a term sheet in hand and must reply to the investor in the next 7 days.

Repo: https://github.com/Dakshhhhh-ops/round-check
Live app: https://round-check.onrender.com
Runs with no key: "Try the sample company" works without AI.

How it works: you lock three guesses before any maths runs. Free AI models (or pattern rules, with AI off) only read the documents, and code checks every quote word for word. You check the unclear terms one by one and compare the clear ones with their quotes, one tick per document. Plain Python does every number. The report opens with what the unusual clauses cost you, then lists the open points, biggest cost first. Most take one click; accepting an unusual clause needs a typed reason, and a point you leave open is never counted as accepted. Ask "what if I push back?" in your own words: the what-if agent shows how it read you, and nothing is calculated until you say yes. Then move the sale price and see what each change to the terms is worth at that price: on the sample, a 2x cap on participation is worth €693,758 at a €20M sale and nothing at €10M.

Chapters
0:00 The €20M question: her guess vs the maths
0:17 Round Check, and the Trados case
0:29 One click, then three locked guesses
0:43 Only the unclear terms, one by one
1:00 The reveal: which term made the gap
1:09 What the unusual clauses cost: €693,758
1:19 What if I push back? The what-if agent
1:34 Move the sale price: what a 2x cap is worth
1:48 Nine open points, mostly one click
2:02 The list for the investor or lawyer
2:10 Under the hood
2:25 Held-out results and limits
2:44 Ending

Honest notes
- Nordlys Robotics SAS, "Founder A" and "Investor 1" are made up. The repo uses synthetic data only.
- On the sample, Founder A's guess was €7.5M at a €20M sale; the maths gives €6.68M. With the usual terms she would take home €693,758 more.
- The app footage was recorded with AI off, except the what-if question, which a free AI model read. Each shot says which. Waiting and typing are cut or sped up.
- Founder A reaches the full report in 11 actions, typing her own guesses; with the example guesses it takes 8 (counted by a script on the sample). Deciding all nine open points adds 9 more.
- On held-out documents (set 4, 47 terms), regex alone got 20 right and the free model chain with the checks got 40, in the run shown in the film, before any rule was written for that set. Three later runs got 40, 41 and 40, after one rule was fixed on it. It still misses about 1 term in 7, so compare the quotes.
- Cost: €0 per run, on free models or with AI off.
- No time study with founders has been run yet (n=0), so the film claims no time saved.
- Not legal or financial advice. Round Check shows numbers, quotes and public standards; it does not tell you what to do.
- Trados figures are quoted from CRV's page on liquidation preferences: https://www.crv.com/content/liquidation-preference
```

## Tags

term sheet, seed round, SAFE, startup founder, liquidation preference, dilution, cap table, venture capital, founder tools, negotiation, what-if analysis, AI agent, open-weight models, FastAPI, React, hackathon demo, HETIC, AI Agents for Founders

## Where each number comes from

| Number | File |
|---|---|
| Chapter times | `video/v2/timing.json` beats B01-B15 (total 171.7 s = 2:52) |
| €7.5M guess | `video/shots.json` `_guesses.payout_20m` |
| €6.68M (6,677,419), €20M sale | `video/film/public/facts.json` `sample.payout_20m`, `sample.exit` |
| €693,758 | `facts.json` `whatif_cost`; the report headline in the app |
| €693,758 at €20M and €0 at €10M (2x cap) | `facts.json` `slider`; the sale-price slider in the app |
| 8 and 11 actions, 9 open points, n=0 | docs/TIME_SAVED.md |
| 20 / 47, 40 / 47, "1 in 7" | `facts.json` `heldout4_regex`, `heldout4_hosted`; docs/EVAL_HELDOUT.md "Held-out set 4" |
| €0 | docs/AI_DISCLOSURE.md "Cost per run" |
| Trados | README.md "The problem" (CRV) |
