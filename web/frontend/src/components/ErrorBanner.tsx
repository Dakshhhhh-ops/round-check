import { Button } from "./Button";

/** One plain sentence about what went wrong, one about what to do next. */
export function ErrorBanner({ message, nextStep, action, onAction }: { message: string; nextStep: string; action?: string; onAction?: () => void }) {
  return (
    <div className="error-banner" role="alert">
      <span className="icon" aria-hidden>!</span>
      <div><p><strong>{message}</strong></p><p className="muted">{nextStep}</p></div>
      {action && onAction && <Button variant="secondary" onClick={onAction}>{action}</Button>}
    </div>
  );
}
