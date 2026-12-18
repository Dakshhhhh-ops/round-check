import { STEPS } from "../plain";

export function Stepper({ current, unlocked, onGo }: { current: number; unlocked: number; onGo: (i: number) => void }) {
  return (
    <nav className="stepper" aria-label={`Step ${current + 1} of ${STEPS.length}`}>
      <ol>
        {STEPS.map((name, i) => (
          <li key={name}>
            <button data-done={i < unlocked && i !== current} disabled={i > unlocked} aria-current={i === current ? "step" : undefined} onClick={() => onGo(i)}>{name}</button>
          </li>
        ))}
      </ol>
      <span className="stepper-small" aria-hidden>Step {current + 1} of {STEPS.length}: {STEPS[current]}</span>
    </nav>
  );
}
