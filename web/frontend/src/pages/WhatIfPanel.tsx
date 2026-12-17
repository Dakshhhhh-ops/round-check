import { useState } from "react";
import { api, type WhatIfDecide, type WhatIfState } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { DecisionForm } from "../components/DecisionForm";
import { formatEur } from "../components/Money";
import { asApiError, useLoad } from "../useLoad";
import { Decided } from "./ConflictsPage";
import { Failure, Loading } from "./common";

const CHOICES = [{ value: "propose", label: "Propose this to the investor" }, { value: "keep_in_mind", label: "Keep in mind, do not propose" }];
const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${formatEur(Math.abs(v))}`;

/** The agent only turns the question into term changes; nothing is computed until the founder confirms the plan. */
export function WhatIfPanel({ onDecided }: { onDecided: () => Promise<void> }) {
  const state = useLoad(api.whatif);
  const sens = useLoad(api.sensitivity);
  const [question, setQuestion] = useState("");
  const [meant, setMeant] = useState(false);
  const [busy, setBusy] = useState<"" | "plan" | "run">("");

  if (state.loading) return <Loading>Loading the what-if agent…</Loading>;
  const s: WhatIfState = state.data ?? { plan: null, results: null };
  const plan = s.plan;

  const act = async (kind: "plan" | "run", call: () => Promise<WhatIfState>) => {
    setBusy(kind); state.setError(null);
    try { state.setData(await call()); } catch (e) { state.setError(asApiError(e)); } finally { setBusy(""); }
  };
  const ask = () => act("plan", async () => { setMeant(false); return { plan: await api.plan(question.trim()), results: null }; });
  const run = () => act("run", async () => ({ plan, results: await api.run(plan!.plan_id) }));
  const decide = async (subject: string, choice: string, reason: string) => {
    await api.decideWhatIf({ subject, choice: choice as WhatIfDecide["choice"], reason });
    await Promise.all([state.reload(), onDecided()]);
  };

  return (
    <Card title="What if? Ask the negotiation agent">
      <div className="stack">
        <div className="field">
          <label htmlFor="wi-q">Describe the terms you would like to try, in your own words</label>
          <textarea id="wi-q" className="input" maxLength={600} placeholder={plan?.placeholder ?? "What if participation is capped at 2x, or 1x non-participating?"}
            value={question} onChange={(e) => setQuestion(e.target.value)} />
        </div>
        <div><Button variant="secondary" loading={busy === "plan"} disabled={!question.trim() || !!busy} onClick={ask}>Make a plan</Button></div>
        {state.error && <Failure error={state.error} />}

        {plan && (
          <div className="plan">
            <span className="eyebrow">The agent's plan · read by {plan.source_label}</span>
            {plan.problems.map((p) => <p key={p} className="note">{p}</p>)}
            {plan.scenarios.map((sc) => (
              <div key={sc.name} className="plan-scenario">
                <strong>{sc.name}</strong>
                <ul className="plain">{sc.changes.map((c, i) => <li key={i}>{c.description} <span className="muted">from “{c.from_question}”</span></li>)}</ul>
              </div>
            ))}
            {plan.scenarios.length > 0 && !s.results && <>
              <label className="choice" style={{ marginTop: 12 }}>
                <input type="checkbox" checked={meant} onChange={(e) => setMeant(e.target.checked)} />
                <span>These are the changes I meant</span>
              </label>
              <div style={{ marginTop: 12 }}><Button loading={busy === "run"} disabled={!meant || !!busy} onClick={run}>Run the maths on this plan</Button></div>
            </>}
          </div>
        )}

        {s.results && (
          <div className="stack">
            <span className="eyebrow">Effect for {s.results.holder} (today {(s.results.base_ownership * 100).toFixed(1)}% after the round)</span>
            <div className="card-scroll" tabIndex={0} role="region" aria-label="What-if results">
              <table className="ledger">
                <thead><tr><th scope="col">Scenario</th>{s.results.exits.map((x) => <th key={x} scope="col">at {formatEur(x, true)}</th>)}<th scope="col">Ownership</th></tr></thead>
                <tbody>{s.results.rows.map((r) => (
                  <tr key={r.name}>
                    <td>{r.name}</td>
                    {r.error ? <td colSpan={s.results!.exits.length + 1} className="delta-bad" style={{ textAlign: "left", whiteSpace: "normal" }}>{r.error}</td> : <>
                      {s.results!.exits.map((x) => { const d = r.payout_deltas.find((p) => p.exit === x)?.delta ?? 0; return <td key={x} className={`num ${d > 0 ? "delta-good" : d < 0 ? "delta-bad" : ""}`}>{signed(d)}</td>; })}
                      <td className="num">{r.ownership_delta_pts != null ? `${r.ownership_delta_pts >= 0 ? "+" : ""}${r.ownership_delta_pts.toFixed(2)} pts` : "—"}</td>
                    </>}
                  </tr>
                ))}</tbody>
              </table>
            </div>
            {s.results.rows.filter((r) => !r.error).map((r) => (
              <div key={r.name} className="plan-scenario">
                <strong>{r.name}</strong>
                <p className="muted" style={{ fontSize: 14 }}>{r.effect}</p>
                <div style={{ marginTop: 8 }}>
                  {r.decision ? <Decided d={r.decision} /> : <details><summary>Add to my negotiate list…</summary>
                    <div style={{ marginTop: 12 }}><DecisionForm question={`What will you do with “${r.name}”?`} choices={CHOICES} onSubmit={(d) => decide(r.name, d.choice, d.reason)} /></div>
                  </details>}
                </div>
              </div>
            ))}
          </div>
        )}

        {sens.data && sens.data.rows.length > 0 && (
          <details className="glossary">
            <summary>Which single term moves {sens.data.holder}'s payout most at a {formatEur(sens.data.exit, true)} exit?</summary>
            <div className="card-scroll"><table className="ledger" style={{ marginTop: 8 }}>
              <thead><tr><th scope="col">Move</th><th scope="col">Payout</th><th scope="col">Ownership</th></tr></thead>
              <tbody>{sens.data.rows.map((r) => <tr key={r.name}><td>{r.name}</td><td className="num">{signed(r.payout_delta)}</td><td className="num">{r.ownership_delta_pts.toFixed(2)} pts</td></tr>)}</tbody>
            </table></div>
          </details>
        )}
      </div>
    </Card>
  );
}
