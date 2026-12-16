import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { T } from "../theme";
import { OUT, envelope, pop, ramp } from "../lib/anim";
import facts from "../../public/facts.json";

/** Proof, bespoke: one test tube per held-out term. The regex row fills first (baseline), then the free model row
 *  (accent). Empty tubes stay on screen, labelled "missed", in the same layout as the hits. All numbers from facts.json. */
type Row = { label: string; correct: number; ours?: boolean };

export const Tubes: React.FC<{ dur: number }> = ({ dur }) => {
  const f = useCurrentFrame();
  const { fps, width: W } = useVideoConfig();
  const hosted = facts.heldout2_hosted;
  const regex = (facts as { heldout2_regex_first?: { terms_correct: number } }).heldout2_regex_first ?? facts.heldout2_regex;
  const gold = hosted.terms_gold;
  const rows: Row[] = [{ label: "Regex only", correct: regex.terms_correct }, { label: "Free model + code checks", correct: hosted.terms_correct, ours: true }];
  const tubeW = 26, gap = 9, x0 = (W - gold * (tubeW + gap)) / 2;
  const rowAt = (i: number) => Math.round(fps * (0.6 + i * 2.4));
  const fillDur = Math.round(fps * 1.6);
  return (
    <AbsoluteFill style={{ padding: `${T.safeY}px ${T.safeX}px`, opacity: 1 - ramp(f, dur - 10, 10) }}>
      <div style={{ fontFamily: T.font, fontWeight: 650, fontSize: T.h2, color: T.fg, letterSpacing: -1.5, opacity: ramp(f, 0, 12) }}>
        Terms found on documents the rules never saw</div>
      <div style={{ fontFamily: T.monoFont, fontSize: 28, color: T.muted, marginTop: 8, opacity: ramp(f, 6, 12) }}>
        {`held-out set 2 · ${gold} terms stated in ${hosted.file.includes("heldout2") ? "6 term documents" : "the set"} · one tube per term`}</div>
      <svg width={W - 2 * T.safeX} height={560} style={{ position: "absolute", left: 0, top: 300 }}>
        {rows.map((r, i) => {
          const y = 40 + i * 250;
          const k = ramp(f, rowAt(i), fillDur, OUT);
          const shown = Math.round(r.correct * k);
          return (
            <g key={r.label} opacity={ramp(f, rowAt(i) - 8, 8)}>
              <text x={x0} y={y - 4} fill={r.ours ? T.accent : T.fg} fontFamily={T.font} fontWeight={650} fontSize={36}>{r.label}</text>
              {Array.from({ length: gold }, (_, j) => {
                const x = x0 + j * (tubeW + gap), ty = y + 20, th = 150;
                const hit = j < r.correct, lvl = hit ? Math.max(0, Math.min(1, k * r.correct - j)) : 0;
                return (
                  <g key={j}>
                    <rect x={x} y={ty + th * (1 - lvl * 0.86)} width={tubeW} height={th * lvl * 0.86} rx={tubeW / 2}
                      fill={r.ours ? T.accent : T.muted} opacity={0.85} />
                    <rect x={x} y={ty} width={tubeW} height={th} rx={tubeW / 2} fill="none" stroke={T.fg} strokeOpacity={hit ? 0.5 : 0.25} strokeWidth={2} />
                  </g>
                );
              })}
              <text x={x0 + gold * (tubeW + gap) + 20} y={y + 110} fill={r.ours ? T.accent : T.fg} fontFamily={T.monoFont} fontSize={56}
                fontWeight={600}>{`${shown}/${gold}`}</text>
              {k >= 1 && <text x={x0 + r.correct * (tubeW + gap)} y={y + 206} fill={T.muted} fontFamily={T.monoFont} fontSize={26}
                opacity={ramp(f, rowAt(i) + fillDur, 10)}>{`← ${gold - r.correct} missed`}</text>}
            </g>
          );
        })}
      </svg>
      {(() => { const at = rowAt(1) + fillDur + 6; return f >= at && (
        <div style={{ position: "absolute", right: T.safeX, top: 200, scale: `${pop(f, fps, at)}`, background: T.accent, color: T.bg,
          fontFamily: T.font, fontWeight: 700, fontSize: 40, padding: "14px 28px", borderRadius: 999, opacity: envelope(f, at, dur) }}>
          {`+${hosted.terms_correct - regex.terms_correct} terms`}</div>); })()}
      {(facts as { injection_line?: string }).injection_line && (
        <div style={{ position: "absolute", left: T.safeX, right: T.safeX, bottom: 180, fontFamily: T.font, fontSize: 30, color: T.fg,
          opacity: ramp(f, rowAt(1) + fillDur + 30, 12) }}>{(facts as { injection_line?: string }).injection_line}</div>)}
      <div style={{ position: "absolute", left: T.safeX, bottom: 120, fontFamily: T.monoFont, fontSize: 26, color: T.muted, opacity: ramp(f, 20, 12) }}>
        {`${hosted.file} (measured ${String(hosted.measured_at).slice(0, 10)}) · regex: eval/results_heldout2_first_run.json · gold written with the documents, before any rule change`}</div>
    </AbsoluteFill>
  );
};
