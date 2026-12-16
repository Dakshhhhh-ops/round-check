import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { T } from "../theme";
import { ramp } from "../lib/anim";

/** Labelled placeholder where a real product capture goes (shots.json id). Never a mockup: it says what is missing.
 *  When the capture exists, the scene's type becomes "screen" with src captures/<id>.mp4 and events. */
export const Pending: React.FC<{ shot: string; what: string; provenance?: string; dur: number }> = ({ shot, what, provenance, dur }) => {
  const f = useCurrentFrame();
  const sweep = (f / Math.max(1, dur)) * 100;
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
      <div style={{ width: 1500, height: 820, borderRadius: 22, border: `3px dashed ${T.muted}`, background: `${T.surface}cc`,
        display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 24, overflow: "hidden", position: "relative",
        boxShadow: "0 30px 80px rgba(31,41,51,.18)" }}>
        <div style={{ position: "absolute", inset: 0, background: `linear-gradient(100deg, transparent ${sweep - 10}%, ${T.accent}14 ${sweep}%, transparent ${sweep + 10}%)` }} />
        <div style={{ fontFamily: T.monoFont, fontSize: 30, color: T.accent, letterSpacing: 3 }}>PRODUCT CAPTURE PENDING · {shot}</div>
        <div style={{ fontFamily: T.font, fontSize: 46, fontWeight: 600, color: T.fg, maxWidth: 1250, textAlign: "center", opacity: ramp(f, 4, 10) }}>{what}</div>
        {provenance && <div style={{ fontFamily: T.monoFont, fontSize: 26, color: T.muted }}>{provenance}</div>}
      </div>
    </AbsoluteFill>
  );
};
