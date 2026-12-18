# Round Check's maths against published worked examples

The round maths in `roundcheck/maths.py` is checked here against worked examples that other people published. The inputs are typed in exactly as printed, and the tests in `tests/test_published_examples.py` assert the printed outputs (`python -m pytest tests/test_published_examples.py -q`). Sources fetched on 18 Dec 2026.

- **YC:** Y Combinator, *Post-Money Safe User Guide*, Appendix II (printed pages 19–26). PDF linked from https://www.ycombinator.com/documents ([direct link](https://bookface-static.ycombinator.com/assets/ycdc/SAFE%20User%20Guide-a47c6588327d73aa2799e61ed7c2cae9f1a0ee9acfa9c43b62039dc06e715832.pdf)).
- **CRV:** CRV, *Liquidation preference*, https://www.crv.com/content/liquidation-preference

The published numbers are rounded. YC prints prices to 4 decimals and computes share counts from those rounded prices, so "matches" means "within the rounding of the printed number".

| # | Example | Source | Published | Round Check | Match |
|---|---|---|---|---|---|
| 1 | Two post-money SAFEs ($200k at $4m cap, $800k at $8m cap): capitalization at conversion | YC p. 19–20 | 11,764,705 shares; A 588,235, B 1,176,470 (5 % and 10 %) | 11,764,706; A 588,235; B 1,176,471 | yes (whole-share truncation) |
| 2 | Series A: $5m at $15m pre, 10 % available pool after closing | YC p. 19–20 | price $1.1144; pool increase 1,695,000; founders 51.54 %; Investor A 3.28 % | price $1.11447; pool increase 1,694,570; founders 51.54 %; A 3.28 % | yes (YC rounds the pool increase) |
| 3 | Acquisition for $10m before a priced round | YC p. 21–22 | A $500,026; B $1,000,053 | A $500,000; B $1,000,000 | yes: YC multiplies by the per-share price rounded to $0.8901 |
| 4 | Acquisition for $3m before a priced round | YC p. 22 | A $200,000; B $800,000; $2m to the other holders | same | yes |
| 5 | Seed round at $8.8m pre: Investor B's SAFE converts at the lower round price | YC p. 22–24 | price $0.6577; B 1,216,360 shares; A 590,334 shares; founders 55.31 % from YC's share counts (the table prints 55.32 %) | price $0.65775; B 1,216,270; A 590,330; founders 55.31 % | yes, **after a fix** (below) |
| 6 | Pre-money SAFE ($200k at $3.8m pre-money cap) next to a post-money SAFE, then $5m at $15m pre | YC p. 24–26 | A 615,763 shares; price $1.1115; founders 51.40 % | A 588,235; price $1.1145; founders 51.54 % | **no**: known approximation (below) |
| 7 | $5m for 20 %, 1x non-participating, exits $20M and $50M | CRV | investor $5M / $10M; common $15M / $40M | same | yes |
| 8 | Same, fully participating | CRV | investor $8M / $14M; common $12M / $36M | same | yes |
| 9 | Same, participating with a 2x cap | CRV | investor $8M / $10M; common $12M / $40M | same | yes |
| 10 | Offer A: 2x participating at $25M post, $30M exit | CRV | investor $14M; common $16M | same | yes |
| 11 | Offer B: 1x non-participating at $20M post, $30M exit | CRV | investor $7.5M; common $22.5M | same | yes |
| 12 | $5M seed, $15M Series A, $40M Series B at 1x, $50M exit, newest investor paid first | CRV | Series B $40M, Series A $10M, seed and common nothing | same | yes |
| 13 | Same, all rounds equal (pari passu) | CRV | the $10M shortfall is spread across all three rounds (no split printed) | seed $4.17M, A $12.5M, B $33.33M, common nothing | yes |

CRV gives no share counts for 12 and 13, so the tests use counts of our own. They do not matter below the $60M stack.

12 of 13 match. The one that does not, #6, is a documented approximation, not a bug.

## The fix found by example 5

Before this check, Round Check got example 5 wrong by a small amount. With two post-money SAFEs, when one converts at the round price (because the round price is below its cap price), YC's *Company Capitalization* counts that SAFE's actual shares. The capped SAFE's percentage is then taken of that larger number. `convert_post_money_safes` used the capitalization from the caps alone for every SAFE, so it gave Investor A 588,235 shares instead of 590,334 (0.36 % fewer).

- **Fixed in `roundcheck/maths.py`:** SAFEs at the round price now add their shares to the capitalization, and the capped SAFEs' total is solved on top. This repeats until the set of SAFEs at the round price stops changing.
- **Also fixed in `web/backend/flow.py`:** the round price and the SAFE conversion depend on each other. The app used to re-run the maths once, which was exact only when every SAFE converts at its cap. It now repeats until the price settles.
- **Regression test:** `test_yc_example1_q5_safe_converts_at_the_lower_round_price`.
- **The sample company is unchanged.** Angel 1's SAFE converts at its cap, so every gold value stays the same and `tests/test_sample.py` still passes.

## Example 6: pre-money SAFE

A pre-money SAFE's price depends on the option-pool increase of the round it converts in. Round Check approximates it as a post-money SAFE with cap = pre-money cap + all pre-money SAFE amounts, and labels that result "approximate" in the app (see `maths.effective_post_money_cap`). On YC's example this gives Investor A 4.5 % fewer shares than the exact method, and the founders 0.14 points more ownership (51.54 % vs 51.40 %). `test_yc_example2_pre_money_safe_is_an_approximation` pins this gap, so an exact implementation would show up as a change in that test. Exact pre-money SAFE conversion is on the "What's next" list in `docs/DEVPOST.md`.

## Not modelled

- **Pro rata purchases.** In YC's examples Investor B also buys 10 % of the new shares under its side letter (9.06 % in YC's table). Round Check treats the new money as one investor and reports a SAFE holder's converted shares only (6.56 % in YC's own share counts).
- **Trados.** CRV's Trados figures ($57.9M preference, $52.2M to the preferred at a $60M sale) do not give the share counts needed to rerun them.
