import type { ComponentProps } from "react";

type Props = ComponentProps<"button"> & { variant?: "primary" | "secondary" | "danger"; loading?: boolean };

export function Button({ variant = "primary", loading = false, disabled, children, className = "", ...rest }: Props) {
  return (
    <button type="button" {...rest} className={`btn btn-${variant} ${className}`} disabled={disabled || loading} aria-busy={loading || undefined}>
      {loading && <span className="spinner" aria-hidden />}
      {children}
    </button>
  );
}
