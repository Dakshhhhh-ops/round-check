# Video rules: HETIC 2026 "AI Agents for Founders" (Devpost)

The Devpost page blocks automated readers, so the rules below are quoted from the copy of the official rules pasted
into `../../idea_research.md` on 9 Dec 2026 (section 3, "Submit", line 66, and the rules table). Before upload, the
user should re-open the Devpost rules page in his own browser and check nothing changed.

| # | Rule (quoted) | Source | Hard / soft | What the film does |
|---|---|---|---|---|
| 1 | "An English project page and a demo video of 3 minutes or less that shows the checkpoint." | idea_research.md l.66 (official rules, pasted 9 Dec) | **Hard** (treated as hard: "3 minutes or less" is a stated cap and the stricter reading wins) | Target 2:50, hard stop 2:55 in the storyboard. All four checkpoints on screen, the guess lock first at ~0:25 |
| 2 | "At least one human checkpoint before any decision or external action." | idea_research.md §3 Required | Hard (entry rule) | Guess lock, term ticks, decisions with reasons, "These are the changes I meant" tick before the what-if maths |
| 3 | "Show reasoning or sources." | idea_research.md §3 Required | Hard (entry rule) | Every value with its quote and page on screen; maths steps shown; CRV source under the Trados line |
| 4 | "Free models only at runtime: open-weight models or free tiers." | idea_research.md §3 | Hard | Model pill names only the free model actually used (OpenRouter `:free`) or "No model: regex" |
| 5 | "Declare any AI used to help build it" / rule 7: a false disclosure = disqualification | idea_research.md §3 and rules table | Hard, but it governs docs/AI_DISCLOSURE.md, not the film | The film makes no build-tool claims and carries no credits (user's standing rule); disclosure stays in the repo docs |
| 6 | Rule 4: "No third-party personal data without a legal basis; synthetic or public data strongly recommended" | idea_research.md rules table | Hard | Synthetic company Nordlys Robotics SAS, holders "Founder A", "Investor 1"; label "Synthetic sample company" on every product take |
| 7 | Rule 4: no third-party IP infringement | idea_research.md rules table | Hard | No YC/Carta/NVCA/CRV logos; CRV named only as a text source line; music original or CC0 only |
| 8 | Rule 8: "HETIC may show the project, name, video and description" | idea_research.md rules table | Info | Nothing confidential on screen; no API keys (blur the sidebar key field if it ever shows) |
| 9 | Devpost standard: public YouTube/Vimeo link; "judges are not required to watch beyond three minutes" | references/rules-and-length.md (Devpost standard text) | Soft (rule 1 is stricter) | Upload public or unlisted on YouTube, "not made for kids", check Restrictions = None |
| 10 | Rule 7: "Submission after the deadline = disqualified". Deadline 18 Dec 2026 17:00 CET (21:30 IST) | idea_research.md l.3 | Hard | Film locked and uploaded by 18 Dec midday IST |

## Length decision
Hard limit 3:00 (rule 1). Target ~2:50, storyboard ends at 2:52 with the end card. Everything a judge must see
(what it is, the checkpoint, the product working, the what-if agent, the refusal, the proof vs baseline) lands
before 2:30. Nothing runs past 3:00.

## Voice
No voice rule in the event text. Local Chatterbox narrator (free, MIT). No founder recording required.

## Honesty rules this film keeps (from the repo's own docs)
- The human time study has **not been run (n=0)**. The film never says minutes saved. The only effort number is the
  scripted founder-action count in docs/TIME_SAVED.md (a), and only if that section still holds it at render time.
- Every number comes from `video/facts.py` (repo result files) at render time, never typed into film.json.
- "Not legal or financial advice" on the end card and in the app footer.
