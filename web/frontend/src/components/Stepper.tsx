import { motion } from "framer-motion";

export const STEPS = ["Files", "Your guesses", "Confirm terms", "Reveal", "Conflicts", "Clauses", "Report"] as const;

/** Steps before `current` are done, after `unlocked` are locked. */
export function Stepper({ current, unlocked, onGo }: { current: number; unlocked: number; onGo: (i: number) => void }) {
  return (
    <nav className="stepper" aria-label="Progress">
      <div className="stepper-head">
        <h2 style={{ fontSize: 18 }}>{STEPS[current]}</h2>
        <span className="eyebrow">Step {current + 1} of {STEPS.length}</span>
      </div>
      <ol>
        {STEPS.map((name, i) => {
          const state = i === current ? "current" : i < current ? "done" : i <= unlocked ? "open" : "locked";
          return (
            <li key={name}>
              <button className="step" data-state={state} disabled={state === "locked"} onClick={() => onGo(i)}
                aria-current={state === "current" ? "step" : undefined} aria-label={`Step ${i + 1}: ${name}${state === "done" ? " (done)" : state === "locked" ? " (locked)" : ""}`}>
                <span className="step-bar">
                  <motion.span initial={false} animate={{ scaleX: state === "done" ? 1 : state === "current" ? 0.5 : 0 }} transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }} />
                </span>
                <span className="step-label"><span className="num">{state === "done" ? "✓" : String(i + 1).padStart(2, "0")}</span><span className="name">{name}</span></span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
