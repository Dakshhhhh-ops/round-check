import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { api, type ApiError, type Mode, type Settings, type SettingsUpdate } from "../api";
import { Button } from "../components/Button";
import { asApiError } from "../useLoad";
import { Failure } from "./common";

const PROVIDERS = [["groq", "Groq"], ["gemini", "Gemini"], ["openrouter", "OpenRouter"]] as const;

type Props = { open: boolean; settings: Settings; onClose: () => void; onSaved: () => Promise<void> };

export function SettingsDrawer({ open, settings, onClose, onSaved }: Props) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open, onClose]);

  const hostedOk = settings.hosted_providers.length > 0 || settings.ollama_available;
  const modes: { value: Mode; label: string; hint: string; ok: boolean }[] = [
    { value: "no_llm", label: "No-LLM mode", hint: "Pattern matching on this server. No text goes to an AI model.", ok: true },
    { value: "hosted", label: "Free hosted models", hint: hostedOk ? `Groq, Gemini or OpenRouter free models, then local Ollama. Keys: ${settings.hosted_providers.join(", ") || "none"}.` : "Add a free API key below first.", ok: hostedOk },
    { value: "local", label: "Local Ollama", hint: settings.ollama_available ? "Nothing leaves this machine." : "Ollama is not running on the server.", ok: settings.ollama_available },
  ];

  const save = async (u: SettingsUpdate) => {
    setBusy(true); setError(null);
    try { await api.settings(u); setKeys({}); await onSaved(); } catch (e) { setError(asApiError(e)); } finally { setBusy(false); }
  };

  return (
    <AnimatePresence>
      {open && <>
        <motion.div className="drawer-scrim" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
        <motion.aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="settings-title"
          initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}>
          <div className="drawer-head">
            <h2 id="settings-title" style={{ fontSize: 20 }}>How documents are read</h2>
            <Button ref={closeRef} variant="secondary" onClick={onClose}>Close</Button>
          </div>
          <div className="drawer-body stack" style={{ paddingTop: 16 }}>
            <fieldset className="field">
              <legend>Reading mode</legend>
              <div className="choices">
                {modes.map((m) => (
                  <label key={m.value} className="choice" data-disabled={!m.ok}>
                    <input type="radio" name="mode" checked={settings.mode === m.value} disabled={!m.ok || busy} onChange={() => save({ mode: m.value })} />
                    <span><strong>{m.label}</strong><br /><span className="muted" style={{ fontSize: 14 }}>{m.hint}</span></span>
                  </label>
                ))}
              </div>
            </fieldset>
            <p className="muted" style={{ fontSize: 14 }}>{settings.reading_mode}</p>
            <p style={{ fontSize: 14 }}>In every mode, numbers come from code, never from an AI model.</p>
            {error && <Failure error={error} />}
            <form className="stack" onSubmit={(e) => { e.preventDefault(); save({ keys }); }}>
              <span className="eyebrow">Free API keys (this session only, never stored)</span>
              {PROVIDERS.map(([k, label]) => (
                <div className="field" key={k}>
                  <label htmlFor={`key-${k}`}>{label} {settings.keys_present[k] && <span className="delta-good">· key set</span>}</label>
                  <input id={`key-${k}`} className="input" type="password" autoComplete="off" value={keys[k] ?? ""}
                    placeholder={settings.keys_present[k] ? "Leave empty to keep the current key" : "Paste a free key"} onChange={(e) => setKeys((x) => ({ ...x, [k]: e.target.value }))} />
                </div>
              ))}
              <div><Button type="submit" variant="secondary" loading={busy} disabled={!Object.values(keys).some(Boolean)}>Save keys</Button></div>
            </form>
          </div>
        </motion.aside>
      </>}
    </AnimatePresence>
  );
}
