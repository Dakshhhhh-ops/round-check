import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { T } from "../theme";
import { OUT, INOUT, envelope, interp, pop, ramp, rand } from "../lib/anim";
import facts from "../../public/facts.json";
import shots from "../../../shots.json";

/** The film's world: the liquidation waterfall as glassware (bespoke, 2.5D layered SVG, every value from the frame).
 *  The exit pours in at the top, the preference basin fills first, the overflow fills the holders' glasses.
 *  Founder A's glass carries an amber line: her locked guess. Numbers come from public/facts.json (video/facts.py)
 *  and the guess from shots.json, never from film.json.
 *  modes: hook (pour starts, guess line draws) · trados (basin takes nearly all, common glass dry) · reveal (level
 *  stops under the line, gap measured, term chip) · twin (two counters re-pour side by side) · close (line meets level). */
export type WaterfallProps = { mode: "hook" | "trados" | "reveal" | "twin" | "close"; gapTerm?: string; dur: number };

const AMBER = "#C98A2B", BRICK = "#9B3B2E";
const S = facts.sample;
const GUESS = (shots as { _guesses: { payout_20m: number } })._guesses.payout_20m;
const eurM = (v: number) => `€${(v / 1e6).toFixed(2).replace(/\.?0+$/, "")}M`;

type GlassProps = { x: number; y: number; w: number; h: number; level: number; label: string; sub?: string;
  guess?: number; guessDraw?: number; guessLabel?: string; ticks?: number; f: number; tint?: string; labelSize?: number };

/** One glass: hairline walls, graduation ticks, liquid with a wobbling meniscus. level and guess are 0..1 of height. */
const Glass: React.FC<GlassProps> = ({ x, y, w, h, level, label, sub, guess, guessDraw = 1, guessLabel, ticks = 10, f, tint, labelSize = 30 }) => {
  const top = y + h * (1 - Math.max(0, Math.min(1, level)));
  const amp = level > 0.01 ? 3.5 : 0;
  const pts = Array.from({ length: 25 }, (_, i) => {
    const px = x + 6 + ((w - 12) * i) / 24;
    return `${px},${top + Math.sin(i * 0.7 + f / 7) * amp * Math.sin(f / 23 + i)}`;
  });
  const liquid = `M${x + 6},${y + h - 6} L${pts.join(" L")} L${x + w - 6},${y + h - 6} Z`;
  const gy = guess !== undefined ? y + h * (1 - guess) : 0;
  return (
    <g>
      <path d={liquid} fill={tint ?? T.accent} opacity={0.78} />
      <path d={`M${pts.join(" L")}`} stroke="#ffffff" strokeWidth={2} fill="none" opacity={level > 0.01 ? 0.7 : 0} />
      {/* glass walls + highlight */}
      <path d={`M${x},${y} L${x},${y + h - 14} Q${x},${y + h} ${x + 14},${y + h} L${x + w - 14},${y + h} Q${x + w},${y + h} ${x + w},${y + h - 14} L${x + w},${y}`}
        stroke={T.fg} strokeOpacity={0.55} strokeWidth={3} fill={`${T.surface}55`} />
      <rect x={x + 10} y={y + 12} width={8} height={h - 40} rx={4} fill="#fff" opacity={0.6} />
      {Array.from({ length: ticks - 1 }, (_, i) => {
        const ty = y + (h * (i + 1)) / ticks;
        return <line key={i} x1={x + w - 4} x2={x + w - (i % 2 ? 16 : 28)} y1={ty} y2={ty} stroke={T.fg} strokeOpacity={0.4} strokeWidth={2} />;
      })}
      {guess !== undefined && (
        <g opacity={guessDraw > 0 ? 1 : 0}>
          <line x1={x - 18} x2={x - 18 + (w + 36) * guessDraw} y1={gy} y2={gy} stroke={AMBER} strokeWidth={5} strokeDasharray="14 8" />
          {guessLabel && <text x={x + w + 30} y={gy + 10} fill={AMBER} fontSize={30} fontFamily={T.monoFont} opacity={ramp(guessDraw * 30, 18, 12)}>{guessLabel}</text>}
        </g>
      )}
      <text x={x + w / 2} y={y + h + 46} textAnchor="middle" fill={T.fg} fontSize={labelSize} fontFamily={T.font} fontWeight={600}>{label}</text>
      {sub && <text x={x + w / 2} y={y + h + 82} textAnchor="middle" fill={T.muted} fontSize={26} fontFamily={T.monoFont}>{sub}</text>}
    </g>
  );
};

/** A pouring stream from (x, y0) to (x, y1), with flow streaks moving down. */
const Stream: React.FC<{ x: number; y0: number; y1: number; width: number; f: number; on: number }> = ({ x, y0, y1, width, f, on }) => {
  if (on <= 0) return null;
  const yEnd = y0 + (y1 - y0) * Math.min(1, on);
  return (
    <g>
      <rect x={x - width / 2} y={y0} width={width} height={Math.max(0, yEnd - y0)} rx={width / 2} fill={T.accent} opacity={0.75} />
      <line x1={x} x2={x} y1={y0} y2={yEnd} stroke="#fff" strokeWidth={width * 0.25} strokeDasharray="26 40" strokeDashoffset={-f * 9} opacity={0.55} />
    </g>
  );
};

/** Moving glass caustics on the bench. */
const Caustics: React.FC<{ f: number; W: number; H: number }> = ({ f, W, H }) => (
  <g opacity={0.35}>
    {Array.from({ length: 9 }, (_, i) => (
      <ellipse key={i} cx={(rand(i) * W + f * (0.6 + rand(i + 9))) % W} cy={H * 0.86 + Math.sin(f / 30 + i) * 14}
        rx={80 + rand(i + 3) * 120} ry={10 + rand(i + 5) * 10} fill={T.accent} opacity={0.18} />
    ))}
  </g>
);

export const Waterfall: React.FC<WaterfallProps> = ({ mode, gapTerm, dur }) => {
  const f = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const t = (s: number) => Math.round(s * fps);
  const benchY = 900;
  const label = (txt: string, x: number, y: number, at: number, color = T.fg, size = 34, mono = false) => (
    <text x={x} y={y + (1 - ramp(f, at, 9)) * 12} fill={color} fontSize={size} fontFamily={mono ? T.monoFont : T.font}
      fontWeight={mono ? 400 : 650} opacity={envelope(f, at, dur, 9, 8)} textAnchor="middle">{txt}</text>
  );

  // camera: slow dolly per mode (scale + translate around a focus point)
  const cam = mode === "hook" ? { s: interp(f, [0, dur], [1.0, 1.15], INOUT), fx: 760, fy: 760 }
    : mode === "trados" ? { s: interp(f, [0, dur], [1.05, 1.0], INOUT), fx: 960, fy: 600 }
    : mode === "reveal" ? { s: interp(f, [0, t(2.5), dur], [1.0, 1.0, 1.32], INOUT), fx: 760, fy: 640 }
    : mode === "close" ? { s: interp(f, [0, dur], [1.25, 1.05], INOUT), fx: 760, fy: 640 }
    : { s: 1, fx: 960, fy: 540 };
  const camStyle: React.CSSProperties = { transform: `scale(${cam.s})`, transformOrigin: `${cam.fx}px ${cam.fy}px` };

  if (mode === "twin") {
    // two counters re-pour side by side: same round maths per scenario, her glass rises by facts' delta
    const sc = facts.whatif[0].scenarios;
    const cap = 10e6;
    return (
      <AbsoluteFill>
        <svg width={W} height={H}>
          <Caustics f={f} W={W} H={H} />
          {sc.slice(0, 2).map((s, i) => {
            const x0 = i === 0 ? 300 : 1100;
            const rise = ramp(f, t(0.6), t(2.2), OUT);
            const lvl = (S.payout_20m + (s.payout_20m - S.payout_20m) * rise) / cap;
            return (
              <g key={i}>
                <Stream x={x0 + 170} y0={330} y1={430} width={22} f={f} on={ramp(f, 0, t(0.5)) * (1 - ramp(f, t(2.8), t(0.4)))} />
                <Glass x={x0 + 70} y={430} w={200} h={420} level={lvl} label="Founder A" sub={`was ${eurM(S.payout_20m)}`}
                  guess={S.payout_20m / cap} guessDraw={1} f={f} labelSize={30} />
                {s.changes.map((c, j) => label(c, x0 + 170, 250 + j * 36 - (s.changes.length - 1) * 18, t(0.3) + j * 3, T.fg, 26, true))}
                {label(`+${eurM(s.delta_20m)} at a €20M exit`, x0 + 170, 390, t(2.6), T.accent, 38)}
              </g>
            );
          })}
          {label("illustration · values from roundcheck maths", W / 2, H - 30, 0, T.muted, 24, true)}
        </svg>
      </AbsoluteFill>
    );
  }

  // one bench: exit pour -> preference basin -> holders' glasses
  const isTrados = mode === "trados";
  const exitV = isTrados ? 60e6 : S.exit;
  const prefV = isTrados ? 57.9e6 : S.investor_20m;
  const founderV = isTrados ? 0 : S.payout_20m;
  const pourOn = ramp(f, t(0.2), t(0.8));
  const fillK = mode === "hook" ? 0.25 * ramp(f, t(1.5), dur - t(1.5), INOUT)
    : mode === "close" ? 1
    : ramp(f, t(mode === "reveal" ? 1.2 : 0.8), t(mode === "reveal" ? 3.2 : 3.6), INOUT);
  const basinLvl = Math.min(1, (prefV / exitV) * 1.05) * Math.min(1, fillK * 1.6);
  const overflowK = Math.max(0, (fillK - 0.55) / 0.45);
  const glassCap = isTrados ? 10e6 : 10e6;
  const founderLvl = (founderV / glassCap) * overflowK;
  const showGuess = mode !== "trados";
  const guessDraw = mode === "hook" ? ramp(f, t(2.6), t(1.0)) : 1;
  const gapAt = t(4.6);
  const others = isTrados ? [] : [{ n: "Founder B", x: 1010 }, { n: "ESOP", x: 1220 }, { n: "Angel 1", x: 1400 }];
  return (
    <AbsoluteFill>
      <div style={{ ...camStyle, position: "absolute", inset: 0 }}>
        <svg width={W} height={H}>
          <defs>
            <linearGradient id="bench" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={T.surface} /><stop offset="1" stopColor={T.bg} />
            </linearGradient>
          </defs>
          <rect x={0} y={benchY} width={W} height={H - benchY} fill="url(#bench)" />
          <Caustics f={f} W={W} H={H} />
          {/* spout + exit pour */}
          <rect x={900} y={40} width={120} height={36} rx={10} fill={T.fg} opacity={0.75} />
          {label(isTrados ? "$60M sale" : `${eurM(exitV)} exit`, 1180, 68, t(0.3), T.fg, 32, true)}
          <Stream x={960} y0={76} y1={250} width={30} f={f} on={pourOn * (mode === "close" ? 0.0 : 1)} />
          {/* preference basin */}
          <Glass x={760} y={250} w={400} h={190} level={basinLvl} label="" f={f} ticks={6} />
          {mode !== "hook" && label(isTrados ? "preference $57.9M" : `Investor 1 first: ${eurM(prefV)}`, 960, 490, t(1.4), T.fg, 30, true)}
          {/* overflow to the rack */}
          <Stream x={1150} y0={300} y1={560} width={14} f={f} on={overflowK > 0 && !isTrados ? 1 : isTrados ? 0.0 : 0} />
          <Stream x={760} y0={300} y1={540} width={isTrados ? 4 : 16} f={f} on={overflowK > 0 ? 1 : 0} />
          <Glass x={660} y={540} w={200} h={330} level={founderLvl} label={isTrados ? "Common holders" : "Founder A"}
            sub={isTrados ? (overflowK > 0.9 ? "$0" : undefined) : undefined}
            guess={showGuess ? (mode === "close" ? founderV : GUESS) / glassCap : undefined} guessDraw={guessDraw}
            guessLabel={mode === "hook" ? "your guess?" : mode === "close" ? "next time: written first, then checked" : `your guess ${eurM(GUESS)}`} f={f} />
          {others.map((o, i) => (
            <Glass key={o.n} x={o.x} y={660} w={130} h={210} level={0.55 * overflowK * (0.7 + 0.2 * i)} label={o.n} f={f} ticks={6} labelSize={26} />
          ))}
          {mode === "reveal" && f >= gapAt && (() => {
            const yL = 540 + 330 * (1 - founderV / glassCap), yG = 540 + 330 * (1 - GUESS / glassCap);
            const k = ramp(f, gapAt, t(0.4));
            return (
              <g opacity={k}>
                <line x1={620} x2={620} y1={yG} y2={yG + (yL - yG) * k} stroke={BRICK} strokeWidth={5} />
                <line x1={605} x2={635} y1={yG} y2={yG} stroke={BRICK} strokeWidth={5} />
                <line x1={605} x2={635} y1={yL} y2={yL} stroke={BRICK} strokeWidth={5} />
                <text x={590} y={(yL + yG) / 2 + 12} textAnchor="end" fill={BRICK} fontSize={40} fontFamily={T.monoFont}>
                  {`−${eurM(GUESS - founderV)}`}</text>
                <text x={590} y={yL + 50} textAnchor="end" fill={T.accent} fontSize={34} fontFamily={T.monoFont}>{`maths ${eurM(founderV)}`}</text>
              </g>
            );
          })()}
        </svg>
      </div>
      {mode === "reveal" && gapTerm && f >= gapAt + t(0.8) && (
        <div style={{ position: "absolute", left: 1180, top: 560, scale: `${0.8 + 0.2 * pop(f, fps, gapAt + t(0.8))}`, opacity: envelope(f, gapAt + t(0.8), dur),
          background: T.bg, border: `3px solid ${BRICK}`, color: T.fg, fontFamily: T.font, fontSize: 34, fontWeight: 600, padding: "16px 26px", borderRadius: 14, maxWidth: 760 }}>
          Most of the gap: <span style={{ color: BRICK }}>{gapTerm}</span></div>
      )}
      <div style={{ position: "absolute", right: T.safeX, bottom: 40, fontFamily: T.monoFont, fontSize: 24, color: T.muted }}>
        {isTrados ? "source: CRV, liquidation preference (Trados) · illustration" : "illustration · synthetic Nordlys Robotics SAS · values from roundcheck maths"}</div>
    </AbsoluteFill>
  );
};
