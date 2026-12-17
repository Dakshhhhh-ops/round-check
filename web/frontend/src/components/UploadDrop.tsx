import { useId, useState, type DragEvent } from "react";

const ACCEPT = [".pdf", ".docx", ".xlsx", ".csv"];
const MAX = 20 * 1024 * 1024;

/** Drag-and-drop or picker. Rejects wrong types and files over 20 MB before anything is sent. */
export function UploadDrop({ onFiles }: { onFiles: (files: File[]) => void }) {
  const id = useId();
  const [over, setOver] = useState(false);
  const [error, setError] = useState("");

  const take = (list: FileList | null) => {
    const files = Array.from(list ?? []);
    const bad = files.find((f) => !ACCEPT.some((x) => f.name.toLowerCase().endsWith(x)));
    const big = files.find((f) => f.size > MAX);
    if (bad) return setError(`${bad.name} is not a PDF, DOCX, XLSX or CSV file.`);
    if (big) return setError(`${big.name} is over the 20 MB limit. Export a smaller copy and try again.`);
    setError("");
    if (files.length) onFiles(files);
  };
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files); };

  return (
    <div className="stack" style={{ gap: 8 }}>
      <label htmlFor={id} className="drop" data-over={over}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
        <span style={{ fontSize: 18, fontWeight: 600 }}>Drop your term sheet, deck, model and cap table</span>
        <span className="muted">or <u>choose files</u> · PDF, DOCX, XLSX, CSV · up to 20 MB each</span>
        <input id={id} type="file" multiple accept={ACCEPT.join(",")} className="sr-only" onChange={(e) => take(e.target.files)} />
      </label>
      {error && <span className="field-error" role="alert">{error}</span>}
    </div>
  );
}
