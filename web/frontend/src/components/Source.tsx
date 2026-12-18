import { useEffect, useRef, useState } from "react";
import { api, type ApiError, type DocumentPage, type SourceDoc } from "../api";
import { asApiError } from "../useLoad";
import { Dialog } from "./Dialog";

const NAMES: Record<SourceDoc, string> = { term: "term sheet", safe: "existing SAFE", deck: "deck" };

/** [before, quote, after]: line breaks may fall anywhere inside a quote, every other character must match. */
export function splitAtQuote(text: string, quote: string): [string, string, string] | null {
  const words = quote.trim().split(/\s+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const m = words.length ? new RegExp(words.join("\\s+")).exec(text) : null;
  return m && [text.slice(0, m.index), m[0], text.slice(m.index + m[0].length)];
}

function PageText({ doc, page, quote }: { doc: SourceDoc; page: number; quote: string }) {
  const [data, setData] = useState<DocumentPage | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const mark = useRef<HTMLElement>(null);
  useEffect(() => {
    let on = true;
    api.page(doc, page).then((d) => on && setData(d), (e) => on && setError(asApiError(e)));
    return () => { on = false; };
  }, [doc, page]);
  useEffect(() => { mark.current?.scrollIntoView?.({ block: "center" }); }, [data]);
  if (error) return <p role="alert">{error.message} {error.next_step}</p>;
  if (!data) return <p className="muted" role="status">Opening the page…</p>;
  const parts = splitAtQuote(data.text, quote);
  return (
    <>
      <p className="muted">{data.filename}, page {data.page} of {data.pages}. This is the text we read, without the layout.{!parts && " We could not mark the quote on it."}</p>
      <pre className="page-text" tabIndex={0}>{parts ? <>{parts[0]}<mark ref={mark}>{parts[1]}</mark>{parts[2]}</> : data.text}</pre>
    </>
  );
}

/** The page reference under a quote; opens that page with the quote marked. */
export function Source({ doc, page, quote, named = false }: { doc: SourceDoc; page: number; quote: string; named?: boolean }) {
  const [open, setOpen] = useState(false);
  const label = `${NAMES[doc]}, page ${page}`;
  return (
    <>
      <button type="button" className="link source" aria-label={`See this quote in the ${label}`} onClick={() => setOpen(true)}>{named ? label : `page ${page}`}</button>
      <Dialog open={open} title={label[0].toUpperCase() + label.slice(1)} onClose={() => setOpen(false)}><PageText doc={doc} page={page} quote={quote} /></Dialog>
    </>
  );
}
