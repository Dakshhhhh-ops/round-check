import { useEffect, useState } from "react";
import { api, type ApiError, type RevealRequest, type RevealResponse } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { GuessVsMaths } from "../components/GuessVsMaths";
import { formatEur, Money } from "../components/Money";
import { PayoutChart } from "../components/PayoutChart";
import { asApiError } from "../useLoad";
import { Failure, Loading, PageHead, type PageProps } from "./common";

const UNIT = { pts: "pts", EUR: "eur", months: "months" } as const;

export function RevealPage({ refresh, go }: PageProps) {
  const [data, setData] = useState<RevealResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(true);
  const [caps, setCaps] = useState<Record<string, string>>({});
  const [cash, setCash] = useState("");
  const [burn, setBurn] = useState("");

  const run = async (body: RevealRequest = {}) => {
    setBusy(true); setError(null);
    try { setData(await api.reveal(body)); await refresh(); } catch (e) { setError(asApiError(e)); } finally { setBusy(false); }
  };
  // the maths has no GET: posting re-runs it on the confirmed terms, deterministic and instant
  useEffect(() => { run(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const capHolders = (error?.code === "needs_input" ? (error.details.safe_cap_holders as string[] | undefined) : undefined) ?? [];
  const body = (): RevealRequest => ({
    safe_caps: Object.fromEntries(Object.entries(caps).filter(([, v]) => v).map(([k, v]) => [k, Number(v)])),
    cash: cash ? Number(cash) : null, monthly_burn: burn ? Number(burn) : null,
  });

  if (busy && !data) return <Loading>Running the round maths…</Loading>;
  if (!data) {
    return (
      <>
        {error && <Failure error={error} onRetry={capHolders.length ? undefined : () => run(body())} />}
        {capHolders.length > 0 && (
          <Card title="One more number">
            <div className="stack">
              {capHolders.map((h) => (
                <div className="field" key={h}>
                  <label htmlFor={`cap-${h}`}>Valuation cap of {h}'s SAFE (EUR)</label>
                  <input id={`cap-${h}`} className="input num" type="number" min={0} value={caps[h] ?? ""} onChange={(e) => setCaps((c) => ({ ...c, [h]: e.target.value }))} />
                </div>
              ))}
              <div><Button loading={busy} disabled={capHolders.some((h) => !caps[h])} onClick={() => run(body())}>Run the maths</Button></div>
            </div>
          </Card>
        )}
        {error?.code === "needs_input" && !capHolders.length && <div className="row" style={{ marginTop: 16 }}><Button variant="secondary" onClick={() => go(2)}>Back to Confirm terms</Button></div>}
      </>
    );
  }

  const exit20 = data.waterfall.rows.find((r) => r.exit === 20e6);
  const guess20 = data.gaps.find((g) => g.metric === "payout_20m")?.guess ?? null;
  const rows = data.waterfall.rows.map((r) => ({ exit: r.exit, maths: r.payouts[data.holder] ?? 0, guess: r.exit === 20e6 ? guess20 : null }));

  return (
    <>
      <PageHead title={data.far_count ? `${data.far_count} of 3 guesses were more than 20% off` : "Your guesses were close"} lede={<>The maths for {data.holder}, computed by code from the terms you confirmed. No AI produced any number on this page.</>} />
      {data.example_note && <p className="note">{data.example_note}</p>}
      <div className="grid-3">
        {data.gaps.map((g) => (
          <GuessVsMaths key={g.metric} label={g.label} guess={g.guess} maths={g.maths} unit={UNIT[g.unit]}
            note={g.main_driver ? `Biggest driver: ${g.main_driver}.` : undefined} />
        ))}
      </div>
      <div className="grid-2" style={{ marginTop: 16 }}>
        <Card title={`${data.holder}'s payout by exit`}>
          <PayoutChart rows={rows} />
          {exit20 && <p className="muted" style={{ marginTop: 8 }}>You guessed the €20M exit only; the other bars are the computed waterfall.</p>}
        </Card>
        <Card title="Ownership before and after" scroll>
          <table className="ledger">
            <thead><tr><th scope="col">Holder</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change</th></tr></thead>
            <tbody>{data.ownership.map((o) => (
              <tr key={o.holder} className={o.holder === data.holder ? "row-me" : undefined}>
                <td>{o.holder}</td><td className="num">{o.before_pct.toFixed(2)}%</td><td className="num">{o.after_pct.toFixed(2)}%</td>
                <td className={`num ${o.change_pts < 0 ? "delta-bad" : ""}`}>{o.change_pts > 0 ? "+" : ""}{o.change_pts.toFixed(2)} pts</td>
              </tr>
            ))}</tbody>
          </table>
          {data.price_per_share !== null && <p className="muted num" style={{ marginTop: 8, fontSize: 14 }}>Price per share €{data.price_per_share.toFixed(4)} · new pool shares {Math.round(data.new_pool_shares).toLocaleString("en-US")}</p>}
        </Card>
      </div>
      <div className="grid-2" style={{ marginTop: 16 }}>
        <Card title="Runway">
          {data.runway.months !== null
            ? <p><span className="num" style={{ fontSize: 24 }}>{data.runway.months.toFixed(1)} months</span><br /><span className="muted">Cash <Money value={data.runway.cash ?? 0} /> + raise <Money value={data.runway.amount ?? 0} />, burning <Money value={data.runway.monthly_burn ?? 0} /> a month. {data.runway.cells.join(" · ")}</span></p>
            : <div className="stack">
                <p className="muted">The model has no {data.runway.missing.join(" or ").replace("monthly_burn", "monthly burn")}. Type it to get runway.</p>
                <div className="grid-2">
                  {data.runway.missing.includes("cash") && <div className="field"><label htmlFor="cash">Cash in the bank (EUR)</label><input id="cash" className="input num" type="number" min={0} value={cash} onChange={(e) => setCash(e.target.value)} /></div>}
                  {data.runway.missing.includes("monthly_burn") && <div className="field"><label htmlFor="burn">Monthly net burn (EUR)</label><input id="burn" className="input num" type="number" min={0} value={burn} onChange={(e) => setBurn(e.target.value)} /></div>}
                </div>
                <div><Button variant="secondary" loading={busy} onClick={() => run(body())}>Recompute runway</Button></div>
              </div>}
        </Card>
        <Card title="How this was worked out">
          {data.assumptions.length > 0 && <ul className="plain">{data.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>}
          <details className="glossary"><summary>Calculation notes ({data.notes.length})</summary><ul className="plain num" style={{ fontSize: 14 }}>{data.notes.map((n) => <li key={n}>{n}</li>)}</ul></details>
          {data.modelling_choices && <details className="glossary"><summary>Modelling choices</summary><p style={{ whiteSpace: "pre-wrap" }}>{data.modelling_choices}</p></details>}
          {Object.keys(data.glossary).length > 0 && <details className="glossary"><summary>Words used</summary><ul className="plain">{Object.values(data.glossary).map((g) => <li key={g}>{g}</li>)}</ul></details>}
        </Card>
      </div>
      {error && <div style={{ marginTop: 16 }}><Failure error={error} /></div>}
      <div className="row" style={{ marginTop: 16, justifyContent: "flex-end" }}>
        <span className="muted" style={{ marginRight: "auto" }}>Payout at €20M: <span className="num">{exit20 ? formatEur(exit20.payouts[data.holder] ?? 0) : "—"}</span></span>
        <Button onClick={() => go(4)}>Continue to conflicts</Button>
      </div>
    </>
  );
}
