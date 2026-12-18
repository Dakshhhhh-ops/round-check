import { useState } from "react";
import { api, type ApiError, type Mode, type Settings, type SettingsUpdate } from "../api";
import { Button } from "../components/Button";
import { asApiError } from "../useLoad";
import { Failure } from "./common";

const PROVIDERS = [["groq", "Groq"], ["gemini", "Gemini"], ["openrouter", "OpenRouter"]] as const;

export function SettingsForm({ settings, onSaved }: { settings: Settings; onSaved: () => Promise<void> }) {
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const hostedOk = settings.hosted_providers.length > 0 || settings.ollama_available;
  const modes: { value: Mode; label: string; hint: string; ok: boolean }[] = [
    { value: "no_llm", label: "Without AI", hint: "Finds values by matching text patterns on this server. No text goes to an AI model.", ok: true },
    { value: "hosted", label: "Free AI models", hint: hostedOk ? `Better with unusual wording. The text goes to ${settings.hosted_providers.join(", ") || "the local model"}.` : "Add a free key below first.", ok: hostedOk },
    { value: "local", label: "AI on this machine (Ollama)", hint: settings.ollama_available ? "Slower. Nothing leaves this machine." : "Ollama is not running on the server.", ok: settings.ollama_available },
  ];
  const save = async (u: SettingsUpdate) => {
    setBusy(true); setError(null);
    try { await api.settings(u); setKeys({}); await onSaved(); } catch (e) { setError(asApiError(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <p>The numbers always come from code. AI can only help to read the documents.</p>
      <fieldset><legend>How should we read your documents?</legend>
        {modes.map((m) => (
          <label key={m.value} className="radio" data-disabled={!m.ok}>
            <input type="radio" name="mode" checked={settings.mode === m.value} disabled={!m.ok || busy} onChange={() => save({ mode: m.value })} />
            <span>{m.label}<small className="muted">{m.hint}</small></span>
          </label>
        ))}
      </fieldset>
      <p className="muted small">{settings.reading_mode}</p>
      {error && <Failure error={error} />}
      <form className="form" onSubmit={(e) => { e.preventDefault(); save({ keys: Object.fromEntries(Object.entries(keys).filter(([, v]) => v.trim())) }); }}>
        <h3>Free AI keys</h3>
        <p className="muted small">Used for this session only and never stored.</p>
        {PROVIDERS.map(([key, label]) => (
          <div className="field" key={key}>
            <label htmlFor={`key-${key}`}>{label}{settings.keys_present[key] && <span className="done"> ✓ set</span>}</label>
            <input id={`key-${key}`} type="password" autoComplete="off" value={keys[key] ?? ""} placeholder={settings.keys_present[key] ? "Leave empty to keep it" : ""} onChange={(e) => setKeys((x) => ({ ...x, [key]: e.target.value }))} />
          </div>
        ))}
        <div><Button type="submit" variant="secondary" loading={busy} disabled={!Object.values(keys).some((v) => v.trim())}>Save keys</Button></div>
      </form>
    </>
  );
}
