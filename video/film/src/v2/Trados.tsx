import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, eurM } from "./look";
import { kt } from "./timing";
import { Tag, ramp } from "./global";

/** B04: the real case. Sale price slams in, the preference stack fills the bar, "Common: $0" lands in red.
 *  Figures from facts.json "trados" (facts.py reads them from the README's CRV-sourced paragraph). */
export const Trados: React.FC<{ dur: number }> = ({ dur }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tr = F.trados as undefined | { sale_usd: number; preference_usd: number; common_usd: number };
  const a = 0.2 * fps, b = kt("B04", "B04", "sale", 2.2) * fps, c = kt("B04", "B04", "nothing", 5.0) * fps;
  const k1 = ramp(f, a, 10), kb = ramp(f, b, 1.4 * fps), k3 = ramp(f, c, 8);
  const shake = f > c && f < c + 8 ? Math.sin(f * 9) * 12 * (1 - (f - c) / 8) : 0;
  const rot = -9 + 13 * (f / dur);
  const usd = (v: number) => eurM(v, "$");
  const pref = tr ? tr.preference_usd / tr.sale_usd : 0;
  return (
    <AbsoluteFill style={{ perspective: 1800 }}>
      {/* light streaks */}
      {Array.from({ length: 9 }, (_, i) => (
        <div key={i} style={{ position: "absolute", top: -200, bottom: -200, width: 2 + (i % 3) * 2, left: `${8 + i * 11}%`, opacity: 0.12,
          background: `linear-gradient(transparent, ${i % 2 ? L.amber : L.steel}, transparent)`, translate: `0 ${((f * (3 + i)) % 400) - 200}px` }} />
      ))}
      <AbsoluteFill style={{ padding: "110px 130px", transform: `rotateY(${rot}deg) scale(${1 + 0.06 * (f / dur)})`, transformOrigin: "50% 50%" }}>
        <Tag text="real case · Trados · source: CRV, liquidation preference" tone={L.steel} k={ramp(f, 0, 10)} />
        {!tr ? <div style={{ fontFamily: L.mono, fontSize: 48, color: L.red, marginTop: 80 }}>facts.json has no "trados" yet (run video/facts.py)</div> : <>
          <div style={{ marginTop: 34, opacity: k1, scale: `${1.25 - 0.25 * k1}`, transformOrigin: "left center", filter: `blur(${(1 - k1) * 10}px)`,
            fontFamily: L.font, fontWeight: 900, fontSize: 230, lineHeight: 0.92, letterSpacing: -8, color: L.gold, textShadow: `0 0 70px ${L.amber}66` }}>
            {usd(tr.sale_usd)} <span style={{ color: L.ink, fontSize: 150 }}>sale</span></div>
          {/* the preference stack against the sale price */}
          <div style={{ marginTop: 46, height: 120, width: 1600, borderRadius: 14, border: `2px solid ${L.steel}55`, background: "rgba(255,255,255,.03)", position: "relative", overflow: "hidden" }}>
            <div style={{ position: "absolute", inset: 0, width: `${pref * 100 * kb}%`, background: `linear-gradient(90deg, ${L.amber}aa, ${L.amber})`, boxShadow: `0 0 60px ${L.amber}88` }} />
            <div style={{ position: "absolute", left: 32, top: 26, fontFamily: L.mono, fontWeight: 700, fontSize: 54, color: "#1a1204", opacity: ramp(f, b + 10, 10) }}>
              preference stack {usd(tr.preference_usd * kb)}</div>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", width: 1600, marginTop: 14, fontFamily: L.mono, fontSize: 34, color: L.steel }}>
            <span>investors are paid first</span><span>what is left for common →</span></div>
          <div style={{ marginTop: 40, opacity: k3, scale: `${1.5 - 0.5 * k3}`, translate: `${shake}px 0`, transformOrigin: "left center",
            fontFamily: L.font, fontWeight: 900, fontSize: 200, lineHeight: 0.92, letterSpacing: -6, color: L.red, textShadow: `0 0 70px ${L.red}88` }}>
            Common: {usd(tr.common_usd)}</div>
        </>}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
