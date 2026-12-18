import type { ReactNode } from "react";

/** The second and last level of the app: nothing inside may open further. */
export function Details({ summary, children, className = "" }: { summary: ReactNode; children: ReactNode; className?: string }) {
  return <details className={`details ${className}`}><summary>{summary}</summary><div className="details-body">{children}</div></details>;
}

/** Wide tables scroll inside themselves, never the page. */
export function TableScroll({ label, children }: { label: string; children: ReactNode }) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label={label}>{children}</div>;
}
