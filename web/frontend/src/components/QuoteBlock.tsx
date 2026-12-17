import { Button } from "./Button";

type Props = { quote: string; value?: string; page: number | null; file: string; confirmed?: boolean; onConfirm?: () => void; onEdit?: () => void };

/** Verbatim source text with the extracted value highlighted where it appears. */
export function QuoteBlock({ quote, value, page, file, confirmed = false, onConfirm, onEdit }: Props) {
  const at = value ? quote.indexOf(value) : -1;
  return (
    <div className="quote" data-confirmed={confirmed}>
      <blockquote>
        “{at < 0 ? quote : <>{quote.slice(0, at)}<mark>{value}</mark>{quote.slice(at + value!.length)}</>}”
      </blockquote>
      <div className="quote-meta">
        <span className="num muted" style={{ fontSize: 13 }}>{file}{page ? ` · page ${page}` : ""}</span>
        <div className="quote-actions">
          {confirmed ? <span className="delta-good">✓ Confirmed</span> : onConfirm && <>
            {onEdit && <Button variant="secondary" onClick={onEdit}>Edit value</Button>}
            <Button onClick={onConfirm}>Confirm</Button>
          </>}
        </div>
      </div>
    </div>
  );
}
