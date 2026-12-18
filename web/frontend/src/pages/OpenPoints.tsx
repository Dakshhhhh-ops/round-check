import { useId, useRef, useState, type FormEvent } from "react";
import { api, type Choice, type ClauseDecide, type ConflictDecide, type OpenPoint } from "../api";
import { Button } from "../components/Button";
import { Details } from "../components/Details";
import { formatEur } from "../components/Money";
import { Source } from "../components/Source";
import { asApiError } from "../useLoad";

export const MIN_REASON = 10;
const fmt = (metric: string, v: number | null) =>
  v === null ? "nothing" : metric === "runway_months" ? `${+v.toFixed(1)} months` : metric === "headcount" ? `${v} people` : formatEur(v);

type Form = { choice: Choice; note: string; cell: string; error: string };

function Point({ point, onSaved }: { point: OpenPoint; onSaved: () => Promise<void> }) {
  const id = useId();
  const li = useRef<HTMLLIElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState<Form | null>(null);
  const item = (point.conflict ?? point.clause)!;
  const { conflict: cf, clause: cl } = point;
  const doc = cf ? "deck" : /existing SAFE/.test(point.subject) ? "safe" : "term";
  const page = cf ? cf.deck_page : cl!.page, quote = cf ? cf.deck_quote : cl!.found_quote;
  const decision = item.decision;
  const impact = point.impact_20m === null ? null : Math.round(point.impact_20m);

  // closing the form gives focus back to the chosen answer, or the first one
  const closeForm = () => { setForm(null); requestAnimationFrame(() => (li.current?.querySelector<HTMLElement>("[aria-pressed=true]") ?? li.current?.querySelector<HTMLElement>(".choices button"))?.focus()); };

  const save = async (choice: string, reason: string, cell?: string) => {
    if (busy) return;
    setBusy(true); setError("");
    try {
      if (point.kind === "conflict") await api.decideConflict({ subject: point.subject, choice: choice as ConflictDecide["choice"], reason, model_cell_to_fix: cell || null });
      else await api.decideClause({ subject: point.subject, choice: choice as ClauseDecide["choice"], reason });
      await onSaved();
      if (form) closeForm();
    } catch (e) { const a = asApiError(e); setError(`${a.message} ${a.next_step}`.trim()); }
    finally { setBusy(false); }
  };
  const pick = (c: Choice) => {
    if (c.value === decision?.choice) return setForm(null);
    if (c.reason_required || c.cell_required) { setError(""); return setForm({ choice: c, note: "", cell: "", error: "" }); }
    save(c.value, "");
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const f = form!;
    if (f.choice.reason_required && f.note.trim().length < MIN_REASON) return setForm({ ...f, error: `Write a short sentence, at least ${MIN_REASON} characters.` });
    if (f.choice.cell_required && !f.cell.trim()) return setForm({ ...f, error: "Name the cell to fix in your model, like Summary!C7." });
    save(f.choice.value, f.note.trim(), f.cell.trim());
  };

  return (
    <li ref={li} className="point" data-done={!!decision}>
      <div className="point-head">
        <h3 id={`${id}-t`}>{point.subject}</h3>
        <p className={impact ? "impact" : "muted"}>{impact ? `${formatEur(Math.abs(impact))} ${impact > 0 ? "less" : "more"} for you` : cl ? (impact === 0 ? (/(more|less) at/.test(cl.cost ?? "") ? "No cost at a €20M sale, but not at every price" : "No cost at the sale prices checked") : "No price calculated") : cf!.severity_label}</p>
      </div>
      {cf && <p>Your deck says <strong>{fmt(cf.metric, cf.deck_value)}</strong>. Your model says <strong>{fmt(cf.metric, cf.model_value)}</strong>.</p>}
      {cl?.glossary && <p>{cl.glossary.replace(/^[^:]+: (.)/, (_, c: string) => c.toUpperCase())}</p>}
      <p><q>{quote}</q> {page ? <Source named doc={doc} page={page} quote={quote} /> : <span className="muted">{doc === "deck" ? "deck" : doc === "safe" ? "existing SAFE" : "term sheet"}</span>}</p>
      {cl && <p><span className="muted">What is usual:</span> {cl.standard}</p>}

      <div className="answer">
      <div className="choices" role="group" aria-labelledby={`${id}-t`} aria-busy={busy}>
        {point.choices.map((c) => (
          <button key={c.value} type="button" data-flow={decision ? undefined : "choice"} data-value={c.value} aria-pressed={decision?.choice === c.value} aria-expanded={c.reason_required ? form?.choice.value === c.value && decision?.choice !== c.value : undefined} onClick={() => pick(c)}>{c.label}{c.reason_required && decision?.choice !== c.value ? "…" : ""}</button>
        ))}
      </div>
      <p className="point-status" role="status">
        {busy ? "Saving…" : decision ? <><span className="done">✓ Saved</span>{decision.reason && <> “{decision.reason}”</>}</> : <span className="muted">Not decided yet</span>}
        {decision && !busy && !form && <button type="button" className="link" aria-label={`${decision.reason ? "Edit" : "Add a"} note for ${point.subject}`} onClick={() => {
          const c = point.choices.find((x) => x.value === decision.choice)!;
          setForm({ choice: c, note: decision.reason ?? "", cell: String((decision as Record<string, unknown>).model_cell_to_fix ?? ""), error: "" });
        }}>{decision.reason ? "Edit note" : "Add a note"}</button>}
      </p>
      </div>
      {form && (
        <form className="editor" onSubmit={submit} noValidate onKeyDown={(e) => e.key === "Escape" && closeForm()}>
          {form.choice.cell_required && <label><span>Which cell in your model is wrong?</span><input autoFocus placeholder="Summary!B3" value={form.cell} onChange={(e) => setForm({ ...form, cell: e.target.value })} /></label>}
          <label><span>{form.choice.reason_required ? (cl ? "Why is this unusual clause fine for you?" : "Why is the deck right?") : "Your note"}</span>
            <textarea autoFocus={!form.choice.cell_required} rows={2} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} aria-invalid={!!form.error} aria-describedby={`${id}-e`} /></label>
          <p id={`${id}-e`} className="field-error" role="alert">{form.error}</p>
          <div className="row"><Button type="submit" loading={busy}>Save</Button><Button variant="quiet" onClick={closeForm}>Cancel</Button></div>
        </form>
      )}
      {error && <p className="field-error" role="alert">{error}</p>}
      <Details summary="Details">
        {cf && <><p>{cf.explanation}</p>{cf.context && <p>{cf.context}</p>}{cf.basis_differs && <p>The two figures may be counted in a different way.</p>}<p className="muted">Model cell: {cf.model_cell}. Deck page {cf.deck_page ?? "unknown"}.</p></>}
        {cl && <><p>{cl.what_changes}</p>{cl.cost ? <p>{cl.cost}</p> : <p>We cannot put a price on this clause.</p>}<p><a href={cl.standard_source} target="_blank" rel="noreferrer">Where the usual terms come from</a></p></>}
      </Details>
    </li>
  );
}

export function OpenPoints({ points, onSaved }: { points: OpenPoint[]; onSaved: () => Promise<void> }) {
  const done = points.filter((p) => p.status === "decided").length;
  if (points.length === 0) return null;
  return (
    <section aria-labelledby="points">
      <h2 id="points">Open points</h2>
      <p className="muted" role="status">{done === points.length ? "All decided. You can still change any answer." : `${done} of ${points.length} decided. Biggest cost first. You can stop any time: undecided points are marked as such.`}</p>
      <ol className="points">{points.map((p) => <Point key={`${p.kind}|${p.subject}`} point={p} onSaved={onSaved} />)}</ol>
    </section>
  );
}
