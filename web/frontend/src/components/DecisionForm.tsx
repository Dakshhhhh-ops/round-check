import { useId, useState, type FormEvent } from "react";
import type { Option } from "../api";
import { asApiError } from "../useLoad";
import { Button } from "./Button";

export type DecisionInput = { choice: string; reason: string; cell?: string };
type Props = {
  question: string;
  choices: Option[];
  onSubmit: (d: DecisionInput) => Promise<unknown>;
  /** choosing this value also asks for the model cell to fix (deck-is-right) */
  cellChoice?: string;
};

export const MIN_REASON = 10;

/** One decision at a time: a choice plus a written reason. There is deliberately no bulk approve. */
export function DecisionForm({ question, choices, onSubmit, cellChoice }: Props) {
  const id = useId();
  const [choice, setChoice] = useState("");
  const [reason, setReason] = useState("");
  const [cell, setCell] = useState("");
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverErr, setServerErr] = useState("");
  const needsCell = !!cellChoice && choice === cellChoice;
  const choiceErr = tried && !choice ? "Pick one option." : "";
  const reasonErr = tried && reason.trim().length < MIN_REASON ? `Write a short sentence on why (at least ${MIN_REASON} characters).` : "";
  const cellErr = tried && needsCell && !cell.trim() ? "Name the model cell to fix, like Summary!C7." : "";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setTried(true);
    setServerErr("");
    if (!choice || reason.trim().length < MIN_REASON || (needsCell && !cell.trim())) return;
    setBusy(true);
    try { await onSubmit({ choice, reason: reason.trim(), cell: needsCell ? cell.trim() : undefined }); }
    catch (err) { const a = asApiError(err); setServerErr(`${a.message} ${a.next_step}`.trim()); }
    finally { setBusy(false); }
  };

  return (
    <form className="stack" onSubmit={submit} noValidate>
      <fieldset className="field">
        <legend>{question}</legend>
        <div className="choices">
          {choices.map((c) => (
            <label key={String(c.value)} className="choice">
              <input type="radio" name={`${id}-choice`} value={String(c.value)} checked={choice === String(c.value)} onChange={() => setChoice(String(c.value))}
                aria-describedby={choiceErr ? `${id}-ce` : undefined} />
              <span>{c.label}</span>
            </label>
          ))}
        </div>
        {choiceErr && <span id={`${id}-ce`} className="field-error">{choiceErr}</span>}
      </fieldset>
      {needsCell && (
        <div className="field">
          <label htmlFor={`${id}-cell`}>Which model cell will you fix?</label>
          <input id={`${id}-cell`} className="input num" placeholder="Summary!B3" value={cell} onChange={(e) => setCell(e.target.value)}
            aria-invalid={!!cellErr} aria-describedby={cellErr ? `${id}-cl` : undefined} />
          {cellErr && <span id={`${id}-cl`} className="field-error">{cellErr}</span>}
        </div>
      )}
      <div className="field">
        <label htmlFor={`${id}-reason`}>Why? (goes into your report)</label>
        <textarea id={`${id}-reason`} className="input" value={reason} onChange={(e) => setReason(e.target.value)}
          aria-invalid={!!reasonErr} aria-describedby={reasonErr ? `${id}-re` : undefined} required />
        {reasonErr && <span id={`${id}-re`} className="field-error">{reasonErr}</span>}
      </div>
      {serverErr && <p className="field-error" role="alert">{serverErr}</p>}
      <div><Button type="submit" loading={busy}>Record decision</Button></div>
    </form>
  );
}
