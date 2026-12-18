import React from "react";
import { AbsoluteFill } from "remotion";
import { F, L, eur } from "./v2/look";

/** YouTube/Devpost thumbnail in the app's own plain warm look: the report headline, big. The number comes from facts.json. */
export const Thumbnail: React.FC = () => (
  <AbsoluteFill style={{ background: L.sheet, fontFamily: L.serif, padding: "64px 76px", justifyContent: "space-between" }}>
    <div style={{ fontWeight: 600, fontSize: 60, color: L.ink }}>Round Check</div>
    <div style={{ fontWeight: 600, color: L.ink, lineHeight: 1.04, letterSpacing: -3 }}>
      <div style={{ fontSize: 104 }}>Unusual clauses cost you</div>
      <div style={{ fontSize: 232, color: L.navy, letterSpacing: -8 }}>{eur(F.whatif_cost)}</div>
    </div>
    <div style={{ fontSize: 52, color: L.steel }}>Check the round <span style={{ color: L.navy }}>before</span> you sign.</div>
  </AbsoluteFill>
);
