import { Button } from "./Button";

/** One plain sentence about what went wrong, one about what to do next. */
export function ErrorBanner({ message, nextStep, action, onAction }: { message: string; nextStep: string; action?: string; onAction?: () => void }) {
  return (
    <div className="error-banner" role="alert">
      <p><strong>{message}</strong> {nextStep}</p>
      {action && onAction && <Button variant="secondary" onClick={onAction}>{action}</Button>}
    </div>
  );
}
