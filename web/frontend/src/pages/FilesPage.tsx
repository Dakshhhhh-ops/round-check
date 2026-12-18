import { useState } from "react";
import { api, type ApiError, type Snapshot } from "../api";
import { Button } from "../components/Button";
import { Details } from "../components/Details";
import { UploadDrop } from "../components/UploadDrop";
import { DEMO_LENGTH } from "../plain";
import { asApiError } from "../useLoad";
import { Failure, PageHead, type PageProps } from "./common";

type Role = "term" | "safe" | "model" | "deck" | "cap";
const ROLES: { value: Role; label: string }[] = [
  { value: "term", label: "Term sheet" }, { value: "model", label: "Financial model" }, { value: "cap", label: "Cap table" },
  { value: "deck", label: "Pitch deck" }, { value: "safe", label: "Existing SAFE" },
];
const roleLabel = (r: Role) => ROLES.find((x) => x.value === r)!.label;

// first guess from the file name; the founder can change it
const guessRole = (name: string): Role => {
  const n = name.toLowerCase();
  if (n.endsWith(".csv")) return "cap";
  if (n.endsWith(".xlsx")) return "model";
  if (n.includes("safe")) return "safe";
  if (n.includes("deck") || n.includes("pitch")) return "deck";
  return "term";
};

export function FilesPage({ snap, refresh, go, openHelp, onResumed }: PageProps & { openHelp: () => void; onResumed: (s: Snapshot) => void }) {
  const [busy, setBusy] = useState<"" | "sample" | "files" | "resume">("");
  const [error, setError] = useState<ApiError | null>(null);
  const [picked, setPicked] = useState<{ file: File; role: Role }[]>([]);

  const run = async (kind: "sample" | "files", call: () => Promise<unknown>) => {
    setBusy(kind); setError(null);
    try { await call(); await refresh(); go(1); } catch (e) { setError(asApiError(e)); } finally { setBusy(""); }
  };
  const resume = async (file: File) => {
    setBusy("resume"); setError(null);
    try { const s = await api.resume(file); await refresh(); onResumed(s); } catch (e) { setError(asApiError(e)); } finally { setBusy(""); }
  };
  const upload = () => {
    const form = new FormData();
    for (const p of picked) form.append(p.role, p.file);
    return api.files(form);
  };
  const missing = (["term", "model", "cap"] as Role[]).filter((r) => !picked.some((p) => p.role === r));
  const dupes = ROLES.filter((r) => picked.filter((p) => p.role === r.value).length > 1);

  if (snap.files) {
    const f = snap.files;
    const read: Record<Role, string> = { term: `${f.term_pages} pages`, safe: `${f.safe_pages} pages`, model: `${f.model_metrics} figures`, deck: `${f.deck_pages} pages`, cap: `${f.cap_holders} holders` };
    return (
      <>
        <PageHead title="Your files are in" lede={<>We read {f.source === "sample company" ? "the sample company's files" : "your files"} and kept only the text and figures. To use other files, choose Start over in the menu.</>} />
        <dl className="facts">
          {ROLES.filter((r) => f.files[r.value]).map((r) => <div key={r.value}><dt>{r.label}</dt><dd>{f.files[r.value]}</dd><dd className="muted">{read[r.value]}</dd></div>)}
        </dl>
        <Button data-flow="next" onClick={() => go(1)}>Continue</Button>
      </>
    );
  }

  return (
    <>
      <PageHead title="Know what a funding round costs you, before you sign" lede="Round Check reads your term sheet and shows what you give up, what you take home, and which clauses to push back on. Every number comes with its source." />
      {error && <Failure error={error} />}
      <div className="start">
        <Button data-flow="next" className="btn-big" loading={busy === "sample"} disabled={!!busy} onClick={() => run("sample", api.sample)}>Try the sample company</Button>
        <p className="muted">A made-up robotics startup raising €2 million. Nothing to prepare.</p>
        <button type="button" className="link" onClick={openHelp}>Watch how it works ({DEMO_LENGTH})</button>
      </div>
      <Details summary="Or use your own files">
        <p>You need a <strong>term sheet</strong>, a <strong>financial model</strong> and a <strong>cap table</strong> (<a href="/api/cap-template.csv" download>download a template</a>). A pitch deck and an existing SAFE are optional.</p>
        <UploadDrop onFiles={(fs) => setPicked((x) => [...x, ...fs.map((file) => ({ file, role: guessRole(file.name) }))])} />
        {snap.settings.mode === "hosted" && <p>When you press “Read my files”, the text of your term sheet, SAFE and deck goes to a free AI service. To keep it here, turn AI off under Menu, Settings first.</p>}
        {picked.length > 0 && <>
          <ul className="file-list">
            {picked.map((p, i) => (
              <li key={i}>
                <span className="name">{p.file.name}</span>
                <select aria-label={`What is ${p.file.name}?`} value={p.role} onChange={(e) => setPicked((x) => x.map((y, j) => (j === i ? { ...y, role: e.target.value as Role } : y)))}>
                  {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                </select>
                <button type="button" className="link" aria-label={`Remove ${p.file.name}`} onClick={() => setPicked((x) => x.filter((_, j) => j !== i))}>Remove</button>
              </li>
            ))}
          </ul>
          {missing.length > 0 && <p className="muted">Still needed: {missing.map(roleLabel).join(", ").toLowerCase()}.</p>}
          {dupes.length > 0 && <p className="field-error">Only one file of each kind: {dupes.map((d) => d.label).join(", ").toLowerCase()}.</p>}
          <Button loading={busy === "files"} disabled={!!busy || missing.length > 0 || dupes.length > 0} onClick={() => run("files", upload)}>Read my files</Button>
        </>}
        <p className="muted">Use labels like “Founder A” instead of real names. Scanned PDFs and numbers inside images cannot be read.</p>
      </Details>
      <Details summary="Continue from a saved file">
        <div className="field">
          <label htmlFor="saved">The file you got from “Save and finish later”</label>
          <input id="saved" type="file" accept=".json,application/json" disabled={!!busy}
            onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) resume(f); }} />
          {busy === "resume" && <p className="muted" role="status">Opening your saved file…</p>}
        </div>
      </Details>
    </>
  );
}
