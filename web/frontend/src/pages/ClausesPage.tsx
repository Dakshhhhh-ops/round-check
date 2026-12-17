import { useState } from "react";
import { api, type ClauseDecide, type DifferingClause } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { DecisionForm } from "../components/DecisionForm";
import { Money } from "../components/Money";
import { QuoteBlock } from "../components/QuoteBlock";
import { asApiError, useLoad } from "../useLoad";
import { Decided } from "./ConflictsPage";
import { Failure, Loading, PageHead, type PageProps } from "./common";

export function ClausesPage({ snap, refresh, go }: PageProps) {
  const view = useLoad(api.clauses);
  const [busy, setBusy] = useState(false);
  if (view.loading) return <Loading>Comparing each clause with public standards and costing the differences…</Loading>;
  if (view.error && !view.data) return <Failure error={view.error} onRetry={view.reload} />;
  const v = view.data!;

  const ack = async () => {
    setBusy(true); view.setError(null);
    try { await api.acknowledge(); await Promise.all([view.reload(), refresh()]); } catch (e) { view.setError(asApiError(e)); } finally { setBusy(false); }
  };
  const decide = async (c: DifferingClause, choice: string, reason: string) => {
    await api.decideClause({ subject: c.subject, choice: choice as ClauseDecide["choice"], reason });
    await Promise.all([view.reload(), refresh()]);
  };
  const done = v.decided === v.total && (v.matching.length === 0 || !!v.acknowledged_at);

  return (
    <>
      <PageHead title="Clauses against public standards" lede="Standard clauses are listed once for you to acknowledge. Each clause that differs shows the standard, the source, your quote and what the difference costs you." />
      {view.error && <div style={{ marginBottom: 16 }}><Failure error={view.error} /></div>}
      {v.matching.length > 0 && (
        <Card title={`${v.matching.length} clauses match the standard`}>
          <ul className="plain">
            {v.matching.map((m) => <li key={m.clause}><strong>{m.clause}</strong>{m.page ? <span className="muted num"> · p.{m.page}</span> : null}: {m.what_changes}</li>)}
          </ul>
          <div style={{ marginTop: 12 }}>
            {v.acknowledged_at ? <span className="delta-good">✓ Acknowledged {new Date(v.acknowledged_at).toLocaleString()}</span>
              : <Button variant="secondary" loading={busy} onClick={ack}>I have read these standard clauses</Button>}
          </div>
        </Card>
      )}
      {v.total > 0 && <div className="progress-line" role="status" style={{ marginTop: 16 }}><span className="num">{v.decided} of {v.total}</span> differing clauses decided</div>}
      <div className="stack">
        {v.differing.map((c) => (
          <Card key={c.subject} title={c.clause} aside={c.cost_20m !== null ? <span className="tag tag-red">costs you <Money value={c.cost_20m} /> at €20M</span> : undefined}>
            <div className="stack" style={{ gap: 12 }}>
              <div><span className="eyebrow">Public standard</span><p>{c.standard} <a href={c.standard_source} target="_blank" rel="noreferrer">Source</a></p></div>
              {c.found_quote && <div><span className="eyebrow">Your term sheet</span><QuoteBlock quote={c.found_quote} page={c.page} file={snap.files?.files.term ?? "term sheet"} /></div>}
              <div><span className="eyebrow">What changes</span><p>{c.what_changes}</p></div>
              {c.cost && <div><span className="eyebrow">Cost</span><p>{c.cost}</p></div>}
              {c.glossary && <details className="glossary"><summary>What does this mean?</summary><p>{c.glossary}</p></details>}
              {c.decision ? <Decided d={c.decision} /> :
                <DecisionForm question="What will you do about it?" choices={v.choices} onSubmit={(d) => decide(c, d.choice, d.reason)} />}
            </div>
          </Card>
        ))}
      </div>
      <div className="row" style={{ marginTop: 16, justifyContent: "flex-end" }}>
        {!done && <span className="muted">Acknowledge the standard clauses and decide each differing one to continue.</span>}
        <Button disabled={!done} onClick={() => go(6)}>Continue to the report</Button>
      </div>
    </>
  );
}
