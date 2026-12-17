const full = new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const compact = new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR", notation: "compact", maximumFractionDigits: 2 });

export const formatEur = (v: number, short = false) => (short ? compact : full).format(v);

/** EUR amount in tabular mono numerals. `short` gives €6.68M; the full figure stays in the title tooltip. */
export function Money({ value, short = false, className = "" }: { value: number; short?: boolean; className?: string }) {
  return <span className={`num ${className}`} title={short ? formatEur(value) : undefined}>{formatEur(value, short)}</span>;
}
