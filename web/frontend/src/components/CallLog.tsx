import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef } from "react";
import type { AiCall, Snapshot } from "../api";
import { Button } from "./Button";

type Props = { open: boolean; usage: Snapshot["ai_usage"] | null; calls: AiCall[] | null; onClose: () => void };

/** Side drawer: which provider answered each step. Escape or the scrim closes it. */
export function CallLog({ open, usage, calls, onClose }: Props) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && <>
        <motion.div className="drawer-scrim" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
        <motion.aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="calllog-title"
          initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}>
          <div className="drawer-head">
            <h2 id="calllog-title" style={{ fontSize: 20 }}>AI call log</h2>
            <Button ref={closeRef} variant="secondary" onClick={onClose}>Close</Button>
          </div>
          <div className="drawer-body">
            {usage && <p className="muted" style={{ padding: "12px 0" }}>
              <span className="num">{usage.calls}</span> calls · <span className="num">{usage.tokens.toLocaleString("en-US")}</span> tokens · providers: {usage.providers.join(", ")} · cost <span className="num">€{usage.cost_eur}</span>
            </p>}
            {usage?.calls === 0 && <p>No AI calls were made in this session: every value was read by pattern matching and every number came from code.</p>}
            {usage && usage.calls > 0 && !calls && <p className="muted">The call-by-call list appears once the report step is open.</p>}
            {calls?.map((c, i) => (
              <div key={i} className="call">
                <strong>{c.purpose}</strong>
                <span className="num muted">{(c.prompt_tokens + c.completion_tokens).toLocaleString("en-US")} tok</span>
                <span className="who">{c.provider} · {c.model}</span>
                <span className={c.ok ? "delta-good" : "delta-bad"}>{c.ok ? "answered" : "failed, fell back"}</span>
              </div>
            ))}
          </div>
        </motion.aside>
      </>}
    </AnimatePresence>
  );
}
