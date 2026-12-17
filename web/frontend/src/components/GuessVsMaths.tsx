import { motion } from "framer-motion";
import { formatEur } from "./Money";

type Unit = "eur" | "pts" | "months";
type Props = { label: string; guess: number; maths: number | null; unit: Unit; source?: string; note?: string };

const fmt = (v: number, unit: Unit, short = false) => (unit === "eur" ? formatEur(v, short) : unit === "pts" ? `${v.toFixed(1)} pts` : `${v.toFixed(0)} mo`);

/** The founder's guess (amber) next to the computed figure (navy), with the gap spelled out. */
export function GuessVsMaths({ label, guess, maths, unit, source, note }: Props) {
  const gap = maths === null ? 0 : maths - guess;
  // for dilution a bigger number is worse; for money and runway a smaller one is
  const worse = unit === "pts" ? gap > 0 : gap < 0;
  return (
    <motion.figure className="gvm" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}>
      <div className="guess"><span className="eyebrow">Your guess</span><div className="val num" title={fmt(guess, unit)}>{fmt(guess, unit, true)}</div></div>
      <div className="maths"><span className="eyebrow">The maths</span><div className="val num" title={maths === null ? undefined : fmt(maths, unit)}>{maths === null ? "—" : fmt(maths, unit, true)}</div></div>
      <figcaption className="gvm-foot">
        <strong className="gvm-label">{label}</strong>
        {maths === null ? <span className="muted"> could not be computed</span> : <>
          {" "}<span className={`num ${worse ? "delta-bad" : "delta-good"}`}>{gap > 0 ? "+" : gap < 0 ? "−" : ""}{fmt(Math.abs(gap), unit)}</span>{" "}
          {gap === 0 ? "exactly as you guessed" : worse ? "worse than you guessed" : "better than you guessed"}
          {unit === "eur" && <span className="muted num"> · maths {fmt(maths, unit)}</span>}
        </>}
        {source && <span className="muted"> · {source}</span>}
        {note && <span className="muted" style={{ display: "block", marginTop: 4 }}>{note}</span>}
      </figcaption>
    </motion.figure>
  );
}
