import type { ReactNode } from "react";

export function Card({ title, aside, children, scroll = false }: { title?: string; aside?: ReactNode; children: ReactNode; scroll?: boolean }) {
  return (
    <section className="card">
      {title && <header className="card-head"><h2>{title}</h2>{aside}</header>}
      {scroll ? <div className="card-scroll" tabIndex={0} role="region" aria-label={title}>{children}</div> : children}
    </section>
  );
}
