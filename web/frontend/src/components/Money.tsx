const full = new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const compact = new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR", notation: "compact", maximumFractionDigits: 2 });

export const formatEur = (v: number, short = false) => (short ? compact : full).format(v);

/** Any currency the model states; a plain number when it states none. */
export const formatMoney = (v: number, currency: string) =>
  new Intl.NumberFormat("en-IE", { maximumFractionDigits: 0, ...(currency !== "unknown" && { style: "currency", currency, currencyDisplay: "narrowSymbol" }) }).format(v);

/** EUR amount in tabular mono numerals. `short` gives €6.68M; the full figure stays in the title tooltip. */
export function Money({ value, short = false, className = "" }: { value: number; short?: boolean; className?: string }) {
  return <span className={`num ${className}`} title={short ? formatEur(value) : undefined}>{formatEur(value, short)}</span>;
}
