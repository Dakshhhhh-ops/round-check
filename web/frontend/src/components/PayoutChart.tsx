import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatEur } from "./Money";

/** `guess` is null where the founder did not guess (they only guess the €20M exit). */
export type PayoutRow = { exit: number; guess: number | null; maths: number };

const tick = { fontSize: 14, fontFamily: "var(--mono)", fill: "#4B525A" };

/** Founder payout at each exit value: guess vs maths. The table below the chart carries the same numbers for screen readers and narrow screens. */
export function PayoutChart({ rows }: { rows: PayoutRow[] }) {
  return (
    <figure style={{ margin: 0 }}>
      <div aria-hidden style={{ height: 300 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barGap={2}>
            <CartesianGrid vertical={false} stroke="#CFCAB9" />
            <XAxis dataKey="exit" tickFormatter={(v: number) => formatEur(v, true)} tick={tick} axisLine={{ stroke: "#8C8574" }} tickLine={false} />
            <YAxis tickFormatter={(v: number) => formatEur(v, true)} tick={tick} axisLine={false} tickLine={false} width={72} />
            <Tooltip formatter={(v) => formatEur(Number(v))} labelFormatter={(v) => `Exit at ${formatEur(Number(v))}`}
              contentStyle={{ fontFamily: "var(--mono)", fontSize: 14, border: "1px solid #CFCAB9", borderRadius: 6 }} cursor={{ fill: "#1F4E8C0d" }} />
            <Legend wrapperStyle={{ fontSize: 14 }} />
            <Bar dataKey="guess" name="Your guess" fill="#9A4F00" radius={[2, 2, 0, 0]} isAnimationActive={false} />
            <Bar dataKey="maths" name="The maths" fill="#1F4E8C" radius={[2, 2, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">Your payout at each exit value from the computed waterfall, with your guess at the €20M exit.</figcaption>
      <details style={{ marginTop: 12 }}>
        <summary className="muted" style={{ cursor: "pointer" }}>Show as table</summary>
        <div className="card-scroll" style={{ marginTop: 8 }}>
          <table className="ledger">
            <thead><tr><th scope="col">Exit</th><th scope="col">Your guess</th><th scope="col">The maths</th><th scope="col">Gap</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.exit}>
                  <th scope="row" className="num">{formatEur(r.exit)}</th>
                  <td className="num">{r.guess === null ? "—" : formatEur(r.guess)}</td>
                  <td className="num">{formatEur(r.maths)}</td>
                  <td className={`num ${r.guess !== null && r.maths < r.guess ? "delta-bad" : "delta-good"}`}>{r.guess === null ? "—" : formatEur(r.maths - r.guess)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
