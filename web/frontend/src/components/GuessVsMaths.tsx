import { formatEur } from "./Money";

export type Unit = "pts" | "EUR" | "months";
type Props = { label: string; guess: number | null; maths: number | null; unit: Unit; driver?: string | null };

export const fmtUnit = (v: number | null, unit: Unit, short = false) =>
  v === null ? "unknown" : unit === "EUR" ? formatEur(v, short) : unit === "pts" ? `${+v.toFixed(1)} points` : `${+v.toFixed(1)} months`;

/** The real number first, in blue; the founder's own guess under it, in amber. */
export function GuessVsMaths({ label, guess, maths, unit, driver }: Props) {
  const gap = guess === null || maths === null ? null : maths - guess;
  return (
    <div className="result">
      <h3>{label}</h3>
      <p className="result-value" title={fmtUnit(maths, unit)}>{maths === null ? "Not calculated yet" : fmtUnit(maths, unit, true)}</p>
      <p>You guessed <span className="guess">{fmtUnit(guess, unit, true)}</span></p>
      {gap !== null && <p className="muted">{Math.abs(gap) < 0.05 ? "Spot on" : `${fmtUnit(Math.abs(gap), unit)} ${gap > 0 ? "more" : "less"} than you guessed`}{driver ? `. Biggest reason: ${driver}.` : "."}</p>}
    </div>
  );
}
