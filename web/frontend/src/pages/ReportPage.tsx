import { useEffect } from "react";
import { api, type AiCall } from "../api";
import { Card } from "../components/Card";
import { formatEur, Money } from "../components/Money";
import { useLoad } from "../useLoad";
import { WhatIfPanel } from "./WhatIfPanel";
import { Failure, Loading, PageHead, type PageProps } from "./common";

const fmtGap = (unit: string, v: number | null) => (v === null ? "—" : unit === "EUR" ? formatEur(v) : `${v.toFixed(1)} ${unit}`);

export function ReportPage({ refresh, onCalls }: PageProps & { onCalls: (c: AiCall[]) => void }) {
  const view = useLoad(api.report);
  useEffect(() => { if (view.data) onCalls(view.data.ai_calls); }, [view.data, onCalls]);
  if (view.loading && !view.data) return <Loading>Putting your report together…</Loading>;
  if (view.error && !view.data) return <Failure error={view.error} onRetry={view.reload} />;
  const r = view.data!;
  const sm = r.summary;

  return (
    <>
      <PageHead title={`Report for ${r.holder}`} lede="Every number below was computed by code from terms you confirmed; every decision carries your own reason. Take the negotiate list to your investor or lawyer." />
      <div className="stats">
        <div className="stat"><span className="eyebrow">Dilution</span><span className="num">{sm.dilution_pts === null ? "—" : `${sm.dilution_pts.toFixed(1)} pts`}</span></div>
        <div className="stat"><span className="eyebrow">Payout at €20M</span>{sm.payout_20m === null ? "—" : <Money value={sm.payout_20m} />}</div>
        <div className="stat"><span className="eyebrow">Runway</span><span className="num">{sm.runway_months === null ? "—" : `${sm.runway_months.toFixed(0)} months`}</span></div>
        <div className="stat"><span className="eyebrow">Standard terms would add</span>{sm.standard_terms_delta_20m === null ? "—" : <Money value={sm.standard_terms_delta_20m} />}</div>
      </div>
      <p className="muted" style={{ margin: "8px 0 16px" }}>{sm.conflicts} deck-vs-model conflicts · {sm.differing_clauses} clauses differ from the standard · {sm.costed_clauses} costed{sm.not_costed.length ? ` (not costed: ${sm.not_costed.join(", ")})` : ""}</p>
      {sm.example_note && <p className="note">{sm.example_note}</p>}

      <div className="row downloads">
        <a className="btn btn-primary" href={api.downloadUrl("negotiate.md")} download>Download negotiate.md</a>
        <a className="btn btn-secondary" href={api.downloadUrl("log.json")} download>Download log.json</a>
      </div>

      <div className="stack" style={{ marginTop: 16 }}>
        <Card title="Your guesses against the maths" scroll>
          <table className="ledger">
            <thead><tr><th scope="col">Metric</th><th scope="col">Guess</th><th scope="col">Maths</th><th scope="col">Gap</th><th scope="col">Main driver</th></tr></thead>
            <tbody>{r.guess_gaps.map((g) => (
              <tr key={g.metric}><td>{g.metric}</td><td className="num">{fmtGap(g.unit, g.guess)}</td><td className="num">{fmtGap(g.unit, g.maths)}</td>
                <td className="num">{g.gap_rel === null ? "—" : `${(g.gap_rel * 100).toFixed(0)}%`}</td><td style={{ whiteSpace: "normal" }}>{g.main_driver ?? "—"}</td></tr>
            ))}</tbody>
          </table>
        </Card>

        <Card title={`Your decisions (${r.decision_count})`} scroll>
          {r.decisions.length === 0 ? <p className="muted">No decisions were needed.</p> :
            <table className="ledger decisions">
              <thead><tr><th scope="col">Type</th><th scope="col">Item</th><th scope="col">Choice</th><th scope="col">Your reason</th><th scope="col">When</th></tr></thead>
              <tbody>{r.decisions.map((d, i) => (
                <tr key={i}><td>{d.type}</td><td>{d.item}</td><td>{d.choice}</td><td className="reason">{d.reason}</td><td className="num muted">{new Date(d.at).toLocaleTimeString()}</td></tr>
              ))}</tbody>
            </table>}
        </Card>

        <WhatIfPanel onDecided={async () => { await Promise.all([view.reload(), refresh()]); }} />

        <Card title="Negotiate list">
          <pre className="markdown">{r.negotiate_markdown}</pre>
        </Card>

        <Card title="AI calls in this session" scroll>
          {r.ai_calls.length === 0 ? <p className="muted">No AI calls were made in this session: values were read by pattern matching.</p> :
            <table className="ledger">
              <thead><tr><th scope="col">Step</th><th scope="col">Provider</th><th scope="col">Model</th><th scope="col">Tokens</th><th scope="col">Result</th></tr></thead>
              <tbody>{r.ai_calls.map((c, i) => (
                <tr key={i}><td>{c.purpose}</td><td>{c.provider}</td><td className="num">{c.model}</td><td className="num">{(c.prompt_tokens + c.completion_tokens).toLocaleString("en-US")}</td>
                  <td className={c.ok ? "delta-good" : "delta-bad"}>{c.ok ? "answered" : c.error || "failed"}</td></tr>
              ))}</tbody>
            </table>}
        </Card>
      </div>
    </>
  );
}
