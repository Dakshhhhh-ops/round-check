import { MotionConfig } from "framer-motion";
import type { ReactNode } from "react";

import type { Mode } from "../api";

const MODE = { no_llm: "No-LLM mode", hosted: "Free hosted models", local: "Local Ollama" } as const;

export function AppShell({ mode, actions, children }: { mode: Mode | null; actions?: ReactNode; children: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user">
      <header className="shell-header">
        <div className="shell-bar">
          <a href="#/" className="brand" style={{ color: "inherit", textDecoration: "none" }}><span className="brand-mark" aria-hidden />Round Check</a>
          <div className="shell-meta">
            <span className="disclaimer">Not legal or financial advice</span>
            {mode && <span className={`badge badge-${mode}`}>{MODE[mode]}</span>}
            {actions}
          </div>
        </div>
      </header>
      <main className="shell-main" id="main">{children}</main>
    </MotionConfig>
  );
}
