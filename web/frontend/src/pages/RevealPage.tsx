import { useEffect, useState, type FormEvent } from "react";
import { api, type ApiError, type RevealRequest, type RevealResponse } from "../api";
import { Button } from "../components/Button";
import { Details, TableScroll } from "../components/Details";
import { GuessVsMaths, fmtUnit } from "../components/GuessVsMaths";
import { formatEur } from "../components/Money";
import { asApiError } from "../useLoad";
import { Failure, Loading, PageHead, type PageProps } from "./common";

const LABEL = { dilution_pts: "You give up", payout_20m: "You take home at a €20M sale", runway_months: "The money lasts" } as const;
const PART = { dilution_pts: "pts", payout_20m: "EUR", runway_months: "months" } as const;

export function RevealPage({ refresh, go }: PageProps) {
  const [data, setData] = useState<RevealResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(true);
  const [typed, setTyped] = useState<Record<string, string>>({});

  const run = async (body: RevealRequest = {}) => {
    setBusy(true); setError(null);
    // refresh first: the report is open only once the snapshot says so, and its button must not show before that
    try { const r = await api.reveal(body); await refresh(); setData(r); } catch (e) { setError(asApiError(e)); } finally { setBusy(false); }
  };
  // there is no GET: posting re-runs the same maths on the confirmed terms, instantly
  useEffect(() => { run(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const capHolders = (error?.details.safe_cap_holders as string[] | undefined) ?? [];
  const ask = (id: string, label: string) => (
    <div className="field" key={id}>
      <label htmlFor={id}>{label}</label>
      <div className="input-unit"><input id={id} type="number" inputMode="decimal" min={0} step="any" value={typed[id] ?? ""} onChange={(e) => setTyped((x) => ({ ...x, [id]: e.target.value }))} /><span className="muted">EUR</span></div>
    </div>
  );
  const num = (id: string) => (typed[id] ? Number(typed[id]) : null);
  const send = (e: FormEvent) => {
    e.preventDefault();
    run({
      safe_caps: Object.fromEntries(Object.keys(typed).filter((x) => x.startsWith("cap-") && typed[x]).map((x) => [x.slice(4), Number(typed[x])])),
      cash: num("cash"), monthly_burn: num("monthly_burn"),
    });
  };

  if (busy && !data) return <Loading>Calculating your numbers…</Loading>;
  if (!data) return (
    <>
      <PageHead title="One thing is missing" />
      {error && <Failure error={error} onRetry={capHolders.length ? undefined : () => run()} />}
      {capHolders.length > 0
        ? <form className="form" onSubmit={send}>{capHolders.map((h) => ask(`cap-${h}`, `What is the valuation cap of ${h}'s SAFE?`))}<Button type="submit" disabled={capHolders.some((h) => !typed[`cap-${h}`])}>See my numbers</Button></form>
        : <Button variant="secondary" onClick={() => go(2)}>Back to the terms</Button>}
    </>
  );

  const r = data.runway;
  const top = Math.max(...data.waterfall.rows.map((w) => w.payouts[data.holder] ?? 0), 1);
  const holders = data.ownership.map((o) => o.holder);
  return (
    <>
      <PageHead title={data.far_count === 0 ? "Your gut was close" : data.far_count === data.gaps.length ? "The round looks different from your guess" : "Some of this will surprise you"}
        lede={`What this round does for ${data.holder}, calculated from the terms you checked.`} />
      <div className="results">
        {data.gaps.map((g) => <GuessVsMaths key={g.metric} label={LABEL[g.metric]} guess={g.guess} maths={g.maths} unit={g.unit} driver={g.main_driver} />)}
      </div>
      {data.example_note && <p className="muted">{data.example_note}</p>}
      {error && <Failure error={error} />}
      {r.missing.length > 0 && (
        <form className="form" onSubmit={send}>
          <p>Your model does not say {r.missing.map((m) => (m === "cash" ? "how much cash you have" : "how much you spend a month")).join(" or ")}. Add it to see how long the money lasts.</p>
          {r.missing.includes("cash") && ask("cash", "Cash in the bank")}
          {r.missing.includes("monthly_burn") && ask("monthly_burn", "Money spent per month, net")}
          <Button type="submit" variant="secondary" loading={busy}>Update</Button>
        </form>
      )}
      <div className="action"><Button data-flow="next" className="btn-big" onClick={() => go(4)}>See my report</Button></div>

      <section aria-labelledby="work">
        <h2 id="work">How we got there</h2>
        <Details summary="Who owns what, before and after">
          <TableScroll label="Ownership before and after">
            <table className="data"><thead><tr><th scope="col">Holder</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change</th></tr></thead>
              <tbody>{data.ownership.map((o) => <tr key={o.holder} data-me={o.holder === data.holder}><th scope="row">{o.holder}</th><td>{o.before_pct.toFixed(2)}%</td><td>{o.after_pct.toFixed(2)}%</td><td>{o.change_pts > 0 ? "+" : ""}{o.change_pts.toFixed(2)}</td></tr>)}</tbody></table>
          </TableScroll>
          <p className="muted">{data.price_per_share !== null && <>Price per share €{data.price_per_share.toFixed(4)}. </>}{Math.round(data.new_pool_shares).toLocaleString("en-US")} new shares for future hires.</p>
        </Details>
        <Details summary="What everyone takes home, at five sale prices">
          <ul className="bars">{data.waterfall.rows.map((w) => (
            <li key={w.exit}><span>{formatEur(w.exit, true)} sale</span><span className="bar" aria-hidden><i style={{ width: `${((w.payouts[data.holder] ?? 0) / top) * 100}%` }} /></span><strong>{formatEur(w.payouts[data.holder] ?? 0)}</strong></li>
          ))}</ul>
          <TableScroll label="Payout per holder at five sale prices">
            <table className="data"><thead><tr><th scope="col">Sale price</th>{holders.map((h) => <th scope="col" key={h}>{h}</th>)}</tr></thead>
              <tbody>{data.waterfall.rows.map((w) => <tr key={w.exit}><th scope="row">{formatEur(w.exit, true)}</th>{holders.map((h) => <td key={h}>{formatEur(w.payouts[h] ?? 0)}</td>)}</tr>)}</tbody></table>
          </TableScroll>
        </Details>
        <Details summary="How long the money lasts">
          {r.months === null ? <p>Not enough information in the model yet.</p> : <>
            <p>({formatEur(r.cash ?? 0)} cash + {formatEur(r.amount ?? 0)} new money) ÷ {formatEur(r.monthly_burn ?? 0)} spent a month = <strong>{+r.months.toFixed(1)} months</strong>.{r.new_money_months !== null && <> The new money alone lasts {+r.new_money_months.toFixed(1)} months.</>}</p>
            <p className="muted">From your model. {r.cells.join(", ")}.</p></>}
        </Details>
        <Details summary="Why your guess and the maths differ">
          {data.gaps.filter((g) => g.parts.length > 0).map((g) => <div key={g.metric}><h3>{LABEL[g.metric]}</h3><ul>{g.parts.map((p) => <li key={p.term}>{p.term}: {fmtUnit(p.moves, PART[g.metric])}</li>)}</ul></div>)}
          {data.gaps.every((g) => g.parts.length === 0) && <p>No breakdown is available for this round.</p>}
        </Details>
        <Details summary="Every calculation, assumption and word used">
          {data.assumptions.length > 0 && <><h3>Assumptions</h3><ul>{data.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></>}
          <h3>Calculations</h3><ul>{data.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          {Object.keys(data.glossary).length > 0 && <><h3>Words used</h3><ul>{Object.values(data.glossary).map((g) => <li key={g}>{g}</li>)}</ul></>}
          {data.modelling_choices && <><h3>Modelling choices</h3><ul>{data.modelling_choices.replace(/\n {2,}/g, " ").split(/^- /m).filter((x) => x.trim()).map((x) => <li key={x}>{x}</li>)}</ul></>}
        </Details>
      </section>
    </>
  );
}
