// Everyday words for the jargon, shown in one line where each term appears.
export const STEPS = ["Files", "Your guesses", "Check terms", "Reveal", "Report"] as const;

// length of public/demo/demo.mp4, as printed by web/demo/record_demo.py
export const DEMO_LENGTH = "1:32";

export const GUIDE: Record<(typeof STEPS)[number], string> = {
  Files: "Try the sample company with one click, or use your own term sheet, financial model and cap table.",
  "Your guesses": "Write down what you think the round will cost you. Your guesses are locked before any maths appears, so the comparison is honest.",
  "Check terms": "Compare what we read with the quotes from your documents. Anything uncertain that changes your numbers gets its own check.",
  Reveal: "See your guesses next to the real numbers. They are calculated by code, never by AI.",
  Report: "See what the unusual clauses cost you, decide what to do about each point in one click, try other terms, and download the result.",
};

export const TERM_PLAIN: Record<string, string> = {
  instrument: "The kind of deal: shares sold now at a set price, or a SAFE that turns into shares later.",
  investment_amount: "How much money the investor puts in.",
  valuation_cap: "The highest company value at which the SAFE turns into shares.",
  discount: "How much less the SAFE holder pays per share than new investors.",
  pre_money_valuation: "What the company is agreed to be worth before the new money.",
  option_pool_post_pct: "Shares set aside for future hires. They come out of your stake.",
  liq_pref_multiple: "How many times its money the investor gets back first when you sell.",
  participating: "If yes, the investor gets its money back first and then also shares in what is left.",
  participation_cap_multiple: "The most the investor can take that way, as a multiple of its money.",
  anti_dilution: "How the investor is protected if you later sell shares at a lower price.",
  pro_rata: "The investor may buy enough shares in later rounds to keep its percentage.",
  mfn: "If someone else later gets better terms, this holder can take them too.",
  board_seats_investor: "Board seats the investor chooses.",
  founder_vesting_months: "How long until all your shares are fully yours.",
};
export const termLabel = (label: string) => label.replace(/ \(.*\)$/, "");
