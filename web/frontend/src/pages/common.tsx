import type { ReactNode } from "react";
import type { ApiError, Snapshot, TermCard, TermValue } from "../api";
import { ErrorBanner } from "../components/ErrorBanner";
import { formatEur } from "../components/Money";

export type PageProps = { snap: Snapshot; refresh: () => Promise<void>; go: (step: number) => void };

export function Loading({ children }: { children: ReactNode }) {
  return <div className="loading" role="status"><span className="spinner" aria-hidden />{children}</div>;
}

export function Failure({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  return <ErrorBanner message={error.message} nextStep={error.next_step} action={onRetry ? "Try again" : undefined} onAction={onRetry} />;
}

export function PageHead({ title, lede }: { title: string; lede: ReactNode }) {
  return <><h1 className="page-title">{title}</h1><p className="page-lede">{lede}</p></>;
}

/** Term value in the founder's words: 0.12 -> "12%", 1 -> "1x", true -> "Yes". */
export function fmtTerm(t: Pick<TermCard, "input" | "options">, v: TermValue): string {
  if (v === null || v === undefined || v === "") return "not set";
  if (t.input === "money") return formatEur(Number(v));
  if (t.input === "pct") return `${+(Number(v) * 100).toFixed(2)}%`;
  if (t.input === "mult") return `${v}x`;
  if (t.input === "bool") return v ? "Yes" : "No";
  if (t.input === "choice") return t.options?.find((o) => o.value === v)?.label ?? String(v);
  return String(v);
}

/** The part of the quote the value came from, for highlighting: "EUR 2,000,000" for 2000000. */
export function quoteMatch(quote: string, v: TermValue): string | undefined {
  if (typeof v !== "number") return undefined;
  const pct = v < 1 ? [`${+(v * 100).toFixed(2)}%`, `${+(v * 100).toFixed(2)} %`, `${+(v * 100).toFixed(2)} per cent`] : [];
  return [...pct, v.toLocaleString("en-US"), v.toLocaleString("de-DE"), `${v}x`, String(v)].find((c) => quote.includes(c));
}
