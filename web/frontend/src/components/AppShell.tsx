import { MotionConfig } from "framer-motion";
import { useRef, type ReactNode } from "react";
import type { Mode } from "../api";
import { Button } from "./Button";

const MODE = { no_llm: "Reading without AI", hosted: "Reading with free AI models", local: "Reading with AI on this machine" } as const;

type Props = { mode: Mode | null; onHelp: () => void; menu: { label: string; onClick: () => void }[]; children: ReactNode };

export function AppShell({ mode, onHelp, menu, children }: Props) {
  const pop = useRef<HTMLDivElement>(null);
  return (
    <MotionConfig reducedMotion="user">
      <header className="shell">
        <a href="#/step/1" className="brand">Round Check</a>
        <p className="quiet-line">{mode && <>{MODE[mode]} · </>}Not legal or financial advice</p>
        <nav aria-label="Help and menu">
          <Button variant="quiet" onClick={onHelp}>How it works</Button>
          <Button variant="quiet" popoverTarget="menu">Menu</Button>
        </nav>
        <div id="menu" ref={pop} popover="auto" className="menu">
          {menu.map((m) => <button key={m.label} type="button" onClick={() => { pop.current?.hidePopover(); m.onClick(); }}>{m.label}</button>)}
        </div>
      </header>
      <main>{children}</main>
    </MotionConfig>
  );
}
