import { api, type ConflictDecide, type ConflictItem, type Decision } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { DecisionForm } from "../components/DecisionForm";
import { formatEur } from "../components/Money";
import { QuoteBlock } from "../components/QuoteBlock";
import { useLoad } from "../useLoad";
import { Failure, Loading, PageHead, type PageProps } from "./common";

const fmt = (metric: string, v: number | null) =>
  v === null ? "—" : /months|headcount|people/.test(metric) ? v.toLocaleString("en-US") : formatEur(v);

export function Decided({ d }: { d: Decision }) {
  return (
    <div className="decided" role="status">
      <strong>✓ {d.choice_label ?? d.choice}</strong> <span className="muted num" style={{ fontSize: 13 }}>{new Date(d.at).toLocaleString()}</span>
      {d.reason && <p>“{d.reason}”</p>}
    </div>
  );
}

export function ConflictsPage({ refresh, go }: PageProps) {
  const view = useLoad(api.conflicts);
  if (view.loading) return <Loading>Reading the deck and checking each claim against the model. With an AI model this can take a minute.</Loading>;
  if (view.error && !view.data) return <Failure error={view.error} onRetry={view.reload} />;
  const v = view.data!;

  const decide = async (item: ConflictItem, choice: string, reason: string, cell?: string) => {
    await api.decideConflict({ subject: item.subject, choice: choice as ConflictDecide["choice"], reason, model_cell_to_fix: cell ?? null });
    await Promise.all([view.reload(), refresh()]);
  };

  return (
    <>
      <PageHead title="Where the deck and the model disagree" lede="Each claim in your pitch deck is checked against your financial model. Decide each one yourself and say why; the report keeps your reasons." />
      {!v.deck_uploaded && <Card title="No deck uploaded"><p className="muted">Nothing to compare: no pitch deck was uploaded. You can continue.</p></Card>}
      {v.not_checked.length > 0 && <p className="note">Not checked (no matching number in the model): {v.not_checked.join(", ")}.</p>}
      {v.total > 0 && <div className="progress-line" role="status"><span className="num">{v.decided} of {v.total}</span> decided</div>}
      <div className="stack">
        {v.items.map((it) => (
          <Card key={it.subject} title={it.subject} aside={<span className={`tag sev-${it.severity}`}>{it.severity_label}</span>}>
            <div className="grid-2">
              <div>
                <span className="eyebrow">Deck says</span>
                <p className="term-value num">{fmt(it.metric, it.deck_value)}</p>
                {it.deck_quote && <QuoteBlock quote={it.deck_quote} page={it.deck_page} file="deck" />}
              </div>
              <div>
                <span className="eyebrow">Model says</span>
                <p className="term-value num">{fmt(it.metric, it.model_value)}</p>
                <p className="muted num" style={{ fontSize: 14 }}>{it.model_cell}</p>
              </div>
            </div>
            <p style={{ marginTop: 12 }}>{it.explanation}</p>
            {it.context && <p className="muted" style={{ marginTop: 6 }}>{it.context}</p>}
            {it.basis_differs && <p className="note">The deck and the model may measure this on a different basis.</p>}
            <div style={{ marginTop: 16 }}>
              {it.decision ? <Decided d={it.decision} /> :
                <DecisionForm question="Which one is right?" choices={v.choices} cellChoice="deck_right" onSubmit={(d) => decide(it, d.choice, d.reason, d.cell)} />}
            </div>
          </Card>
        ))}
      </div>
      <div className="row" style={{ marginTop: 16, justifyContent: "flex-end" }}>
        {v.decided < v.total && <span className="muted">{v.total - v.decided} still to decide</span>}
        <Button disabled={v.decided < v.total} onClick={() => go(5)}>Continue to clauses</Button>
      </div>
    </>
  );
}
