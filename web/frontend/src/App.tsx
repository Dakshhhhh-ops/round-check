import { motion } from "framer-motion";
import { useCallback, useEffect, useState } from "react";
import { api, session, type AiCall, type ApiError, type Snapshot } from "./api";
import { AppShell } from "./components/AppShell";
import { Details } from "./components/Details";
import { Dialog } from "./components/Dialog";
import { HowItWorks } from "./components/HowItWorks";
import { Stepper } from "./components/Stepper";
import { FilesPage } from "./pages/FilesPage";
import { GuessesPage } from "./pages/GuessesPage";
import { ReportPage } from "./pages/ReportPage";
import { RevealPage } from "./pages/RevealPage";
import { SettingsForm } from "./pages/SettingsForm";
import { TermsPage } from "./pages/TermsPage";
import { Failure, Loading, focusNext, type PageProps } from "./pages/common";
import { STEPS } from "./plain";
import { asApiError } from "./useLoad";

// shortcut: hash routing (#/step/1..5) to avoid a router dependency; swap for a router if pages need params
const parse = () => Math.min(Math.max(Number(location.hash.match(/^#\/step\/(\d)$/)?.[1] ?? 1), 1), STEPS.length) - 1;
const go = (i: number) => { focusNext.current = true; location.hash = `/step/${i + 1}`; };
// the server counts 7 steps; once the maths has run (4 and up) everything left is on the report
const unlockedOf = (s: Snapshot | null) => Math.min(s?.unlocked_step ?? 0, STEPS.length - 1);

// the sample never changes, so the server keeps the AI's answer for it (never for uploaded files)
const providerName = (p: string) => (p === "cache" ? "saved AI answer for the sample" : p);

// which AI provider failed and what took over: one plain sentence, the rest one click away
const isProviderNote = (n: string) => /^AI reading of /.test(n) || /^Reading the .*; used (the next provider|pattern matching)\.$/.test(n);

async function openSession(onExpired: (e: ApiError) => void): Promise<Snapshot> {
  if (session.get()) {
    try { return await api.snapshot(); } catch (x) {
      const e = asApiError(x);
      if (e.code !== "session_not_found") throw e;
      onExpired(e);
    }
  }
  const s = await api.createSession();
  session.set(s.session_id);
  return s;
}

export function App() {
  const [route, setRoute] = useState(parse);
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [dialog, setDialog] = useState<"" | "help" | "log" | "settings" | "save">("");
  const [expired, setExpired] = useState<ApiError | null>(null); // the earlier session is gone: say so on the first page
  const [calls, setCalls] = useState<AiCall[]>([]);

  useEffect(() => {
    const on = () => setRoute(parse());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);

  const boot = useCallback(async () => {
    setError(null);
    try { setSnap(await openSession(setExpired)); } catch (e) { setError(asApiError(e)); }
  }, []);
  useEffect(() => { boot(); }, [boot]);

  const refresh = useCallback(async () => {
    try { setSnap(await api.snapshot()); } catch (e) { setError(asApiError(e)); }
  }, []);

  const startOver = async () => {
    if (!confirm("Start over? This clears your files, guesses and decisions.")) return;
    try { await api.deleteSession(); } catch { /* already gone is fine */ }
    session.clear(); setExpired(null); setCalls([]); setSnap(null); go(0);
    await boot();
  };

  // never show a step the server has not unlocked
  const unlocked = unlockedOf(snap);
  const step = Math.min(route, unlocked);
  useEffect(() => { if (snap && route > unlocked) go(unlocked); }, [snap, route, unlocked]);

  const props: PageProps | null = snap && { snap, refresh, go };
  const page = props && [
    <FilesPage {...props} onResumed={(s) => go(unlockedOf(s))} openHelp={() => setDialog("help")} />, <GuessesPage {...props} />, <TermsPage {...props} />, <RevealPage {...props} />, <ReportPage {...props} onCalls={setCalls} />,
  ][step];
  const usage = snap?.ai_usage;
  const noAi = !!usage?.calls && usage.providers.join() === "none"; // AI was tried and nothing answered
  const aiNotes = snap?.notices.filter(isProviderNote) ?? [];
  const fellBack = noAi || aiNotes.some((n) => /pattern matching only|switched to pattern/.test(n));
  const warnings = snap?.notices.filter((n) => !isProviderNote(n)) ?? [];

  return (
    <AppShell mode={noAi ? "no_llm" : snap?.settings.mode ?? null} onHelp={() => setDialog("help")} menu={[
      { label: "Settings", onClick: () => setDialog("settings") },
      { label: "AI log", onClick: () => setDialog("log") },
      ...(snap?.files ? [{ label: "Save and finish later", onClick: () => setDialog("save") }, { label: "Start over", onClick: startOver }] : []),
    ]}>
      {error && <Failure error={error} onRetry={boot} />}
      {!snap && !error && <Loading>Opening Round Check…</Loading>}
      {snap && <>
        {snap.files && <Stepper current={step} unlocked={unlocked} onGo={go} />}
        {expired && !snap.files && <p className="note" role="status">{expired.message} {expired.next_step}</p>}
        {warnings.length > 0 && <div className="note" role="status"><ul>{warnings.map((n, i) => <li key={i}>{n}</li>)}</ul></div>}
        {aiNotes.length > 0 && fellBack && <div className="note" role="status">
          <p>{noAi ? "AI did not read your documents" : "AI did not read everything"}, so we matched text patterns instead. The calculations are the same. Compare each value with its quote.</p>
          <Details summary="What happened"><ul>{aiNotes.map((n, i) => <li key={i}>{n}</li>)}</ul></Details>
        </div>}
        <motion.div key={step} className="page" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.25 }}>{page}</motion.div>
        <footer>{snap.disclaimer}</footer>
      </>}

      <Dialog open={dialog === "help"} title="How it works" onClose={() => setDialog("")}>
        <HowItWorks step={step} />
      </Dialog>
      <Dialog open={dialog === "settings" && !!snap} title="Settings" onClose={() => setDialog("")}>{snap && <SettingsForm settings={snap.settings} onSaved={refresh} />}</Dialog>
      <Dialog open={dialog === "save"} title="Save and finish later" onClose={() => setDialog("")}>
        <p>The file contains the text of your documents, so keep it private.</p>
        <p>To go on later, open Round Check and choose “Continue from a saved file” on the first page.</p>
        <a className="btn btn-primary" href={api.saveUrl()} download>Download my saved file</a>
      </Dialog>
      <Dialog open={dialog === "log"} title="AI log" onClose={() => setDialog("")}>
        {aiNotes.length > 0 && <ul>{aiNotes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
        {!usage?.calls ? <p>No AI was used in this session. Values were found by matching text patterns, and every number was calculated by code.</p> : <>
          <p>{usage.calls} calls, {usage.tokens.toLocaleString("en-US")} tokens, cost €{usage.cost_eur}. Providers: {usage.providers.map(providerName).join(", ")}.</p>
          {calls.length === 0 && <p className="muted">The list of calls appears after you open your report.</p>}
          <ul>{calls.map((c, i) => <li key={i}><strong>{c.purpose}</strong>: {providerName(c.provider)}, {c.model}, {(c.prompt_tokens + c.completion_tokens).toLocaleString("en-US")} tokens, {c.ok ? "answered" : `failed${c.error ? ` (${c.error})` : ""}`}</li>)}</ul></>}
      </Dialog>
    </AppShell>
  );
}
