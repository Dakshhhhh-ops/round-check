import { useEffect, useState, type FormEvent } from "react";
import { api, type GuessValues, type Sign } from "../api";
import { Button } from "../components/Button";
import { fmtUnit } from "../components/GuessVsMaths";
import { asApiError, useLoad } from "../useLoad";
import { SIGN } from "./SignCard";
import { Failure, Loading, PageHead, type PageProps } from "./common";

const FIELDS: { key: keyof GuessValues; label: string; hint: string; unit: string }[] = [
  { key: "dilution_pts", label: "How much of the company will you give up?", hint: "In percentage points. Going from 45% to 35% is 10.", unit: "points" },
  { key: "payout_20m", label: "What do you take home if it sells for €20 million?", hint: "In euros, before tax.", unit: "EUR" },
  { key: "runway_months", label: "How many months will the money last?", hint: "Including the cash you already have.", unit: "months" },
];

export function GuessesPage({ refresh, go }: PageProps) {
  const view = useLoad(api.guesses);
  const [holder, setHolder] = useState("");
  const [vals, setVals] = useState<Record<keyof GuessValues, string>>({ dilution_pts: "", payout_20m: "", runway_months: "" });
  const [sign, setSign] = useState<Sign | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const d = view.data;
    if (!d || d.locked) return;
    setHolder(d.default_holder);
    setVals({ dilution_pts: String(d.example_values.dilution_pts), payout_20m: String(d.example_values.payout_20m), runway_months: String(d.example_values.runway_months) });
  }, [view.data]);

  if (view.loading && !view.data) return <Loading>Opening your cap table…</Loading>;
  if (!view.data) return <Failure error={view.error!} onRetry={view.reload} />;
  const d = view.data;

  if (d.locked) {
    const l = d.locked;
    return (
      <>
        <PageHead title="Your guesses are locked" lede={`Made for ${l.holder}. They stay as they are, so the comparison is honest.`} />
        <dl className="facts">
          <div><dt>You give up</dt><dd className="guess">{fmtUnit(l.dilution_pts, "pts")}</dd></div>
          <div><dt>You take home at €20M</dt><dd className="guess">{fmtUnit(l.payout_20m, "EUR")}</dd></div>
          <div><dt>The money lasts</dt><dd className="guess">{fmtUnit(l.runway_months, "months")}</dd></div>
        </dl>
        <Button data-flow="next" onClick={() => go(2)}>Continue</Button>
      </>
    );
  }

  const nums = Object.fromEntries(FIELDS.map((f) => [f.key, Number(vals[f.key])])) as GuessValues;
  const bad = (k: keyof GuessValues) => vals[k].trim() === "" || !(nums[k] >= 0) || (k === "dilution_pts" && nums[k] > 100);

  const lock = async (e: FormEvent) => {
    e.preventDefault();
    const first = FIELDS.find((f) => bad(f.key));
    if (first) return document.getElementById(first.key)?.focus();
    setBusy(true); view.setError(null);
    try { await api.lockGuesses({ holder, ...nums, would_sign: sign }); await refresh(); go(2); }
    catch (err) { view.setError(asApiError(err)); setBusy(false); }
  };

  return (
    <>
      <PageHead title="First, what does your gut say?" lede="Three quick guesses, before you see any maths. Example values are filled in: change them to your own guess." />
      {view.error && <Failure error={view.error} />}
      <form className="form" onSubmit={lock} noValidate>
        {d.holders.length > 1 && (
          <div className="field">
            <label htmlFor="holder">Who are you?</label>
            <select id="holder" value={holder} onChange={(e) => setHolder(e.target.value)}>
              {d.holders.map((h) => <option key={h.name} value={h.name}>{h.name}, owns {+h.ownership_pct.toFixed(1)}% today</option>)}
            </select>
          </div>
        )}
        {FIELDS.map((f) => (
          <div className="field" key={f.key}>
            <label htmlFor={f.key}>{f.label}</label>
            <p id={`${f.key}-hint`} className={bad(f.key) ? "field-error" : "muted"}>{bad(f.key) ? `Enter a number, 0 or more${f.key === "dilution_pts" ? " and at most 100" : ""}.` : f.hint}</p>
            <div className="input-unit">
              <input id={f.key} className="guess-input" type="number" inputMode="decimal" min={0} step="any" value={vals[f.key]}
                onChange={(e) => setVals((v) => ({ ...v, [f.key]: e.target.value }))} aria-invalid={bad(f.key)} aria-describedby={`${f.key}-hint`} />
              <span className="muted">{f.unit}</span>
            </div>
          </div>
        ))}
        <fieldset>
          <legend>Today, would you sign this round as it is? <span className="muted">(optional)</span></legend>
          <div className="row">{SIGN.map(([v, l]) => <label key={v} className="radio"><input type="radio" name="sign" checked={sign === v} onChange={() => setSign(v)} />{l}</label>)}</div>
        </fieldset>
        <div className="action"><Button data-flow="next" type="submit" loading={busy}>Lock my guesses</Button><p className="muted">You can't change them afterwards.</p></div>
      </form>
    </>
  );
}
