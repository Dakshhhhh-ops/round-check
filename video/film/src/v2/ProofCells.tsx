import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, pct } from "./look";
import { kt } from "./timing";
import { Sheet, ramp } from "./global";
import { said } from "./Pipeline3D";

/** B13 proof sheet (after the Ulysses unit chart): one ink cell per term in the answer key on documents the rules never saw.
 *  Row 1 regex only (steel), row 2 free model + quote checks (green). Counts from facts.json (eval result files).
 *  Each row ticks cell by cell and lands on the spoken count; on "misses" the missed cells are marked amber, one by one. */
type Row = { label: string; sub: string; sets: string[]; word?: string; tone: string };
const COLS = 24, CELL = 31, GAP = 8;

const Cell: React.FC<{ on: number; hit: boolean; miss: number; c: string }> = ({ on, hit, miss, c }) => (
  <svg width={CELL} height={CELL} style={{ overflow: "visible" }}>
    <rect x={1} y={1} width={CELL - 2} height={CELL - 2} fill={hit && on > 0 ? `${c}14` : miss > 0 ? `${L.amber}16` : L.sheet}
      stroke={miss > 0 ? L.amber : hit && on > 0 ? c : L.hairline} strokeWidth={miss > 0 || (hit && on > 0) ? 2 : 1.5} />
    {hit && <path d="M 8 18 L 14 24 L 26 10" fill="none" stroke={c} strokeWidth={3} strokeLinecap="round" strokeLinejoin="round"
      pathLength={1} strokeDasharray={1} strokeDashoffset={1 - on} />}
    {!hit && <path d="M 9 17 L 25 17" stroke={L.amber} strokeWidth={3} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - miss} />}
  </svg>
);

export const ProofCells: React.FC<{ dur: number; rows: Row[]; footnote: string }> = ({ dur, rows, footnote }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const checkAt = said("B13", "misses", kt("B13", "B13", "misses", 11.5)) * fps;   // "It still misses about one in 7, so compare the quotes"
  const noteK = ramp(f, checkAt + 0.6 * fps, 9);
  return (
    <AbsoluteFill style={{ scale: `${1 + 0.02 * (f / dur)}`, transformOrigin: "50% 40%" }}>
      <div style={{ position: "absolute", left: 96, top: 60, opacity: ramp(f, 0, 9), translate: `0 ${(1 - ramp(f, 0, 9)) * 12}px` }}>
        <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 30, letterSpacing: 5, color: L.steel }}>HELD-OUT DOCUMENTS · NO RULE WAS FITTED TO THEM</div>
        <div style={{ fontFamily: L.serif, fontWeight: 600, fontSize: 72, color: L.ink, lineHeight: 1.05 }}>Terms found correctly</div>
      </div>
      {/* the limit, in amber: the founder still compares */}
      <div style={{ position: "absolute", right: 110, top: 112, opacity: noteK, translate: `0 ${(1 - noteK) * 12}px`, textAlign: "right" }}>
        <div style={{ fontFamily: L.serif, fontStyle: "italic", fontWeight: 500, fontSize: 56, color: L.amber }}>so compare the quotes</div>
        <svg width={520} height={14} style={{ display: "block", marginLeft: "auto" }}>
          <path d="M 4 8 C 140 2, 360 13, 516 5" fill="none" stroke={L.amber} strokeWidth={3} strokeLinecap="round" pathLength={1} strokeDasharray={1}
            strokeDashoffset={1 - ramp(f, checkAt + 0.8 * fps, 0.6 * fps)} />
        </svg>
      </div>

      <Sheet x={96} y={262} w={1728} h={500} k={ramp(f, 3, 12)}>
        <div style={{ padding: "40px 44px", display: "flex", flexDirection: "column", gap: 44 }}>
          {rows.map((r, ri) => {
            const c = ri === 0 ? L.steel : L.green;
            const sets = r.sets.map((s) => F[s]);
            const correct = sets.reduce((a, s) => a + s.terms_correct, 0), gold = sets.reduce((a, s) => a + s.terms_gold, 0);
            // the fill lands on the spoken count ("25", "33"); fallback = old timing
            const end = kt("B13", "B13", String(correct), kt("B13", "B13", r.word, 1 + ri * 3.6) + 1.6) * fps;
            const start = end - 1.5 * fps;
            const fillK = ramp(f, start, 1.5 * fps, (x) => x);
            const cells: boolean[] = [];
            sets.forEach((s) => { for (let i = 0; i < s.terms_gold; i++) cells.push(i < s.terms_correct); });
            const misses = cells.map((h, i) => (h ? -1 : cells.slice(0, i).filter((x) => !x).length));
            const nMiss = cells.filter((x) => !x).length;
            const enter = Math.min(start - 10, (0.5 + ri * 0.4) * fps);
            const landed = ramp(f, end, 9);
            return (
              <div key={ri} style={{ display: "flex", alignItems: "center", gap: 44, opacity: ramp(f, enter, 9), translate: `0 ${(1 - ramp(f, enter, 9)) * 12}px` }}>
                <div style={{ width: 330, borderLeft: `6px solid ${c}`, paddingLeft: 20 }}>
                  <div style={{ fontFamily: L.font, fontWeight: 600, fontSize: 46, lineHeight: 1.05, color: ri === 0 ? L.ink : c }}>{r.label}</div>
                  <div style={{ fontFamily: L.mono, fontSize: 26, color: L.steel, marginTop: 6 }}>{r.sub}</div>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: `repeat(${COLS}, ${CELL}px)`, gap: GAP }}>
                  {cells.map((hit, i) => {
                    const on = ramp(f, start + (i / cells.length) * 1.5 * fps, 5, (x) => x);
                    const miss = hit ? 0 : ramp(f, checkAt + ri * 0.5 * fps + (misses[i] / Math.max(1, nMiss)) * 1.6 * fps, 6, (x) => x);
                    return <Cell key={i} on={on} hit={hit} miss={miss} c={c} />;
                  })}
                </div>
                <div style={{ flex: 1, textAlign: "right", opacity: ramp(f, start, 8) }}>
                  <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 26, letterSpacing: 3, color: L.steel }}>TERMS RIGHT</div>
                  <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 112, lineHeight: 1, color: c, letterSpacing: -3, whiteSpace: "nowrap" }}>
                    {Math.round(correct * fillK)}<span style={{ fontSize: 60, color: L.steel }}>/{gold}</span></div>
                  <div style={{ fontFamily: L.mono, fontSize: 28, color: L.steel, opacity: landed }}>
                    {sets.map((s, i) => <span key={i}>{`set ${r.sets[i].match(/\d/)?.[0]}: ${pct(s.terms_recall)}`}</span>)}</div>
                </div>
              </div>
            );
          })}
        </div>
      </Sheet>

      <div style={{ position: "absolute", left: 96, right: 96, top: 812, fontFamily: L.mono, fontSize: 26, lineHeight: 1.4, color: L.steel, opacity: ramp(f, 3 * fps, 9) }}>
        {footnote}
        <div style={{ marginTop: 14, fontFamily: L.serif, fontWeight: 600, fontSize: 44, color: L.ink, opacity: ramp(f, said("B13", "Time", 15) * fps, 9) }}>
          Time saved: not measured with founders yet (n=0)</div>
      </div>
    </AbsoluteFill>
  );
};
