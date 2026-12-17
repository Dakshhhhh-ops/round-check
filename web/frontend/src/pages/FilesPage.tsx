import { useState } from "react";
import { api, type ApiError } from "../api";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { UploadDrop } from "../components/UploadDrop";
import { asApiError } from "../useLoad";
import { Failure, PageHead, type PageProps } from "./common";

type Role = "term" | "safe" | "model" | "deck" | "cap";
const ROLES: { value: Role; label: string }[] = [
  { value: "term", label: "Term sheet (required)" }, { value: "model", label: "Financial model (required)" },
  { value: "cap", label: "Cap table (required)" }, { value: "deck", label: "Pitch deck" }, { value: "safe", label: "Existing SAFE" },
];

// first guess from the file name; the founder can change it
const guessRole = (name: string): Role => {
  const n = name.toLowerCase();
  if (n.endsWith(".csv")) return "cap";
  if (n.endsWith(".xlsx")) return "model";
  if (n.includes("safe")) return "safe";
  if (n.includes("deck") || n.includes("pitch")) return "deck";
  return "term";
};

export function FilesPage({ snap, refresh, go }: PageProps) {
  const [busy, setBusy] = useState<"" | "sample" | "files">("");
  const [error, setError] = useState<ApiError | null>(null);
  const [picked, setPicked] = useState<{ file: File; role: Role }[]>([]);

  const run = async (kind: "sample" | "files", call: () => Promise<unknown>) => {
    setBusy(kind); setError(null);
    try { await call(); await refresh(); go(1); } catch (e) { setError(asApiError(e)); } finally { setBusy(""); }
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
    return (
      <>
        <PageHead title="Your files are read" lede={<>Source: {f.source}. Nothing is kept except what was parsed from these files.</>} />
        <Card title="What was read" scroll>
          <table className="ledger">
            <thead><tr><th scope="col">File</th><th scope="col">Name</th><th scope="col">Read</th></tr></thead>
            <tbody>
              {f.files.term && <tr><td>Term sheet</td><td>{f.files.term}</td><td className="num">{f.term_pages} pages</td></tr>}
              {f.files.safe && <tr><td>Existing SAFE</td><td>{f.files.safe}</td><td className="num">{f.safe_pages} pages</td></tr>}
              {f.files.model && <tr><td>Model</td><td>{f.files.model}</td><td className="num">{f.model_metrics} metrics</td></tr>}
              {f.files.deck && <tr><td>Deck</td><td>{f.files.deck}</td><td className="num">{f.deck_pages} pages</td></tr>}
              {f.files.cap && <tr><td>Cap table</td><td>{f.files.cap}</td><td className="num">{f.cap_holders} holders</td></tr>}
            </tbody>
          </table>
        </Card>
        <div className="row" style={{ marginTop: 16 }}><Button onClick={() => go(1)}>Continue to your guesses</Button></div>
      </>
    );
  }

  return (
    <>
      <PageHead title="Check a funding round before you sign" lede="Round Check reads your term sheet, model and cap table, asks for your gut feeling first, then shows what the round really does to you, with every number traced to a quote or a cell." />
      {error && <div style={{ marginBottom: 16 }}><Failure error={error} /></div>}
      <div className="hero-cta">
        <Button className="btn-hero" loading={busy === "sample"} disabled={!!busy} onClick={() => run("sample", api.sample)}>Try the sample company</Button>
        <p className="muted">Nordlys Robotics SAS, a synthetic seed round: term sheet, existing SAFE, model, deck and cap table. Takes about a minute to walk through.</p>
      </div>
      <Card title="Or upload your own files">
        <UploadDrop onFiles={(fs) => setPicked((x) => [...x, ...fs.map((file) => ({ file, role: guessRole(file.name) }))])} />
        {picked.length > 0 && (
          <ul className="file-list">
            {picked.map((p, i) => (
              <li key={i}>
                <span className="name">{p.file.name}</span>
                <span className="row" style={{ flexWrap: "nowrap" }}>
                  <label className="sr-only" htmlFor={`role-${i}`}>What is {p.file.name}?</label>
                  <select id={`role-${i}`} className="input" style={{ width: "auto", padding: "4px 8px" }} value={p.role}
                    onChange={(e) => setPicked((x) => x.map((y, j) => (j === i ? { ...y, role: e.target.value as Role } : y)))}>
                    {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                  </select>
                  <Button variant="secondary" aria-label={`Remove ${p.file.name}`} onClick={() => setPicked((x) => x.filter((_, j) => j !== i))}>×</Button>
                </span>
              </li>
            ))}
          </ul>
        )}
        <div className="row" style={{ marginTop: 16, justifyContent: "space-between" }}>
          <a href="/api/cap-template.csv" download>Download a cap-table template (CSV)</a>
          <Button variant="secondary" loading={busy === "files"} disabled={!!busy || missing.length > 0 || dupes.length > 0 || !picked.length} onClick={() => run("files", upload)}>Read my files</Button>
        </div>
        {picked.length > 0 && (missing.length > 0 || dupes.length > 0) && (
          <p className="muted" style={{ marginTop: 8 }}>
            {missing.length > 0 && <>Still needed: {missing.map((m) => ROLES.find((r) => r.value === m)!.label.replace(" (required)", "")).join(", ")}. </>}
            {dupes.length > 0 && <>Only one file per kind: {dupes.map((d) => d.label.replace(" (required)", "")).join(", ")}.</>}
          </p>
        )}
        <p className="muted" style={{ marginTop: 12, fontSize: 14 }}>Use labels like "Founder A", not real names. Text PDFs only: scanned PDFs cannot be read.</p>
      </Card>
    </>
  );
}
