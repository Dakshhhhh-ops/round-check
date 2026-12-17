// Sample company from sample/ and video/film/public/facts.json (synthetic data). Placeholder until the API is wired.
import type { AiCall } from "./api";
import type { PayoutRow } from "./components/PayoutChart";

export const company = "Nordlys Robotics SAS";

export const guesses = { dilution_pts: 8, payout_20m: 7_500_000, runway_months: 18 };
export const maths = { dilution_pts: 12.6, payout_20m: 6_677_419, runway_months: 11 };

const computed: Record<number, number> = { 5e6: 1_050_961, 10e6: 2_948_471, 20e6: 6_677_419, 50e6: 18_427_943, 100e6: 36_855_886 };
// the founder only guesses the €20M payout
export const payouts: PayoutRow[] = Object.entries(computed).map(([exit, m]) => ({ exit: +exit, guess: +exit === 20e6 ? guesses.payout_20m : null, maths: m }));

export const quote = { file: "term_sheet.pdf", page: 1, quote: "The Investors will invest EUR 2,000,000 in aggregate.", value: "EUR 2,000,000" };

export const calls: AiCall[] = [
  { purpose: "terms", provider: "groq", model: "openai/gpt-oss-20b", prompt_tokens: 2310, completion_tokens: 402, ok: true, error: "" },
  { purpose: "deck claims", provider: "groq", model: "openai/gpt-oss-20b", prompt_tokens: 1900, completion_tokens: 0, ok: false, error: "timeout" },
  { purpose: "deck claims", provider: "openrouter", model: "google/gemma-4-31b-it:free", prompt_tokens: 1900, completion_tokens: 350, ok: true, error: "" },
];
