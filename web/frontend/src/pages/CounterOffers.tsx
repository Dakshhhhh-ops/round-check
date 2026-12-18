import { useId, useState } from "react";
import { api, type SensitivityView } from "../api";
import { formatEur } from "../components/Money";
import { OFFER_PLAIN } from "../plain";
import { asApiError, useLoad } from "../useLoad";
import { Failure } from "./common";

const W = 720, H = 220, PAD = { top: 36, right: 8, bottom: 30, left: 8 }; // 8 = half the slider thumb, so the marker sits under it
const signed = (v: number) => (Math.round(v) === 0 ? "€0" : `${v > 0 ? "+" : "−"}${formatEur(Math.abs(v))}`);
const short = (v: number) => formatEur(v, true);

/** "from €3M to €26M": the sale prices at which an offer pays the founder more. The chart in words. */
export function whereItHelps(exits: number[], gain: number[]): string {
  const runs: [number, number][] = [];
  gain.forEach((g, i) => {
    if (g <= 0.5) return;
    if (i > 0 && gain[i - 1] > 0.5) runs[runs.length - 1][1] = i; else runs.push([i, i]);
  });
  if (!runs.length) return "Pays you nothing extra at any price checked.";
  return `Pays you more ${runs.map(([a, b]) => (b === exits.length - 1 ? `from ${short(exits[a])} up` : a === b ? `around ${short(exits[a])}` : `from ${short(exits[a])} to ${short(exits[b])}`)).join(", and ")}.`;
}

function Chart({ view, gains, picked, at }: { view: SensitivityView; gains: number[][]; picked: number; at: number }) {
  const all = gains.flat(), hi = Math.max(1, ...all), lo = Math.min(0, ...all), last = view.exits.length - 1;
  const x = (i: number) => PAD.left + (i / last) * (W - PAD.left - PAD.right);
  const y = (v: number) => PAD.top + ((hi - v) / (hi - lo)) * (H - PAD.top - PAD.bottom);
  const line = (g: number[]) => g.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const g = gains[picked];
  return (
    <svg className="offer-chart" viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
      {[hi, 0].map((v) => <g key={v}><line className="grid" x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} /></g>)}
      <text x={PAD.left} y={PAD.top - 10}>up to +{short(Math.round(hi / 1000) * 1000)}</text>
      {[0, 10, 20, 30, 40, 50].map((i) => <text key={i} x={x(i)} y={H - 8} textAnchor={i === 0 ? "start" : i === 50 ? "end" : "middle"}>{short(view.exits[i])}</text>)}
      {gains.map((o, i) => i !== picked && <path key={i} className="other" d={line(o)} />)}
      <path className="area" d={`${line(g)}L${x(last)} ${y(0)}L${x(0)} ${y(0)}Z`} />
      <path className="picked" d={line(g)} />
      <line className="now" x1={x(at)} x2={x(at)} y1={PAD.top} y2={H - PAD.bottom} />
      <circle className="dot" cx={x(at)} cy={y(g[at])} r={6} />
    </svg>
  );
}

/** Fixed changes calculated before the founder asks. Nothing reaches the list without a click. */
export function CounterOffers({ onDecided }: { onDecided: () => Promise<void> }) {
  const state = useLoad(api.sensitivity);
  const id = useId();
  const [at, setAt] = useState<number | null>(null);
  const [picked, setPicked] = useState(0);
  const [busy, setBusy] = useState("");
  const v = state.data;
  if (!v) return state.error ? <Failure error={state.error} onRetry={state.reload} /> : null;
  if (!v.rows.length) return null;
  const i = at ?? Math.max(0, v.exits.indexOf(v.exit));
  const gains = v.rows.map((r) => r.payouts.map((p, n) => p - v.base[n]));
  const name = (n: number) => OFFER_PLAIN[v.rows[n].name] ?? v.rows[n].name;

  const toggle = async (subject: string, listed: boolean) => {
    if (busy) return;
    setBusy(subject); state.setError(null);
    try { await api.decideWhatIf({ subject, choice: listed ? "drop" : "propose" }); state.setData(await api.sensitivity()); await onDecided(); }
    catch (e) { state.setError(asApiError(e)); } finally { setBusy(""); }
  };

  return (
    <section aria-labelledby="offers">
      <h2 id="offers">{v.rows.length === 1 ? "A counter-offer we already tried" : `${v.rows.length} counter-offers we already tried`}</h2>
      <p>Each one changes a single term. Move the sale price: what pays off at one price can be worth nothing at another.</p>
      {state.error && <Failure error={state.error} />}
      <div className="price">
        <label htmlFor={`${id}-p`}>If the company sells for <output htmlFor={`${id}-p`}>{short(v.exits[i])}</output></label>
        <input id={`${id}-p`} type="range" min={0} max={v.exits.length - 1} step={1} value={i} aria-valuetext={short(v.exits[i])} onChange={(e) => setAt(+e.target.value)} />
        <p>{v.holder} takes home <strong>{formatEur(v.base[i])}</strong> with the terms you have now.</p>
      </div>
      <figure className="offer-figure">
        <figcaption>{name(picked)}: extra for {v.holder} at each sale price</figcaption>
        <Chart view={v} gains={gains} picked={picked} at={i} />
      </figure>
      <ul className="offers">
        {v.rows.map((r, n) => {
          const listed = r.decision?.choice === "propose";
          return (
            <li key={r.subject} data-picked={n === picked}>
              <div>
                <button type="button" className="link" aria-pressed={n === picked} onClick={() => setPicked(n)}>{name(n)}</button>
                <p className="muted small">{whereItHelps(v.exits, gains[n])}</p>
              </div>
              <strong className={Math.round(gains[n][i]) === 0 ? "muted" : ""}>{signed(gains[n][i])}</strong>
              <button type="button" className="add" aria-pressed={listed} aria-busy={busy === r.subject} aria-label={`${name(n)}: ${listed ? "on your list, remove it" : "add to my list"}`} onClick={() => toggle(r.subject, listed)}>{listed ? "✓ On your list" : "Add to my list"}</button>
            </li>
          );
        })}
      </ul>
      <p className="muted small">Calculated by code from your terms, before tax and fees. These are facts to compare, not advice on what to ask for.</p>
    </section>
  );
}
