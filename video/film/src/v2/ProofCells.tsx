import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, pct } from "./look";
import { kt } from "./timing";
import { ramp } from "./global";

/** B13 proof: one cell per gold term on the unseen documents (held-out sets 2 + 3). Found terms light up one by one, misses stay dark.
 *  Row 1 regex only, row 2 free model + quote checks. Counts from facts.json (eval result files).
 *  Each row's fill ends on the spoken count; then a scan walks every cell ("she checks every term") and misses blink amber. */
type Row = { label: string; sub: string; sets: string[]; word?: string; tone: string };
const COLS = 23, CELL = 36, GAP = 7;

export const ProofCells: React.FC<{ dur: number; rows: Row[]; footnote: string }> = ({ dur, rows, footnote }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const tilt = 16 - 12 * (f / dur);
  const checkAt = kt("B13", "B13", "misses", 11.5) * fps;            // "It still misses about one in 4, so she checks every term"
  return (
    <AbsoluteFill style={{ padding: "60px 96px", perspective: 2000, overflow: "hidden" }}>
      {/* moving light: a cyan beam sweeping across, green pool under the model row */}
      <AbsoluteFill style={{ mixBlendMode: "screen", background: `radial-gradient(50% 30% at ${50 + Math.sin(t * 0.7) * 10}% 62%, ${L.green}30, transparent 70%),
        radial-gradient(40% 30% at 20% 30%, ${L.amber}22, transparent 70%)` }} />
      <div style={{ position: "absolute", top: -300, bottom: -300, width: 380, left: `${((t * 0.22) % 1.4) * 100 - 20}%`, rotate: "18deg", opacity: 0.16, mixBlendMode: "screen",
        background: `linear-gradient(90deg, transparent, ${L.cyan}, transparent)`, filter: "blur(20px)" }} />
      <div style={{ scale: `${1 + 0.05 * (f / dur)}`, transformOrigin: "50% 40%" }}>
        <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 36, letterSpacing: 6, color: L.cyan, textShadow: `0 0 20px ${L.cyan}88`, opacity: ramp(f, 0, 10) }}>
          DOCUMENTS THE RULES NEVER SAW</div>
        <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 96, letterSpacing: -2, lineHeight: 1.08, opacity: ramp(f, 4, 12), display: "inline-block",
          backgroundImage: `linear-gradient(90deg, ${L.ink} 0%, ${L.ink} 45%, ${L.green} 100%)`, WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent",
          filter: `drop-shadow(0 0 24px ${L.violet}aa)` }}>Terms found correctly</div>
        <div style={{ transform: `rotateX(${tilt}deg) rotateY(${-5 + 7 * (f / dur)}deg)`, transformOrigin: "50% 0%", marginTop: 30, display: "flex", flexDirection: "column", gap: 30 }}>
          {rows.map((r, ri) => {
            const sets = r.sets.map((s) => F[s]);
            const correct = sets.reduce((a, s) => a + s.terms_correct, 0), gold = sets.reduce((a, s) => a + s.terms_gold, 0);
            // the fill lands on the spoken count ("25", "33"); fallback = old timing
            const end = kt("B13", "B13", String(correct), kt("B13", "B13", r.word, 1 + ri * 3.6) + 1.6) * fps;
            const start = end - 1.5 * fps;
            const fillK = ramp(f, start, 1.5 * fps, (x) => x);
            const tone = r.tone, warm = tone.toLowerCase() === L.steel.toLowerCase();   // regex-only row: steel cells with an amber edge
            const glow = warm ? L.amber : tone;
            const cells: boolean[] = [];
            sets.forEach((s) => { for (let i = 0; i < s.terms_gold; i++) cells.push(i < s.terms_correct); });
            const scan = (f - checkAt - ri * 6) / (2.6 * fps) * cells.length;          // cell index the check cursor is on
            const landed = ramp(f, end, 10);
            const enter = Math.min(start - 10, (0.5 + ri * 0.4) * fps);              // the empty answer key builds in early, cell by cell
            return (
              <div key={ri} style={{ display: "flex", alignItems: "center", gap: 36, padding: "22px 30px", borderRadius: 26, opacity: ramp(f, enter, 10),
                translate: `${(1 - ramp(f, enter, 14)) * -60}px 0`,
                background: `linear-gradient(100deg, ${glow}1f, rgba(10,12,28,.55) 55%, ${glow}14)`, border: `2px solid ${glow}${landed ? "88" : "44"}`,
                boxShadow: `0 0 ${20 + 40 * landed}px ${glow}${warm ? "33" : "55"}, inset 0 0 40px ${glow}14` }}>
                <div style={{ width: 280 }}>
                  <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 52, color: warm ? L.ink : tone, lineHeight: 1.05, textShadow: `0 0 24px ${glow}88` }}>{r.label}</div>
                  <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 28, color: glow, marginTop: 6, whiteSpace: "nowrap" }}>{r.sub}</div>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: `repeat(${COLS}, ${CELL}px)`, gap: GAP }}>
                  {cells.map((hit, i) => {
                    const on = fillK * cells.length > i;
                    const age = on ? f - (start + (i / cells.length) * 1.5 * fps) : -1;   // frames since this cell lit
                    const pop = on && hit ? Math.max(0, 1 - age / 8) : 0;
                    const near = Math.abs(scan - i) < 1.5 && scan < cells.length + 2;
                    const missBlink = !hit && on && scan > i ? 0.55 + 0.45 * Math.sin(f * 0.35 + i) : 0;
                    return <div key={i} style={{ height: CELL, borderRadius: 9, scale: `${(1 + pop * 0.35 + (near ? 0.18 : 0)) * ramp(f, enter + i * 0.6, 8)}`,
                      background: on && hit ? (warm ? `linear-gradient(160deg, #DCE6F0, ${tone})` : `linear-gradient(160deg, #B8FFD6, ${tone})`) : missBlink ? `${L.amber}33` : "rgba(255,255,255,.05)",
                      border: `2px solid ${near ? "#fff" : missBlink ? L.amber : on ? (hit ? glow : L.steel + "66") : "#26304a"}`,
                      boxShadow: near ? `0 0 24px #fff, 0 0 40px ${L.cyan}` : on && hit ? `0 0 ${14 + pop * 30}px ${glow}${pop ? "ff" : "99"}` : missBlink ? `0 0 18px ${L.amber}aa` : undefined,
                      opacity: on ? 1 : 0.6 }} />;
                  })}
                </div>
                <div style={{ textAlign: "right", minWidth: 300, opacity: ramp(f, start, 8) }}>
                  <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 132, lineHeight: 0.95, color: warm ? L.ink : tone,
                    textShadow: `0 0 ${30 + 30 * (1 - landed + Math.sin(t * 3) * 0.3)}px ${glow}`, scale: `${1 + 0.12 * Math.max(0, 1 - Math.abs(f - end) / 8)}` }}>
                    {Math.round(correct * fillK)}<span style={{ fontSize: 60, color: L.steel }}> / {gold}</span></div>
                  <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 34, color: glow, opacity: ramp(f, end, 10) }}>
                    {sets.map((s, i) => <div key={i}>{`set ${r.sets[i].match(/\d/)?.[0]}: ${pct(s.terms_recall)}`}</div>)}</div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
      <div style={{ position: "absolute", right: 96, top: 92, opacity: ramp(f, checkAt, 10), scale: `${1.3 - 0.3 * ramp(f, checkAt, 12)}`, transformOrigin: "right center",
        padding: "14px 28px", borderRadius: 999, border: `2px solid ${L.amber}`, background: `${L.amber}1c`, boxShadow: `0 0 ${30 + 14 * Math.sin(t * 4)}px ${L.amber}88`,
        fontFamily: L.font, fontWeight: 900, fontSize: 48, color: L.amber, textShadow: `0 0 24px ${L.amber}aa` }}>she checks every term</div>
      <div style={{ position: "absolute", left: 96, right: 96, bottom: 168, display: "flex", gap: 16, alignItems: "flex-start", padding: "14px 24px", borderRadius: 16,
        background: "rgba(6,8,20,.72)", border: `1.5px solid ${L.cyan}44`, fontFamily: L.mono, fontWeight: 500, fontSize: 28, lineHeight: 1.35, color: "#D6E2EE", opacity: ramp(f, 3 * fps, 12) }}>
        <span style={{ flex: "none", width: 12, height: 12, marginTop: 12, borderRadius: 6, background: L.cyan, boxShadow: `0 0 12px ${L.cyan}` }} />{footnote}
      </div>
    </AbsoluteFill>
  );
};
