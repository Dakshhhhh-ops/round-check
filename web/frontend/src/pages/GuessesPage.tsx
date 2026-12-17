import { useEffect, useState } from "react";
import { api, type GuessValues } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Money } from "../components/Money";
import { asApiError, useLoad } from "../useLoad";
import { Failure, Loading, PageHead, type PageProps } from "./common";

const FIELDS: { key: keyof GuessValues; label: string; hint: string; unit: string; step: number }[] = [
  { key: "dilution_pts", label: "How many ownership points will you lose?", hint: "e.g. 10 means 45% → 35%", unit: "pts", step: 0.5 },
  { key: "payout_20m", label: "What do you take home if the company sells for €20M?", hint: "in euros, before tax", unit: "€", step: 100000 },
  { key: "runway_months", label: "How many months of runway after the round?", hint: "until the bank account hits zero", unit: "months", step: 1 },
];

export function GuessesPage({ refresh, go }: PageProps) {
  const view = useLoad(api.guesses);
  const [holder, setHolder] = useState("");
  const [vals, setVals] = useState<Record<keyof GuessValues, string>>({ dilution_pts: "", payout_20m: "", runway_months: "" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const d = view.data;
    if (!d || d.locked) return;
    setHolder(d.default_holder);
    setVals({ dilution_pts: String(d.example_values.dilution_pts), payout_20m: String(d.example_values.payout_20m), runway_months: String(d.example_values.runway_months) });
  }, [view.data]);

  if (view.loading) return <Loading>Loading your cap table…</Loading>;
  if (view.error && !view.data) return <Failure error={view.error} onRetry={view.reload} />;
  const d = view.data!;

  if (d.locked) {
    const l = d.locked;
    return (
      <>
        <PageHead title="Your guesses are locked" lede={<>Locked at {new Date(l.locked_at).toLocaleString()} for {l.holder}. They cannot change now, so the reveal is a fair test of your intuition.</>} />
        <Card title="Locked guesses">
          <dl className="facts">
            <div><dt>Dilution</dt><dd className="num">{l.dilution_pts} pts</dd></div>
            <div><dt>Payout at €20M</dt><dd><Money value={l.payout_20m} /></dd></div>
            <div><dt>Runway</dt><dd className="num">{l.runway_months} months</dd></div>
          </dl>
          {l.example_note && <p className="note">{l.example_note}</p>}
        </Card>
        <div className="row" style={{ marginTop: 16 }}><Button onClick={() => go(2)}>Continue to confirm terms</Button></div>
      </>
    );
  }

  const nums = Object.fromEntries(FIELDS.map((f) => [f.key, Number(vals[f.key])])) as GuessValues;
  const invalid = FIELDS.filter((f) => vals[f.key].trim() === "" || !Number.isFinite(nums[f.key]) || nums[f.key] < 0 || (f.key === "dilution_pts" && nums[f.key] > 100));

  const lock = async () => {
    setBusy(true); view.setError(null);
    try { await api.lockGuesses({ holder, ...nums }); await refresh(); await view.reload(); }
    catch (e) { view.setError(asApiError(e)); } finally { setBusy(false); }
  };

  return (
    <>
      <PageHead title="Before you see any maths: your gut feeling" lede="Three quick guesses. They are locked before the numbers appear, so you can see where your intuition about this round is off." />
      {view.error && <div style={{ marginBottom: 16 }}><Failure error={view.error} /></div>}
      <Card title="Your guesses">
        <p className="note" style={{ marginTop: 0 }}>Example values are filled in: change them to your own guess.</p>
        <div className="stack">
          <div className="field">
            <label htmlFor="holder">Whose stake are we checking?</label>
            <select id="holder" className="input" value={holder} onChange={(e) => setHolder(e.target.value)}>
              {d.holders.map((h) => <option key={h.name} value={h.name}>{h.name} ({h.ownership_pct.toFixed(1)}% today)</option>)}
            </select>
          </div>
          {FIELDS.map((f) => {
            const bad = invalid.includes(f);
            return (
              <div className="field" key={f.key}>
                <label htmlFor={f.key}>{f.label}</label>
                <div className="input-unit">
                  <input id={f.key} className="input num" type="number" inputMode="decimal" min={0} step={f.step} value={vals[f.key]}
                    onChange={(e) => setVals((v) => ({ ...v, [f.key]: e.target.value }))} aria-invalid={bad} aria-describedby={`${f.key}-hint`} />
                  <span className="muted">{f.unit}</span>
                </div>
                <span id={`${f.key}-hint`} className={bad ? "field-error" : "muted"} style={{ fontSize: 14 }}>{bad ? "Enter a number of 0 or more (dilution at most 100)." : f.hint}</span>
              </div>
            );
          })}
        </div>
        <div className="row" style={{ marginTop: 20 }}>
          <Button loading={busy} disabled={invalid.length > 0 || !holder} onClick={lock}>Lock my guesses</Button>
          <span className="muted" style={{ fontSize: 14 }}>You cannot change them after this.</span>
        </div>
      </Card>
    </>
  );
}
