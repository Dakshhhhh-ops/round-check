import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, eurM } from "./look";
import { kt } from "./timing";
import { Tag, ramp } from "./global";

/** B04: the real case. Sale price counts up and slams in, the preference stack pours into the bar, "Common: $0" lands in red.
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
  const t = f / fps;
  const sheen = ((f - b) / (1.3 * fps)) % 1;                        // light sweep along the bar, repeating once it is full
  const redFlash = f >= c ? Math.max(0, 1 - (f - c) / 14) : 0;
  return (
    <AbsoluteFill style={{ perspective: 1800, overflow: "hidden" }}>
      {/* warm pools: gold over the sale, red rising once common gets nothing */}
      <AbsoluteFill style={{ mixBlendMode: "screen", background: `radial-gradient(40% 35% at ${28 + Math.sin(t) * 4}% 28%, ${L.gold}38, transparent 70%),
        radial-gradient(55% 40% at 50% 92%, ${L.red}${Math.round(20 + 70 * k3).toString(16).padStart(2, "0")}, transparent 72%)` }} />
      <AbsoluteFill style={{ background: L.red, opacity: redFlash * 0.28, mixBlendMode: "screen" }} />
      {/* light streaks */}
      {Array.from({ length: 12 }, (_, i) => (
        <div key={i} style={{ position: "absolute", top: -200, bottom: -200, width: 2 + (i % 3) * 3, left: `${4 + i * 8.3}%`, opacity: 0.22,
          background: `linear-gradient(transparent, ${[L.amber, L.violet, L.gold][i % 3]}, transparent)`, translate: `0 ${((f * (3 + i)) % 400) - 200}px` }} />
      ))}
      <AbsoluteFill style={{ padding: "100px 130px", transform: `rotateY(${rot}deg) scale(${1 + 0.07 * (f / dur)})`, transformOrigin: "50% 50%" }}>
        <Tag text="real case · Trados · source: CRV, liquidation preference" tone={L.gold} k={ramp(f, 0, 10)} style={{ fontSize: 34, boxShadow: `0 0 30px ${L.gold}33` }} />
        {!tr ? <div style={{ fontFamily: L.mono, fontSize: 48, color: L.red, marginTop: 80 }}>facts.json has no "trados" yet (run video/facts.py)</div> : <>
          <div style={{ marginTop: 30, opacity: k1, scale: `${1.25 - 0.25 * k1}`, transformOrigin: "left center", filter: `blur(${(1 - k1) * 10}px)`,
            fontFamily: L.font, fontWeight: 900, fontSize: 230, lineHeight: 0.92, letterSpacing: -8, whiteSpace: "nowrap" }}>
            <span style={{ backgroundImage: `linear-gradient(180deg, #FFF3C4, ${L.gold} 45%, ${L.amber})`, WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent",
              filter: `drop-shadow(0 0 ${30 + 10 * Math.sin(t * 3)}px ${L.amber}aa)` }}>{usd(Math.round((tr.sale_usd * ramp(f, a, 0.7 * fps)) / 1e6) * 1e6)}</span>
            <span style={{ color: L.ink, fontSize: 150, textShadow: `0 0 40px ${L.violet}` }}> sale</span></div>
          {/* the preference stack against the sale price */}
          <div style={{ marginTop: 40, height: 130, width: 1600, borderRadius: 18, border: `2px solid ${L.gold}66`, background: "rgba(255,255,255,.04)", position: "relative", overflow: "hidden",
            boxShadow: `0 0 ${50 * kb}px ${L.amber}55, inset 0 0 40px rgba(0,0,0,.5)` }}>
            <div style={{ position: "absolute", inset: 0, width: `${pref * 100 * kb}%`, overflow: "hidden",
              background: `linear-gradient(180deg, #FFD36B, ${L.amber} 55%, #C9740A)`, boxShadow: `0 0 60px ${L.amber}` }}>
              {/* moving stripes = money flowing to the preferred holders */}
              <div style={{ position: "absolute", inset: 0, opacity: 0.25, backgroundImage: "repeating-linear-gradient(115deg, rgba(255,255,255,.9) 0 18px, transparent 18px 56px)",
                backgroundPosition: `${f * 6}px 0` }} />
              <div style={{ position: "absolute", top: 0, bottom: 0, width: 260, left: `${(sheen < 0 ? -1 : sheen) * 120 - 20}%`, opacity: f > b ? 0.8 : 0,
                background: "linear-gradient(90deg, transparent, rgba(255,255,255,.85), transparent)", filter: "blur(6px)" }} />
            </div>
            {/* the sliver that is left over, pulsing red */}
            <div style={{ position: "absolute", top: 0, bottom: 0, left: `${pref * 100}%`, right: 0, opacity: ramp(f, b + 1.4 * fps, 10) * (0.5 + 0.5 * Math.sin(t * 7)),
              background: `linear-gradient(90deg, ${L.red}cc, ${L.red}44)`, boxShadow: `0 0 40px ${L.red}` }} />
            <div style={{ position: "absolute", left: 34, top: 30, fontFamily: L.mono, fontWeight: 700, fontSize: 56, color: "#1a1204", opacity: ramp(f, b + 10, 10) }}>
              preference stack {usd(tr.preference_usd * kb)}</div>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", width: 1600, marginTop: 16, fontFamily: L.mono, fontWeight: 700, fontSize: 38, opacity: ramp(f, b + 0.6 * fps, 12) }}>
            <span style={{ color: L.amber, textShadow: `0 0 18px ${L.amber}88` }}>investors are paid first</span>
            <span style={{ color: "#FF8A8A", textShadow: `0 0 18px ${L.red}88` }}>what is left for common →</span></div>
          <div style={{ marginTop: 34, opacity: k3, scale: `${1.5 - 0.5 * k3}`, translate: `${shake}px 0`, transformOrigin: "left center",
            fontFamily: L.font, fontWeight: 900, fontSize: 210, lineHeight: 0.95, letterSpacing: -6, whiteSpace: "nowrap" }}>
            <span style={{ backgroundImage: `linear-gradient(180deg, #FFB3B3, ${L.red} 50%, #B3122A)`, WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent",
              filter: `drop-shadow(0 0 ${36 + 14 * Math.sin(t * 5)}px ${L.red})` }}>Common: {usd(tr.common_usd)}</span></div>
        </>}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
