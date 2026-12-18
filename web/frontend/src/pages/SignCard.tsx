import { useState } from "react";
import { api, type ApiError, type Sign } from "../api";
import { asApiError } from "../useLoad";
import { Failure } from "./common";

export const SIGN: [Sign, string][] = [["yes", "Yes"], ["no", "No"], ["not_sure", "Not sure"]];
const said = (a: Sign) => SIGN.find(([v]) => v === a)![1].toLowerCase();

/** The question from the guesses step, asked again after the results. Round Check never suggests an answer. */
export function SignCard({ before, after, onSaved }: { before?: Sign | null; after?: Sign | null; onSaved: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const answer = async (a: Sign) => {
    setBusy(true); setError(null);
    try { await api.sign(a); await onSaved(); } catch (e) { setError(asApiError(e)); } finally { setBusy(false); }
  };
  return (
    <section aria-labelledby="sign">
      <h2 id="sign">Now that you have seen this, would you sign it as it is?</h2>
      <p>It is your decision, and we have no view on it. {before && <>Before the numbers, you said <strong>{said(before)}</strong>.</>}</p>
      <div className="choices" role="group" aria-labelledby="sign" aria-busy={busy}>
        {SIGN.map(([v, l]) => <button key={v} type="button" aria-pressed={after === v} onClick={() => !busy && answer(v)}>{l}</button>)}
      </div>
      {after && <p role="status" className="done">{!before ? "Saved in your full record." : before === after ? "Same answer as before the numbers. Saved in your full record." : `You changed your answer, from ${said(before)} to ${said(after)}. Saved in your full record.`}</p>}
      {error && <Failure error={error} />}
    </section>
  );
}
