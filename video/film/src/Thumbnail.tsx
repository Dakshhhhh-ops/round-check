import React from "react";
import { AbsoluteFill } from "remotion";
import { F, GUESS, L, eurM } from "./v2/look";

/** YouTube/Devpost thumbnail in the v2 dark look: the film's one hook (her guess vs the maths at the exit) + the name.
 *  Numbers come from facts.json / shots.json via look.ts, never typed. Readable at 320 px wide. */
const glow = (c: string, r = 40) => `0 0 ${r}px ${c}99, 0 0 ${r * 2.5}px ${c}44`;

export const Thumbnail: React.FC = () => (
  <AbsoluteFill style={{ background: `radial-gradient(70% 80% at 50% 45%, #121826 0%, ${L.bg} 75%)`, fontFamily: L.font,
    padding: "56px 72px", justifyContent: "space-between" }}>
    <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 52, letterSpacing: 2, color: L.steel }}>
      SOLD FOR <span style={{ color: L.ink }}>{eurM(F.sample.exit)}</span>. YOU GET?
    </div>
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: 28 }}>
        <span style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 44, color: L.amber, letterSpacing: 3, width: 150 }}>GUESS</span>
        <span style={{ fontWeight: 900, fontSize: 130, lineHeight: 1, letterSpacing: -4, color: L.amber, opacity: 0.8,
          textDecoration: `line-through ${L.red} 10px` }}>{eurM(GUESS.payout_20m)}</span>
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 28 }}>
        <span style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 44, color: L.green, letterSpacing: 3, width: 150 }}>REAL</span>
        <span style={{ fontWeight: 900, fontSize: 230, lineHeight: 0.95, letterSpacing: -8, color: L.green, textShadow: glow(L.green) }}>
          {eurM(F.sample.payout_20m)}</span>
      </div>
    </div>
    <div style={{ fontWeight: 900, fontSize: 88, letterSpacing: -2, lineHeight: 1, color: L.ink, alignSelf: "flex-end" }}>
      ROUND <span style={{ color: L.green, textShadow: glow(L.green, 24) }}>CHECK</span>
    </div>
  </AbsoluteFill>
);
