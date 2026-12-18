import { useState, type FormEvent } from "react";
import { api, type Feedback, type FeedbackIn } from "../api";
import { Button } from "../components/Button";
import { Details } from "../components/Details";
import { asApiError } from "../useLoad";

const CHANGED = [["yes", "Yes"], ["no", "No"], ["not_sure", "Not sure"]] as const;
const ROLES = [["founder", "Founder"], ["ex_founder", "Former founder"], ["student", "Student"], ["other", "Other"]] as const;
const num = (v: string) => (v.trim() === "" ? null : Number(v));

/** Optional five questions. Saved only in this session and its log.json. */
export function FeedbackCard({ saved, onSaved }: { saved: Feedback | null | undefined; onSaved: () => Promise<void> }) {
  const [minutes, setMinutes] = useState(saved?.manual_minutes_estimate?.toString() ?? "");
  const [changed, setChanged] = useState<FeedbackIn["changed_a_decision"] | "">(saved?.changed_a_decision ?? "");
  const [pay, setPay] = useState(saved?.would_pay_eur_per_round?.toString() ?? "");
  const [role, setRole] = useState<FeedbackIn["role"] | "">(saved?.role ?? "");
  const [comment, setComment] = useState(saved?.comment ?? "");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(saved ? { ok: true, text: `Saved ${new Date(saved.submitted_at).toLocaleString()}.` } : null);
  const badNum = [minutes, pay].some((v) => v.trim() !== "" && !(Number(v) >= 0));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!changed || !role || badNum) return setMsg({ ok: false, text: "Please answer the two choice questions. Numbers must be 0 or more." });
    setBusy(true); setMsg(null);
    try {
      await api.feedback({ manual_minutes_estimate: num(minutes), changed_a_decision: changed, would_pay_eur_per_round: num(pay), role, comment: comment.trim() });
      setMsg({ ok: true, text: "Thank you. Saved in your full record." });
      await onSaved();
    } catch (err) { const a = asApiError(err); setMsg({ ok: false, text: `${a.message} ${a.next_step}`.trim() }); }
    finally { setBusy(false); }
  };

  return (
    <section aria-labelledby="fb">
      <h2 id="fb">Did this help?</h2>
      <Details summary="Answer five quick questions (optional)">
        <p className="muted">Your answers are saved only in the full record you download. No names, no documents, nothing sent to us.</p>
        <form className="form" onSubmit={submit} noValidate>
          <div className="field">
            <label htmlFor="fb-min">How long would this take you by hand?</label>
            <div className="input-unit"><input id="fb-min" type="number" min={0} inputMode="numeric" value={minutes} onChange={(e) => setMinutes(e.target.value)} /><span className="muted">minutes</span></div>
          </div>
          <div className="field">
            <label htmlFor="fb-pay">What would you pay to check one round?</label>
            <div className="input-unit"><input id="fb-pay" type="number" min={0} inputMode="numeric" value={pay} onChange={(e) => setPay(e.target.value)} /><span className="muted">EUR</span></div>
          </div>
          <fieldset><legend>Did it change one of your decisions?</legend>
            <div className="row">{CHANGED.map(([v, l]) => <label key={v} className="radio"><input type="radio" name="fb-changed" checked={changed === v} onChange={() => setChanged(v)} />{l}</label>)}</div>
          </fieldset>
          <fieldset><legend>You are a…</legend>
            <div className="row">{ROLES.map(([v, l]) => <label key={v} className="radio"><input type="radio" name="fb-role" checked={role === v} onChange={() => setRole(v)} />{l}</label>)}</div>
          </fieldset>
          <div className="field">
            <label htmlFor="fb-comment">Anything else? No names, please.</label>
            <textarea id="fb-comment" rows={3} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} />
            <p className="muted small">{comment.length} of 500 characters</p>
          </div>
          {msg && <p role="status" className={msg.ok ? "done" : "field-error"}>{msg.text}</p>}
          <div><Button type="submit" variant="secondary" loading={busy}>{saved ? "Update my answers" : "Save my answers"}</Button></div>
        </form>
      </Details>
    </section>
  );
}
