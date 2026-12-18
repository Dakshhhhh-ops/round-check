import { useEffect, useRef, type ReactNode } from "react";
import type { ApiError, Snapshot, TermCard, TermValue } from "../api";
import { ErrorBanner } from "../components/ErrorBanner";
import { formatEur } from "../components/Money";

export type PageProps = { snap: Snapshot; refresh: () => Promise<void>; go: (step: number) => void };

export function Loading({ children }: { children: ReactNode }) {
  return <p className="loading" role="status"><span className="spinner" aria-hidden />{children}</p>;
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
