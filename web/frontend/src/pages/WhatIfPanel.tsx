import { useState, type FormEvent } from "react";
import { api, type GoalView, type WhatIfDecide, type WhatIfResults, type WhatIfRow, type WhatIfState } from "../api";
import { Button } from "../components/Button";
import { Details, TableScroll } from "../components/Details";
import { formatEur } from "../components/Money";
import { asApiError, useLoad, usePoll } from "../useLoad";
import { Failure, ReadingLine } from "./common";

const CHOICES = [["propose", "Propose to the investor"], ["keep_in_mind", "Keep in mind"]] as const;
const EXAMPLE = "What if participation is capped at 2x, or 1x non-participating?";
const GOAL = "I want at least €7.3M if we sell for €20M, and the investor won't move on the valuation.";
const signed = (v: number) => (Math.round(v) === 0 ? "€0" : `${v > 0 ? "+" : "−"}${formatEur(Math.abs(v))}`);

const goalValue = (g: GoalView, v: number) => (g.metric === "payout" ? formatEur(v) : `${(v * 100).toFixed(1)}%`);

/** What the goal agent did: the answer first, every experiment one click away. */
function GoalResult({ goal, results }: { goal: GoalView; results: WhatIfRow[] }) {
  const s = goal.search!, n = s.values.length;
  return (
    <div className="plan" role="status">
      <h3>{s.already ? "You already reach this goal" : s.reached ? `${n === 1 ? "One way" : `${n} ways`} to reach your goal` : "No change we can calculate reaches this goal"}</h3>
      <p>{goal.text}. Today’s terms give you <strong>{goalValue(goal, s.start)}</strong>.
        {!s.reached && !s.already && s.best && <> The closest we got is <strong>{goalValue(goal, s.best.value)}</strong>, with: {s.best.changes.join(", ")}.</>}</p>
      {s.reached && <ul>{results.map((row, i) => <li key={row.name}><strong>{row.changes.join(", ")}</strong>: {goalValue(goal, s.values[i])}
        {s.runway[i] != null && s.runway_now != null && <>. The money then lasts {Math.round(s.runway[i]!)} months, not {Math.round(s.runway_now)}</>}</li>)}</ul>}
      {s.reached && <p className="muted">Each one is the smallest ask that still gets you there. Whether to ask is your call.</p>}
      {s.steps.length > 0 && (
        <Details summary={`What the agent tried (${s.steps.length} step${s.steps.length === 1 ? "" : "s"})`}>
          <ol className="steps">{s.steps.map((x, i) => <li key={i}>{x.why && <p>{x.why}</p>}
            <ul>{x.tries.map((t, j) => <li key={j}>{t.changes.join(", ") || "An experiment"}: {t.refused ? <span className="muted">refused by our checks, {t.refused}</span> : <><strong>{goalValue(goal, t.value!)}</strong>{t.reached ? ", reaches your goal" : ", not enough"}</>}</li>)}</ul></li>)}</ol>
          <p className="muted small">AI chose what to try. Code calculated every number and then cut each ask to the smallest that works.</p>
        </Details>
      )}
      {s.found_by === "fixed" && !s.already && <p className="muted small">Found by trying a fixed list of changes, without AI.</p>}
    </div>
  );
}

/** The agent only turns the question into term changes; nothing is calculated until the founder says the plan is right. */
export function WhatIfPanel({ onDecided }: { onDecided: () => Promise<void> }) {
  const state = useLoad(api.whatif);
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
      <h2 id="whatif">Give us your goal, or ask about a change</h2>
      <p>Say what you want to walk away with, and the agent looks for the smallest changes that get you there.</p>
      <form className="form" onSubmit={ask}>
        <div className="field">
          <label htmlFor="wi-q">Ask in your own words</label>
          <textarea id="wi-q" rows={2} maxLength={600} placeholder={GOAL} value={question} onChange={(e) => setQuestion(e.target.value)} />
        </div>
        <div className="row"><Button type="submit" variant="secondary" loading={busy === "plan"} disabled={!question.trim()}>Ask</Button>
          {!question && !plan && <><button type="button" className="link" onClick={() => setQuestion(GOAL)}>Example goal</button><button type="button" className="link" onClick={() => setQuestion(EXAMPLE)}>Example change</button></>}</div>
      </form>
      {state.error && <Failure error={state.error} onRetry={reading ? state.reload : undefined} />}
      {reading && !state.error && <ReadingLine reading={reading} group="plan" reload={state.reload} />}
      {plan?.goal?.search && <GoalResult goal={plan.goal} results={results?.rows ?? []} />}
      {plan && !results && !reading && (
        <div className="plan" role="status">
          {plan.problems.map((p) => <p key={p}>{p}</p>)}
          {plan.goal && <>
            <h3>Is this your goal?</h3>
            <p><strong>{plan.goal.text}.</strong></p>
            {plan.goal.exit_assumed && <p>You gave no sale price, so we used {formatEur(plan.goal.exit!, true)}.</p>}
            {plan.goal.keep.length > 0 && <p>Will not be changed: {plan.goal.keep.join(", ")}.</p>}
            <Button loading={busy === "run"} onClick={() => act("run", async () => { await api.run(plan.plan_id); return api.whatif(); })}>Yes, find a way</Button>
            <p className="muted small">Not right? Reword it and ask again. Read by {plan.source_label}.</p>
          </>}
          {plan.scenarios.length > 0 && <>
            <h3>Is this what you meant?</h3>
            {plan.scenarios.map((sc, i) => <div key={i}><p><strong>Option {i + 1}</strong></p><ul>{sc.changes.map((c, j) => <li key={j}>{c.description} <span className="muted">(you wrote “{c.from_question}”)</span></li>)}</ul></div>)}
            <Button loading={busy === "run"} onClick={() => act("run", async () => ({ plan, results: (await api.run(plan.plan_id)) as WhatIfResults, reading: null }))}>Yes, calculate this</Button>
            <p className="muted small">Not right? Reword your question and ask again. Read by {plan.source_label}; calculated by code.</p>
          </>}
        </div>
      )}
      {results && results.rows.length > 0 && <>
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
    </section>
  );
}
