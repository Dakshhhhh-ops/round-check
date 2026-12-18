import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, type ApiError, type Reading, type Snapshot, type TermCard, type TermValue } from "../api";
import { Button } from "../components/Button";
import { ErrorBanner } from "../components/ErrorBanner";
import { formatEur } from "../components/Money";
import { asApiError } from "../useLoad";

export type PageProps = { snap: Snapshot; refresh: () => Promise<void>; go: (step: number) => void };

export function Loading({ children }: { children: ReactNode }) {
  return <p className="loading" role="status"><span className="spinner" aria-hidden />{children}</p>;
}

const WHAT: Record<string, string> = { "term sheet": "your term sheet", "existing SAFE": "your existing SAFE", deck: "your pitch deck", question: "your question" };
const DOING: Record<string, string> = { goal: "The agent is trying term changes and checking each result" };

/** One calm line while AI reads, and a way out once the wait gets long. */
export function ReadingLine({ reading, group, reload }: { reading: Reading; group: "terms" | "deck" | "plan"; reload: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const skip = async () => {
    setBusy(true); setError(null);
    try { await api.readWithoutAi(group); await reload(); } catch (e) { setError(asApiError(e)); } finally { setBusy(false); }
  };
  return (
    <div className="reading">
      {/* the seconds are hidden from screen readers: announcing each one would be noise */}
      <p className="loading"><span className="spinner" aria-hidden /><span role="status">{DOING[reading.what[0]] ?? `AI is reading ${reading.what.map((w) => WHAT[w] ?? w).join(" and ")}`}.</span> <span className="muted" aria-hidden>{reading.elapsed_seconds} s</span></p>
      {reading.can_skip && <><p className="muted">You can keep waiting, up to {reading.limit_seconds} seconds in all. {DOING[reading.what[0]] ? "Without AI, we try a fixed list of changes instead." : "Without AI, we match text patterns, and you still check the values against the quotes."}</p>
        <Button variant="secondary" loading={busy} onClick={skip}>Don't wait, go on without AI</Button></>}
      {error && <Failure error={error} />}
    </div>
  );
}

export function Failure({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  return <ErrorBanner message={error.message} nextStep={error.next_step} action={onRetry ? "Try again" : undefined} onAction={onRetry} />;
}

// set by go(): the next heading to appear takes focus, so keyboard and screen-reader users land on the new page
export const focusNext = { current: false };

export function PageHead({ title, lede }: { title: ReactNode; lede?: ReactNode }) {
  const h = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!focusNext.current) return;
    focusNext.current = false;
    h.current?.focus({ preventScroll: true });
    scrollTo(0, 0);
  }, []);
  return <header className="page-head"><h1 ref={h} tabIndex={-1}>{title}</h1>{lede && <p className="lede">{lede}</p>}</header>;
}

/** Term value in the founder's words: 0.12 -> "12%", 1 -> "1x", true -> "Yes". */
export function fmtTerm(t: Pick<TermCard, "key" | "input" | "options">, v: TermValue): string {
  if (v === null || v === undefined || v === "") return "Not found";
  if (t.input === "money") return formatEur(Number(v));
  if (t.input === "pct") return `${+(Number(v) * 100).toFixed(2)}%`;
  if (t.input === "mult") return `${v}x`;
  if (t.input === "bool") return v ? "Yes" : "No";
  if (t.input === "choice") return t.options?.find((o) => o.value === v)?.label ?? String(v);
  return t.key === "founder_vesting_months" ? `${v} months` : String(v);
}
