import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, pct } from "./look";
import { kt } from "./timing";
import { ramp } from "./global";

/** B13 proof: one cell per gold term on the unseen documents (held-out sets 2 + 3). Found terms glow, misses stay dim.
 *  Row 1 regex only, row 2 free model + quote checks. Counts from facts.json (eval result files). */
type Row = { label: string; sub: string; sets: string[]; word?: string; tone: string };
const COLS = 23;

export const ProofCells: React.FC<{ dur: number; rows: Row[]; footnote: string }> = ({ dur, rows, footnote }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tilt = 20 - 12 * (f / dur);
  return (
    <AbsoluteFill style={{ padding: "64px 96px", perspective: 2000 }}>
      <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 34, letterSpacing: 5, color: L.steel, opacity: ramp(f, 0, 10) }}>DOCUMENTS THE RULES NEVER SAW</div>
      <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 88, color: L.ink, letterSpacing: -2, lineHeight: 1.05, opacity: ramp(f, 4, 12) }}>
        Terms found correctly</div>
      <div style={{ transform: `rotateX(${tilt}deg) rotateY(${-6 + 8 * (f / dur)}deg)`, transformOrigin: "50% 0%", marginTop: 34, display: "flex", flexDirection: "column", gap: 44 }}>
        {rows.map((r, ri) => {
          const sets = r.sets.map((s) => F[s]);
          const correct = sets.reduce((a, s) => a + s.terms_correct, 0), gold = sets.reduce((a, s) => a + s.terms_gold, 0);
          const start = kt("B13", "B13", r.word, 1 + ri * 3.6) * fps;
          const fillK = ramp(f, start, 1.6 * fps);
          // cells: per set, the found ones first (counts only; which term is which is in the result file)
          const cells: boolean[] = [];
          sets.forEach((s) => { for (let i = 0; i < s.terms_gold; i++) cells.push(i < s.terms_correct); });
          return (
            <div key={ri} style={{ display: "flex", alignItems: "center", gap: 40, opacity: ramp(f, start - 8, 10) }}>
              <div style={{ width: 320 }}>
                <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 50, color: r.tone, lineHeight: 1.05 }}>{r.label}</div>
                <div style={{ fontFamily: L.mono, fontSize: 32, color: L.steel }}>{r.sub}</div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: `repeat(${COLS}, 36px)`, gap: 7 }}>
                {cells.map((hit, i) => {
                  const on = fillK * cells.length > i;
                  return <div key={i} style={{ height: 36, borderRadius: 7,
                    background: on && hit ? r.tone : "rgba(255,255,255,.04)", border: `1.5px solid ${on ? (hit ? r.tone : L.steel + "55") : "#1c2533"}`,
                    boxShadow: on && hit ? `0 0 18px ${r.tone}aa` : undefined, opacity: on ? 1 : 0.5 }} />;
                })}
              </div>
              <div style={{ textAlign: "right", minWidth: 330 }}>
                <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 120, lineHeight: 0.95, color: r.tone, textShadow: `0 0 40px ${r.tone}77` }}>
                  {Math.round(correct * fillK)}<span style={{ fontSize: 56, color: L.steel }}> / {gold}</span></div>
                <div style={{ fontFamily: L.mono, fontSize: 32, color: L.ink, opacity: ramp(f, start + 1.6 * fps, 10) }}>
                  {sets.map((s, i) => <div key={i}>{`set ${r.sets[i].match(/\d/)?.[0]}: ${pct(s.terms_recall)}`}</div>)}</div>
              </div>
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", left: 96, right: 96, bottom: 190, fontFamily: L.mono, fontSize: 32, color: L.steel, opacity: ramp(f, 3 * fps, 12) }}>{footnote}</div>
    </AbsoluteFill>
  );
};
