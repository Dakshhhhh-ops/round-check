import { useState, type FormEvent } from "react";
import { api, type WhatIfDecide, type WhatIfState } from "../api";
import { Button } from "../components/Button";
import { Details, TableScroll } from "../components/Details";
import { formatEur } from "../components/Money";
import { asApiError, useLoad, usePoll } from "../useLoad";
import { Failure, ReadingLine } from "./common";

const CHOICES = [["propose", "Propose to the investor"], ["keep_in_mind", "Keep in mind"]] as const;
const EXAMPLE = "What if participation is capped at 2x, or 1x non-participating?";
const signed = (v: number) => (Math.round(v) === 0 ? "€0" : `${v > 0 ? "+" : "−"}${formatEur(Math.abs(v))}`);

/** The agent only turns the question into term changes; nothing is calculated until the founder says the plan is right. */
export function WhatIfPanel({ onDecided }: { onDecided: () => Promise<void> }) {
  const state = useLoad(api.whatif);
  const sens = useLoad(api.sensitivity);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState("");
  const s: WhatIfState = state.data ?? { plan: null, results: null, reading: null };
  const { plan, results, reading } = s;
  usePoll(state.error ? null : reading, state.reload);

  const act = async (kind: string, call: () => Promise<WhatIfState>) => {
    setBusy(kind); state.setError(null);
    try { state.setData(await call()); } catch (e) { state.setError(asApiError(e)); } finally { setBusy(""); }
  };
  const ask = (e: FormEvent) => { e.preventDefault(); if (question.trim()) act("plan", async () => { await api.plan(question.trim()); return api.whatif(); }); };
  const decide = (subject: string, choice: WhatIfDecide["choice"]) => act(subject, async () => { await api.decideWhatIf({ subject, choice }); await onDecided(); return api.whatif(); });

  return (
    <section aria-labelledby="whatif">
      <h2 id="whatif">What if you asked for other terms?</h2>
      <form className="form" onSubmit={ask}>
        <div className="field">
          <label htmlFor="wi-q">Ask in your own words</label>
          <textarea id="wi-q" rows={2} maxLength={600} placeholder={EXAMPLE} value={question} onChange={(e) => setQuestion(e.target.value)} />
        </div>
        <div className="row"><Button type="submit" variant="secondary" loading={busy === "plan"} disabled={!question.trim()}>Ask</Button>
          {!question && !plan && <button type="button" className="link" onClick={() => setQuestion(EXAMPLE)}>Use the example</button>}</div>
      </form>
      {state.error && <Failure error={state.error} onRetry={reading ? state.reload : undefined} />}
      {reading && !state.error && <ReadingLine reading={reading} group="plan" reload={state.reload} />}
      {plan && !results && (
        <div className="plan" role="status">
          {plan.problems.map((p) => <p key={p}>{p}</p>)}
          {plan.scenarios.length > 0 && <>
            <h3>Is this what you meant?</h3>
            {plan.scenarios.map((sc, i) => <div key={i}><p><strong>Option {i + 1}</strong></p><ul>{sc.changes.map((c, j) => <li key={j}>{c.description} <span className="muted">(you wrote “{c.from_question}”)</span></li>)}</ul></div>)}
            <Button loading={busy === "run"} onClick={() => act("run", async () => ({ plan, results: await api.run(plan.plan_id), reading: null }))}>Yes, calculate this</Button>
            <p className="muted small">Not right? Reword your question and ask again. Read by {plan.source_label}; calculated by code.</p>
          </>}
        </div>
      )}
      {results && <>
        <p className="muted">Change for {results.holder}, compared with the terms you have now.</p>
        <TableScroll label="What-if results">
          <table className="data"><thead><tr><th scope="col">Option</th>{results.exits.map((x) => <th key={x} scope="col">{formatEur(x, true)} sale</th>)}<th scope="col">Ownership</th></tr></thead>
            <tbody>{results.rows.map((r) => <tr key={r.name}><th scope="row">{r.changes.join(", ") || r.name}</th>
              {r.error ? <td colSpan={results.exits.length + 1} className="error-cell">{r.error}</td> : <>
                {results.exits.map((x) => <td key={x}>{signed(r.payout_deltas.find((p) => p.exit === x)?.delta ?? 0)}</td>)}
                <td>{r.ownership_delta_pts == null ? "—" : `${r.ownership_delta_pts > 0 ? "+" : ""}${r.ownership_delta_pts.toFixed(2)} pts`}</td></>}</tr>)}</tbody></table>
        </TableScroll>
        {results.rows.filter((r) => !r.error).map((r) => (
          <div key={r.name} className="scenario"><p>{r.changes.join(", ")}</p>
            <div className="choices" role="group" aria-label={r.changes.join(", ")} aria-busy={busy === r.name}>
              {CHOICES.map(([v, l]) => <button key={v} type="button" aria-pressed={r.decision?.choice === v} onClick={() => !busy && decide(r.name, v)}>{l}</button>)}
            </div></div>
        ))}
      </>}
      {sens.data && sens.data.rows.length > 0 && (
        <Details summary="Which single change is worth the most to you?">
          <p>For {sens.data.holder} at a {formatEur(sens.data.exit, true)} sale:</p>
          <TableScroll label="Effect of single changes">
            <table className="data"><thead><tr><th scope="col">Change</th><th scope="col">You take home</th><th scope="col">Ownership</th></tr></thead>
              <tbody>{sens.data.rows.map((r) => <tr key={r.name}><th scope="row">{r.name}</th><td>{signed(r.payout_delta)}</td><td>{r.ownership_delta_pts > 0 ? "+" : ""}{r.ownership_delta_pts.toFixed(2)} pts</td></tr>)}</tbody></table>
          </TableScroll>
        </Details>
      )}
    </section>
  );
}
