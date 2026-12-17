import { useEffect, useState } from "react";
import { api, type DocKind, type TermCard, type TermsConfirm, type TermValue, type TermsView } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { QuoteBlock } from "../components/QuoteBlock";
import { asApiError, useLoad } from "../useLoad";
import { Failure, Loading, PageHead, fmtTerm, quoteMatch, type PageProps } from "./common";

type Entry = { value: TermValue; nid: boolean; ticked: boolean; editing: boolean };
type State = Partial<Record<DocKind, Record<string, Entry>>>;

const initial = (v: TermsView): State =>
  Object.fromEntries(v.documents.map((d) => [d.doc, Object.fromEntries(d.groups.flatMap((g) => g.terms).map((t) => [t.key, { value: t.value, nid: false, ticked: false, editing: false }]))]));

function ValueInput({ term, value, onChange, id }: { term: TermCard; value: TermValue; onChange: (v: TermValue) => void; id: string }) {
  if (term.input === "choice" || term.input === "bool") {
    const opts = term.input === "bool" ? [{ value: true, label: "Yes" }, { value: false, label: "No" }] : term.options ?? [];
    const at = opts.findIndex((o) => o.value === value);
    return (
      <select id={id} className="input" value={at} onChange={(e) => onChange(+e.target.value < 0 ? null : opts[+e.target.value].value)}>
        <option value={-1}>Choose…</option>
        {opts.map((o, i) => <option key={i} value={i}>{o.label}</option>)}
      </select>
    );
  }
  const pct = term.input === "pct";
  const shown = value === null || value === "" ? "" : pct ? +(Number(value) * 100).toFixed(4) : Number(value);
  return (
    <div className="input-unit">
      <input id={id} className="input num" type="number" inputMode="decimal" value={shown}
        onChange={(e) => onChange(e.target.value === "" ? null : pct ? Number(e.target.value) / 100 : Number(e.target.value))} />
      <span className="muted">{pct ? "%" : term.input === "mult" ? "x" : term.input === "money" ? "EUR" : ""}</span>
    </div>
  );
}

export function TermsPage({ refresh, go }: PageProps) {
  const view = useLoad(api.terms);
  const [state, setState] = useState<State>({});
  const [busy, setBusy] = useState(false);

  useEffect(() => { if (view.data && !view.data.confirmed) setState(initial(view.data)); }, [view.data]);

  if (view.loading) return <Loading>Reading the term sheet. With an AI model this can take a minute; pattern matching is instant.</Loading>;
  if (view.error && !view.data) return <Failure error={view.error} onRetry={view.reload} />;
  const v = view.data!;

  const act = async (call: () => Promise<TermsView>) => {
    setBusy(true); view.setError(null);
    try { view.setData(await call()); await refresh(); } catch (e) { view.setError(asApiError(e)); } finally { setBusy(false); }
  };

  if (v.confirmed) {
    return (
      <>
        <PageHead title="Terms confirmed" lede="These are the values the maths will use. Each one was checked by you against its quote." />
        {view.error && <div style={{ marginBottom: 16 }}><Failure error={view.error} /></div>}
        <Card title="Confirmed terms" scroll>
          <table className="ledger">
            <thead><tr><th scope="col">Term</th><th scope="col">Document</th><th scope="col">Value</th><th scope="col">Status</th><th scope="col">Page</th></tr></thead>
            <tbody>{(v.confirmed_terms ?? []).map((r) => {
              const card = v.documents.flatMap((d) => d.groups.flatMap((g) => g.terms)).find((t) => t.key === r.key);
              return <tr key={r.document + r.key}><td>{r.label}</td><td>{r.document}</td><td className="num">{card ? fmtTerm(card, r.value) : String(r.value)}</td><td>{r.status.replace("_", " ")}</td><td className="num">{r.page ?? "—"}</td></tr>;
            })}</tbody>
          </table>
        </Card>
        <div className="row" style={{ marginTop: 16, justifyContent: "space-between" }}>
          <Button variant="danger" loading={busy} onClick={() => { if (confirm("Re-opening the terms clears the maths and all your decisions. Continue?")) act(api.reopenTerms); }}>Re-open terms</Button>
          <Button onClick={() => go(3)}>See the maths</Button>
        </div>
      </>
    );
  }

  const instrument = state.term?.instrument?.value;
  const naForPriced = (t: TermCard, e: Entry) => t.safe_only && t.status === "not_found" && e.value === null && instrument === "priced";
  const all = v.documents.flatMap((d) => d.groups.flatMap((g) => g.terms.map((t) => ({ doc: d.doc, t, e: state[d.doc]?.[t.key] })))).filter((x) => x.e);
  const covered = all.filter(({ t, e }) => e!.ticked || naForPriced(t, e!)).length;
  const set = (doc: DocKind, key: string, patch: Partial<Entry>) => setState((s) => ({ ...s, [doc]: { ...s[doc], [key]: { ...s[doc]![key], ...patch } } }));

  const submit = () => {
    const body: TermsConfirm = { documents: {} };
    for (const d of v.documents) {
      const entries = state[d.doc] ?? {};
      body.documents[d.doc] = {
        values: Object.fromEntries(Object.entries(entries).map(([k, e]) => [k, { value: e.nid ? null : e.value, not_in_document: e.nid }])),
        // the server only accepts clean, unchanged values through their group's tick; send it once the founder has confirmed each of them
        group_ticks: d.groups.filter((g) => g.terms.every((t) => !t.group_tick_ok || entries[t.key]?.ticked)).map((g) => g.name),
        own_ticks: Object.entries(entries).filter(([, e]) => e.ticked).map(([k]) => k),
      };
    }
    act(() => api.confirmTerms(body));
  };

  return (
    <>
      <PageHead title="Check each term against its quote" lede="Read the quote, then confirm the value or correct it. There is no approve-all: every term is checked by you, one by one." />
      {v.missing.length > 0 && <p className="note">The document seems to state these but they were not found: {v.missing.join(", ")}. Type them in below.</p>}
      <div className="progress-line" role="status"><span className="num">{covered} of {all.length}</span> terms reviewed</div>
      {v.documents.map((d) => (
        <section key={d.doc} className="stack" style={{ marginBottom: 24 }}>
          <h2 style={{ fontSize: 22 }}>{d.title}</h2>
          {d.groups.map((g) => (
            <Card key={g.name} title={g.name}>
              <div className="stack">
                {g.terms.map((t) => {
                  const e = state[d.doc]?.[t.key];
                  if (!e) return null;
                  const id = `${d.doc}-${t.key}`;
                  const na = naForPriced(t, e);
                  return (
                    <article key={t.key} className="term" data-done={e.ticked || na}>
                      <header className="term-head">
                        <h3>{t.label}</h3>
                        <span className="tag">{t.source_label}</span>
                      </header>
                      {na ? <p className="muted">N/A for a priced round.</p> : <>
                        <p className="term-value num">{e.nid ? "Not in the document" : fmtTerm(t, e.value)}{e.value !== t.value && !e.nid && <span className="tag tag-amber">edited by you</span>}</p>
                        {t.quote ? (
                          <QuoteBlock quote={t.quote} value={quoteMatch(t.quote, t.value)} page={t.page} file={d.filename} confirmed={e.ticked}
                            onConfirm={e.value === null && !e.nid ? undefined : () => set(d.doc, t.key, { ticked: true, editing: false })}
                            onEdit={() => set(d.doc, t.key, { editing: true, ticked: false, nid: false })} />
                        ) : (
                          <div className="row">
                            <span className="muted">No quote found in {d.filename}.</span>
                            {e.ticked ? <span className="delta-good">✓ Checked</span> : <>
                              {!e.editing && <Button variant="secondary" onClick={() => set(d.doc, t.key, { editing: true })}>Type the value</Button>}
                              <Button variant="secondary" onClick={() => set(d.doc, t.key, { nid: true, value: null, ticked: true, editing: false })}>Not in the document</Button>
                            </>}
                          </div>
                        )}
                        {e.ticked && !t.quote && <Button variant="secondary" onClick={() => set(d.doc, t.key, { ticked: false, nid: false, editing: true })}>Change</Button>}
                        {e.editing && (
                          <div className="field term-edit">
                            <label htmlFor={id}>Value from your document</label>
                            <div className="row" style={{ flexWrap: "nowrap" }}>
                              <ValueInput id={id} term={t} value={e.value} onChange={(val) => set(d.doc, t.key, { value: val })} />
                              <Button disabled={e.value === null} onClick={() => set(d.doc, t.key, { ticked: true, editing: false })}>Confirm</Button>
                            </div>
                          </div>
                        )}
                      </>}
                      {t.glossary && <details className="glossary"><summary>What does this mean?</summary><p>{t.glossary}</p></details>}
                    </article>
                  );
                })}
              </div>
            </Card>
          ))}
        </section>
      ))}
      {view.error && <div style={{ marginBottom: 16 }}><Failure error={view.error} /></div>}
      <div className="row sticky-actions">
        <Button loading={busy} disabled={covered < all.length} onClick={submit}>Use these {all.length} terms</Button>
        {covered < all.length && <span className="muted">{all.length - covered} still to check</span>}
      </div>
    </>
  );
}
