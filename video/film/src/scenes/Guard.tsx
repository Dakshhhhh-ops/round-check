import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { T } from "../theme";
import { envelope, pop, ramp } from "../lib/anim";
import { Screen } from "./Screen";

export type GuardProps = {
  /** captures/injection_take.mp4 once recorded (capture.py --take injection); absent = labelled placeholder */
  src?: string; events?: string; trimBefore?: number; playbackRate?: number;
  title: string;
  removed: string;      // the sentence the reader cut, exactly as the app quotes it
  page?: number;
  liq: string;          // the founder's own entry on the liquidation preference card
  provenance: string;
  removedAt?: number; liqAt?: number;
};

/** S10, the injection guard. The real take in the Screen window (camera from injection_take.camera.json), with the cut
 *  sentence lifted out in brick (= dropped / refused) and the founder's own value in amber (= her choice). Until the take
 *  exists, the same window geometry holds a dashed "capture pending" frame, so the layout and overlays don't move. */
export const Guard: React.FC<GuardProps & { dur: number }> = ({ src, events, trimBefore, playbackRate, title, removed, page = 1,
  liq, provenance, removedAt = 1.6, liqAt = 8.5, dur }) => {
  const f = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const ra = Math.round(removedAt * fps), la = Math.round(liqAt * fps);
  const cardIn = pop(f, fps, ra), cardOut = 1 - ramp(f, la - 6, 10);
  const chip = pop(f, fps, la);

  // same window geometry as Screen with a title, so the placeholder and the real take line up
  const top = 150, chromeH = 44, k = Math.min(0.86, (H - top - 60 - chromeH) / H);
  const vw = W * k, vh = H * k, winX = (W - vw) / 2, winY = top + (H - top - vh - chromeH) / 2;

  return (
    <AbsoluteFill>
      {src ? (
        <Screen src={src} events={events} trimBefore={trimBefore} playbackRate={playbackRate} title={title} dur={dur} />
      ) : (
        <>
          <div style={{ position: "absolute", left: T.safeX, top: 56, fontFamily: T.font, fontWeight: 600, fontSize: T.h3,
            color: T.fg, letterSpacing: -1, opacity: ramp(f, 0, 18) }}>{title}</div>
          <div style={{ position: "absolute", left: winX, top: winY, width: vw, height: vh + chromeH, borderRadius: 18,
            border: `3px dashed ${T.muted}`, background: `${T.surface}cc`, display: "flex", flexDirection: "column",
            alignItems: "center", justifyContent: "center", gap: 22, opacity: ramp(f, 0, 18) }}>
            <div style={{ fontFamily: T.monoFont, fontSize: T.label, color: T.accent, letterSpacing: 3 }}>
              PRODUCT CAPTURE PENDING · S10 · injection take
            </div>
            <div style={{ fontFamily: T.font, fontSize: 40, fontWeight: 600, color: T.fg, maxWidth: 1150, textAlign: "center" }}>
              Confirm terms: the guard's warning, the liquidation preference card "not found", she types {liq} and ticks it
            </div>
            <div style={{ fontFamily: T.monoFont, fontSize: 24, color: T.muted }}>python video/capture.py --take injection</div>
          </div>
        </>
      )}

      {/* the cut sentence, quoted from the document (mono), brick = removed */}
      <div style={{ position: "absolute", left: W / 2, top: H - 250, translate: "-50% 0", width: 1380, opacity: Math.min(cardIn, cardOut),
        scale: `${0.94 + 0.06 * cardIn}`, background: T.bg, borderRadius: 16, padding: "22px 30px",
        borderLeft: `8px solid ${T.bad}`, boxShadow: "0 24px 60px rgba(31,41,51,.22)" }}>
        <div style={{ fontFamily: T.monoFont, fontSize: 22, color: T.bad, letterSpacing: 2, marginBottom: 10 }}>
          REMOVED BEFORE READING · PAGE {page} · FOUNDER WARNED
        </div>
        <div style={{ fontFamily: T.monoFont, fontSize: 30, lineHeight: 1.35, color: T.bad }}>“{removed}”</div>
      </div>

      {/* her own value, amber */}
      {f >= la && (
        <div style={{ position: "absolute", left: W / 2, top: H - 190, translate: "-50% 0", scale: `${0.7 + 0.3 * chip}`,
          opacity: envelope(f, la, Math.round(dur) - 2, 8, 8), background: T.accent2, color: T.bg, fontFamily: T.font,
          fontWeight: 650, fontSize: T.small, padding: "14px 28px", borderRadius: 999, whiteSpace: "nowrap",
          boxShadow: "0 10px 30px rgba(0,0,0,.25)" }}>
          Liquidation preference: not found → she types {liq} and ticks it
        </div>
      )}

      <div style={{ position: "absolute", right: T.safeX, top: 78, fontFamily: T.monoFont, fontSize: 22, color: T.muted,
        opacity: ramp(f, 6, 18) }}>{provenance}</div>
    </AbsoluteFill>
  );
};
