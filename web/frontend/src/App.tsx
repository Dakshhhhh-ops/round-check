import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useState } from "react";
import { api, session, type AiCall, type ApiError, type Snapshot } from "./api";
import { AppShell } from "./components/AppShell";
import { Button } from "./components/Button";
import { CallLog } from "./components/CallLog";
import { STEPS, Stepper } from "./components/Stepper";
import { Gallery } from "./Gallery";
import { ClausesPage } from "./pages/ClausesPage";
import { ConflictsPage } from "./pages/ConflictsPage";
import { FilesPage } from "./pages/FilesPage";
import { GuessesPage } from "./pages/GuessesPage";
import { ReportPage } from "./pages/ReportPage";
import { RevealPage } from "./pages/RevealPage";
import { SettingsDrawer } from "./pages/SettingsDrawer";
import { TermsPage } from "./pages/TermsPage";
import { Failure, Loading, type PageProps } from "./pages/common";
import { asApiError } from "./useLoad";

// shortcut: hash routing (#/step/1..7, #/gallery) to avoid a router dependency; swap for a router if pages need params
const parse = () => {
  const h = location.hash.replace(/^#\/?/, "");
  if (h === "gallery") return "gallery" as const;
  const n = Number(h.match(/^step\/(\d)$/)?.[1] ?? 1);
  return Math.min(Math.max(n, 1), STEPS.length) - 1;
};
const go = (i: number) => { location.hash = `/step/${i + 1}`; };

async function openSession(): Promise<Snapshot> {
  if (session.get()) {
    try { return await api.snapshot(); } catch (e) { if (asApiError(e).code !== "session_not_found") throw e; }
  }
  const s = await api.createSession();
  session.set(s.session_id);
  return s;
}

export function App() {
  const [route, setRoute] = useState(parse);
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [drawer, setDrawer] = useState<"" | "log" | "settings">("");
  const [calls, setCalls] = useState<AiCall[] | null>(null);
  const [restarting, setRestarting] = useState(false);

  useEffect(() => {
    const on = () => setRoute(parse());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);

  const boot = useCallback(async () => {
    setError(null);
    try { setSnap(await openSession()); } catch (e) { setError(asApiError(e)); }
  }, []);
  useEffect(() => { boot(); }, [boot]);

  const refresh = useCallback(async () => {
    try { setSnap(await api.snapshot()); } catch (e) { setError(asApiError(e)); }
  }, []);
  const close = useCallback(() => setDrawer(""), []);

  const startOver = async () => {
    if (!confirm("Start over? Your files, guesses and decisions in this session are dropped.")) return;
    setRestarting(true);
    try { await api.deleteSession(); } catch { /* already gone is fine */ }
    session.clear(); setCalls(null); setSnap(null);
    await boot(); setRestarting(false); go(0);
  };

  // never show a step the server has not unlocked
  const step = route === "gallery" ? 0 : Math.min(route, snap?.unlocked_step ?? 0);
  useEffect(() => { if (snap && route !== "gallery" && route > snap.unlocked_step) go(snap.unlocked_step); }, [snap, route]);

  const props: PageProps | null = snap && { snap, refresh, go };
  const page = props && [
    <FilesPage {...props} />, <GuessesPage {...props} />, <TermsPage {...props} />, <RevealPage {...props} />,
    <ConflictsPage {...props} />, <ClausesPage {...props} />, <ReportPage {...props} onCalls={setCalls} />,
  ][step];

  const actions = <>
    <Button variant="secondary" onClick={() => setDrawer("log")}>AI log</Button>
    <Button variant="secondary" disabled={!snap} onClick={() => setDrawer("settings")}>Settings</Button>
    {snap?.files && <Button variant="danger" loading={restarting} onClick={startOver}>Start over</Button>}
  </>;

  return (
    <AppShell mode={snap?.settings.mode ?? null} actions={actions}>
      {route === "gallery" ? <Gallery /> : <>
        {error && <div style={{ marginBottom: 16 }}><Failure error={error} onRetry={boot} /></div>}
        {!snap && !error && <Loading>Opening your session…</Loading>}
        {snap && <>
          <Stepper current={step} unlocked={snap.unlocked_step} onGo={go} />
          {snap.blocked_reason && snap.unlocked_step === step && step < 6 && <p className="blocked" role="status">Next: {snap.blocked_reason}</p>}
          {snap.notices.length > 0 && (
            <details className="notices" open={snap.notices.length <= 2}>
              <summary>{snap.notices.length} notice{snap.notices.length > 1 ? "s" : ""} for this session</summary>
              <ul className="plain">{snap.notices.map((n, i) => <li key={i}>{n}</li>)}</ul>
            </details>
          )}
          <AnimatePresence mode="wait">
            <motion.div key={step} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25 }}>
              {page}
            </motion.div>
          </AnimatePresence>
          <p className="footer-disclaimer">{snap.disclaimer}</p>
        </>}
      </>}
      <CallLog open={drawer === "log"} usage={snap?.ai_usage ?? null} calls={calls} onClose={close} />
      {snap && <SettingsDrawer open={drawer === "settings"} settings={snap.settings} onClose={close} onSaved={refresh} />}
    </AppShell>
  );
}
