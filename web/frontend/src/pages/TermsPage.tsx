import { useEffect, useState, type FormEvent } from "react";
import { api, type DocKind, type TermCard, type TermDocument, type TermsConfirm, type TermValue } from "../api";
import { Button } from "../components/Button";
import { Details } from "../components/Details";
import { Source } from "../components/Source";
import { TERM_PLAIN, termLabel } from "../plain";
import { asApiError, useReading } from "../useLoad";
import { Failure, Loading, PageHead, ReadingLine, fmtTerm, type PageProps } from "./common";

type Entry = { value: TermValue; nid: boolean; ticked: boolean };
type State = Record<string, Entry>;
const docName: Record<DocKind, string> = { term: "term sheet", safe: "existing SAFE" };
const CHECKED: Record<string, string> = {
  "own tick": "checked by you", "document tick": "checked by you, with the document", "typed by the founder": "typed by you",
  "not checked by the founder": "not checked by you", "n/a for a priced round": "does not apply to a priced round",
};
const k = (doc: DocKind, key: string) => `${doc}|${key}`;
const termsOf = (d: TermDocument) => d.groups.flatMap((g) => g.terms);

/** Inline editor for one value. Saving counts as the founder checking it; "not in the document" is its own answer. */
function Editor({ term, value, onSave, onAbsent, onCancel }: { term: TermCard; value: TermValue; onSave: (v: TermValue) => void; onAbsent?: () => void; onCancel: () => void }) {
  const pct = term.input === "pct";
  const opts = term.input === "bool" ? [{ value: true, label: "Yes" }, { value: false, label: "No" }] : term.input === "choice" ? term.options ?? [] : null;
  const [raw, setRaw] = useState(value === null ? "" : opts ? String(opts.findIndex((o) => o.value === value)) : String(pct ? +(Number(value) * 100).toFixed(4) : value));
  const ok = raw !== "" && raw !== "-1" && (!!opts || Number(raw) >= 0);
  const save = (e: FormEvent) => { e.preventDefault(); if (ok) onSave(opts ? opts[+raw].value : pct ? Number(raw) / 100 : Number(raw)); };
  const unit = pct ? "%" : term.input === "mult" ? "x" : term.input === "money" ? "EUR" : "";
  return (
    <form className="editor" onSubmit={save} onKeyDown={(e) => e.key === "Escape" && onCancel()}>
      <label>
        <span>{termLabel(term.label)} in your document</span>
        <span className="input-unit">
          {opts
            ? <select autoFocus value={raw} onChange={(e) => setRaw(e.target.value)}><option value="">Choose…</option>{opts.map((o, i) => <option key={i} value={i}>{o.label}</option>)}</select>
            : <input autoFocus type="number" inputMode="decimal" min={0} step="any" value={raw} onChange={(e) => setRaw(e.target.value)} />}
          {unit && <span className="muted">{unit}</span>}
        </span>
      </label>
      <div className="row">
        <Button type="submit" disabled={!ok}>Save</Button>
        {onAbsent && <Button variant="secondary" onClick={onAbsent}>It's not in the document</Button>}
        <Button variant="quiet" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}

const Quote = ({ t }: { t: TermCard }) => (t.quote ? <q>{t.quote}</q> : <span className="muted">No matching text found</span>);

export function TermsPage({ refresh, go }: PageProps) {
  const view = useReading(api.terms);
  const [state, setState] = useState<State>({});
  const [docTicks, setDocTicks] = useState<Partial<Record<DocKind, boolean>>>({});
  const [editing, setEditing] = useState("");
  const [serverOpen, setServerOpen] = useState<string[]>([]); // labels the server still wants checked after an edit changed what moves the numbers
  const [busy, setBusy] = useState(false);

  const v = view.data;
  const open = v && !v.confirmed && Object.keys(state).length > 0;
  useEffect(() => {
    if (!v || v.confirmed) return;
    setState(Object.fromEntries(v.documents.flatMap((d) => termsOf(d).map((t) => [k(d.doc, t.key), { value: t.value, nid: false, ticked: false }]))));
    setDocTicks({}); setServerOpen([]); setEditing("");
  }, [v]);

  const entry = (d: TermDocument, t: TermCard) => state[k(d.doc, t.key)];
  const na = (d: TermDocument, t: TermCard) => t.safe_only && t.status === "not_found" && entry(d, t).value === null && state[k(d.doc, "instrument")]?.value === "priced";
  const clean = (d: TermDocument, t: TermCard) => t.document_tick_ok && entry(d, t).value === t.value && !entry(d, t).nid;
  const needsEye = (d: TermDocument, t: TermCard) => !na(d, t) && !clean(d, t) && (t.moves_numbers || serverOpen.includes(`${t.label} (${d.filename})`));

  const eye = open ? v.documents.flatMap((d) => termsOf(d).filter((t) => needsEye(d, t)).map((t) => ({ d, t }))) : [];
  const eyeLeft = eye.filter(({ d, t }) => !entry(d, t).ticked).length;
  const docsLeft = open ? v.documents.filter((d) => termsOf(d).some((t) => clean(d, t)) && !docTicks[d.doc]).length : 0;
  const ready = !!open && !editing && eyeLeft + docsLeft === 0;

  const submit = async () => {
    const body: TermsConfirm = { documents: {} };
    for (const d of v!.documents) body.documents[d.doc] = {
      values: Object.fromEntries(termsOf(d).map((t) => [t.key, { value: entry(d, t).value, not_in_document: entry(d, t).nid }])),
      document_tick: !!docTicks[d.doc],
      own_ticks: termsOf(d).filter((t) => entry(d, t).ticked).map((t) => t.key),
    };
    setBusy(true); view.setError(null);
    try { await api.confirmTerms(body); await refresh(); go(3); }
    catch (e) {
      const a = asApiError(e);
      if (Array.isArray(a.details.unchecked)) setServerOpen(a.details.unchecked as string[]);
      view.setError(a); setBusy(false);
    }
  };
  // the last required check sends the terms and moves on; no extra button
  useEffect(() => { if (ready && !busy) submit(); }, [ready]); // eslint-disable-line react-hooks/exhaustive-deps

  // notices about the reading (what fell back, text we removed) arrive with the result
  useEffect(() => { if (v) refresh(); }, [!!v]); // eslint-disable-line react-hooks/exhaustive-deps

  if (view.reading && !view.error) return <ReadingLine reading={view.reading} group="terms" reload={view.reload} />;
  if (view.loading && !v) return <Loading>Reading your documents…</Loading>;
  if (!v) return <Failure error={view.error!} onRetry={view.reload} />;

  const reopen = async () => {
    if (!confirm("Changing a term recalculates everything and clears your decisions. Continue?")) return;
    setBusy(true); view.setError(null);
    try { view.setData(await api.reopenTerms()); await refresh(); } catch (e) { view.setError(asApiError(e)); } finally { setBusy(false); }
  };

  if (v.confirmed) {
    const cards = Object.fromEntries(v.documents.flatMap((d) => termsOf(d).map((t) => [`${d.filename}|${t.key}`, t])));
    return (
      <>
        <PageHead title="Your terms are checked" lede="The numbers are calculated from these values." />
        {view.error && <Failure error={view.error} />}
        <div className="action"><Button data-flow="next" onClick={() => go(3)}>See the numbers</Button><Button variant="secondary" loading={busy} onClick={reopen}>Change a term</Button></div>
        <table className="terms" role="table">
          <thead role="rowgroup"><tr role="row"><th role="columnheader">Term</th><th role="columnheader">Value</th><th role="columnheader">Document</th><th role="columnheader">Checked</th></tr></thead>
          <tbody role="rowgroup">{(v.confirmed_terms ?? []).map((r) => {
            const t = cards[`${r.document}|${r.key}`] ?? v.documents.flatMap(termsOf).find((x) => x.key === r.key);
            return <tr role="row" key={r.document + r.key}><th role="rowheader" scope="row">{termLabel(r.label)}</th><td role="cell" className="value">{t ? fmtTerm(t, r.value) : String(r.value)}</td>
              <td role="cell">{r.document}{r.page ? `, page ${r.page}` : ""}</td><td role="cell" className="muted">{CHECKED[r.checked_by] ?? r.checked_by}</td></tr>;
          })}</tbody>
        </table>
      </>
    );
  }
  if (!open) return null;

  const patch = (d: TermDocument, t: TermCard, e: Entry) => { setState((s) => ({ ...s, [k(d.doc, t.key)]: e })); setEditing(""); view.setError(null); };
  // closing the editor gives focus back to the row it came from
  const close = (d: TermDocument, t: TermCard) => { setEditing(""); requestAnimationFrame(() => document.getElementById(`change-${k(d.doc, t.key)}`)?.focus()); };
  const editor = (d: TermDocument, t: TermCard) => (
    <Editor term={t} value={entry(d, t).value} onCancel={() => close(d, t)}
      onSave={(value) => { patch(d, t, { value, nid: false, ticked: !(t.document_tick_ok && value === t.value) }); close(d, t); }}
      onAbsent={t.status === "not_found" ? () => { patch(d, t, { value: null, nid: true, ticked: true }); close(d, t); } : undefined} />
  );

  return (
    <>
      <PageHead title="Did we read your documents right?" lede={<>{eye.length > 0 && <>{eye.length === 1 ? "One value needs" : `${eye.length} values need`} your eye. Then compare </>}{eye.length === 0 && "Compare "}the rest with the quotes, one tick per document.</>} />
      {v.missing.length > 0 && <p className="note">Your document seems to mention these, but we could not read a value: {v.missing.map(termLabel).join(", ")}. You can add them below.</p>}

      {eye.length > 0 && (
        <section aria-labelledby="eye">
          <h2 id="eye">Needs your eye</h2>
          <p className="muted">We are less sure about these, and they change your numbers. Not sure either? Ask the person who sent the document before you confirm.</p>
          <ul className="eye">
            {eye.map(({ d, t }) => {
              const e = entry(d, t), id = k(d.doc, t.key);
              return (
                <li key={id} data-done={e.ticked}>
                  <div className="eye-text">
                    <h3>{termLabel(t.label)}: <span>{e.nid ? "not in the document" : fmtTerm(t, e.value)}</span></h3>
                    <p className="muted">{TERM_PLAIN[t.key]}</p>
                    {t.note && <p className="why">{t.note}</p>}
                    <p><Quote t={t} />{t.page && t.quote && <> <Source named doc={d.doc} page={t.page} quote={t.quote} /></>}</p>
                  </div>
                  {editing === id ? editor(d, t) : (
                    <div className="row">
                      {(e.value !== null || e.ticked) && <Button data-flow={e.ticked ? undefined : "tick"} variant={e.ticked ? "quiet" : "secondary"} aria-pressed={e.ticked} aria-label={`Confirm ${termLabel(t.label)}`}
                        onClick={() => patch(d, t, { ...e, nid: e.nid && !e.ticked, ticked: !e.ticked })}>{e.ticked ? "✓ Checked" : "Confirm"}</Button>}
                      <button type="button" id={`change-${id}`} className="link" aria-label={`Change ${termLabel(t.label)}`} onClick={() => setEditing(id)}>{e.value === null && !e.nid ? "Add the value" : "Change"}</button>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {v.documents.map((d) => {
        const rest = termsOf(d).filter((t) => !needsEye(d, t));
        const rows = rest.filter((t) => t.document_tick_ok && !na(d, t)), others = rest.filter((t) => !rows.includes(t));
        const n = rows.filter((t) => clean(d, t)).length;
        const table = (list: TermCard[]) => (
            <table className="terms" role="table" aria-labelledby={`doc-${d.doc}`}>
              <thead role="rowgroup"><tr role="row"><th role="columnheader">Term</th><th role="columnheader">Value</th><th role="columnheader">What the document says</th><th role="columnheader"><span className="sr-only">Change</span></th></tr></thead>
              <tbody role="rowgroup">
                {list.map((t) => {
                  const e = entry(d, t), id = k(d.doc, t.key), off = na(d, t);
                  return (
                    <tr role="row" key={id}>
                      <th role="rowheader" scope="row">{termLabel(t.label)}<small>{TERM_PLAIN[t.key]}</small></th>
                      {editing === id ? <td role="cell" colSpan={3}>{editor(d, t)}</td> : <>
                        <td role="cell" className="value">{off ? "—" : e.nid ? "Not in the document" : fmtTerm(t, e.value)}
                          {!off && !clean(d, t) && <small>{e.ticked ? "✓ checked by you" : "not checked by you"}</small>}</td>
                        <td role="cell">{off ? <span className="muted">Does not apply to a priced round</span> : <><Quote t={t} />{t.page && t.quote && <> <Source doc={d.doc} page={t.page} quote={t.quote} /></>}</>}</td>
                        <td role="cell" className="change"><button type="button" id={`change-${id}`} className="link" aria-label={`Change ${termLabel(t.label)}`} onClick={() => setEditing(id)}>Change</button></td>
                      </>}
                    </tr>
                  );
                })}
              </tbody>
            </table>
        );
        return (
          <section key={d.doc} aria-labelledby={`doc-${d.doc}`}>
            <h2 id={`doc-${d.doc}`}>Your {docName[d.doc]}</h2>
            {table(rows)}
            {n > 0 && (
              <label className="doc-tick">
                <input type="checkbox" data-flow={docTicks[d.doc] ? undefined : "tick"} checked={!!docTicks[d.doc]} disabled={busy} onChange={(e) => setDocTicks((x) => ({ ...x, [d.doc]: e.target.checked }))} />
                <span>I compared {n === 1 ? "this value with its quote" : `these ${n} values with their quotes`}</span>
              </label>
            )}
            {others.length > 0 && <Details summary={`${others.length} more, no check needed: they don't change your numbers`}><p className="muted">Nothing to do here, unless you spot a mistake.</p>{table(others)}</Details>}
            <p className="muted small">Read by {[...new Set(termsOf(d).map((t) => t.source_label))].join(" and ")}.</p>
          </section>
        );
      })}
      {view.error && <Failure error={view.error} onRetry={ready ? submit : undefined} />}
      <p className="status-line" role="status">{busy ? "Calculating your numbers…" : `${eyeLeft + docsLeft} check${eyeLeft + docsLeft === 1 ? "" : "s"} left. You'll see your numbers right after the last one.`}</p>
    </>
  );
}
