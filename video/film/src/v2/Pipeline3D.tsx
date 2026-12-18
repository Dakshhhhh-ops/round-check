import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import caps from "../../public/captions/captions.json";
import { L } from "./look";
import { BEATS } from "./timing";
import { ModelPill, Tag, ramp } from "./global";

/** Seconds after the start of `beat` when `word` is first spoken in it (captions.json word times), else fallback.
 *  timing.json only keys a few words per beat; the captions have every word. */
export const said = (beat: string, word: string | undefined, fallback: number) => {
  const b = BEATS[beat];
  const n = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}€]/gu, "");
  const c = word ? (caps as { text: string; startMs: number }[]).find((x) => x.startMs / 1000 >= b.start && x.startMs / 1000 < b.end && n(x.text) === n(word)) : undefined;
  return c ? c.startMs / 1000 - b.start : fallback;
};

/** B12 "Under the hood": a flat ink diagram on paper that draws itself as the voice names each part.
 *  Rail: free model reads → quote check → one follow-up → she decides → plain-Python maths.
 *  Below: the what-if loop (plan → verify → repair → confirm → tools), repair dashed back to verify. "€0" lands on "nothing".
 *  Colour by meaning: steel = the model, navy = code checks, amber = her call, green = verified maths. */
type Node = { label: string; sub: string; color: "amber" | "green" | "steel"; word?: string };
export type PipelineProps = { dur: number; rail: Node[]; loop: Node[]; costWord?: string; costText: string };

const tone = (n: Node) =>
  n.color === "amber" ? L.amber : /check|verif/i.test(n.label + " " + n.sub) ? L.navy : n.color === "green" ? L.green : L.steel;

// when the voice names each rail part (B12: "free models only read and plan. Code checks every quote, asks once for
// anything missing, and runs the maths. She makes every call. And it costs nothing to run.")
const RAIL_WORDS = ["read", "code", "asks", "she", "runs"];

const Box: React.FC<{ x: number; y: number; w: number; h: number; k: number; n: Node; fs?: number }> = ({ x, y, w, h, k, n, fs = 38 }) => {
  const c = tone(n), txt = Math.min(1, Math.max(0, (k - 0.45) / 0.55)), m = 9;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: h }}>
      <div style={{ position: "absolute", inset: 0, background: L.sheet, opacity: txt, boxShadow: "0 8px 26px rgba(18,21,24,.10)" }} />
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        <rect x={1} y={1} width={w - 2} height={h - 2} fill="none" stroke={L.ink} strokeWidth={2} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - k} />
        <line x1={0} y1={3} x2={w * Math.min(1, k * 1.4)} y2={3} stroke={c} strokeWidth={7} />
        {[[-10, -10, 1, 1], [w + 10, -10, -1, 1], [-10, h + 10, 1, -1], [w + 10, h + 10, -1, -1]].map(([cx, cy, sx, sy], i) => (
          <g key={i} stroke={L.rule} strokeWidth={1.5} opacity={txt}>
            <line x1={cx - m * sx} y1={cy} x2={cx + m * sx} y2={cy} /><line x1={cx} y1={cy - m * sy} x2={cx} y2={cy + m * sy} />
          </g>
        ))}
      </svg>
      <div style={{ position: "absolute", left: 20, right: 16, top: 24, opacity: txt, translate: `0 ${(1 - txt) * 12}px` }}>
        <div style={{ fontFamily: L.font, fontWeight: 600, fontSize: fs, lineHeight: 1.05, color: c === L.steel ? L.ink : c }}>{n.label}</div>
        <div style={{ fontFamily: L.mono, fontWeight: 400, fontSize: 26, lineHeight: 1.3, color: L.steel, marginTop: 10 }}>{n.sub}</div>
      </div>
    </div>
  );
};

const Arrow: React.FC<{ d: string; k: number; color?: string; dash?: boolean; head: [number, number, number] }> = ({ d, k, color = L.ink, dash, head }) => {
  const [hx, hy, a] = head;
  return (
    <g>
      <path d={d} fill="none" stroke={color} strokeWidth={2.5} pathLength={1} strokeDasharray={dash ? "0.03 0.02" : 1} strokeDashoffset={dash ? 0 : 1 - k}
        opacity={dash ? k : 1} strokeLinecap="round" />
      <path d="M -14 -8 L 0 0 L -14 8" transform={`translate(${hx} ${hy}) rotate(${a})`} fill="none" stroke={color} strokeWidth={2.5}
        strokeLinecap="round" strokeLinejoin="round" opacity={k > 0.92 ? 1 : 0} />
    </g>
  );
};

export const Pipeline3D: React.FC<PipelineProps> = ({ dur, rail, loop, costWord, costText }) => {
  const f = useCurrentFrame();
  const { fps, width: W } = useVideoConfig();
  const t = f / fps, D = dur / fps;
  const draw = (a: number, d = 0.7) => ramp(t, a, d, (x) => x);

  const railAt = rail.map((n, i) => said("B12", RAIL_WORDS[i] ?? n.word, 0.6 + (i * D * 0.5) / rail.length));
  const planAt = said("B12", "plan", D * 0.25);
  const costAt = said("B12", costWord === "free" ? "nothing" : costWord, D * 0.88);
  const lastRail = Math.max(...railAt);
  const loopAt = loop.map((_, i) => (i === 0 ? planAt : lastRail + 0.3 + i * 0.45));
  const backAt = loopAt[Math.min(2, loop.length - 1)] + 0.5;

  // rail geometry: first box wider (four model names), last a little wider, arrows in the gaps
  const RY = 340, RH = 196, GAP = 42, mids = rail.length - 2;
  const rw = rail.map((_, i) => (i === 0 ? 380 : i === rail.length - 1 ? 370 : (1728 - 380 - 370 - GAP * (rail.length - 1)) / mids));
  const rx = rw.map((_, i) => 96 + rw.slice(0, i).reduce((a, b) => a + b, 0) + GAP * i);
  const LY = 690, LH = 150, LW = 290, LG = 64;
  const lx = loop.map((_, i) => 96 + i * (LW + LG));

  const pillK = Math.min(ramp(t, railAt[0] - 0.3, 0.3), 1 - ramp(t, railAt[2], 0.4));
  const costK = ramp(t, costAt, 0.3);
  // after the loop is drawn an ink dot walks the chain, calm and steady
  const t0 = loopAt[loop.length - 1] + 0.8;
  const walk = ((t - t0) / 2.2) % 1;
  const wx = lx[0] + LW / 2 + walk * (lx[loop.length - 1] - lx[0]);

  return (
    <AbsoluteFill style={{ scale: `${1 + 0.025 * (f / dur)}`, transformOrigin: "40% 45%" }}>
      <div style={{ position: "absolute", left: 96, top: 64, opacity: ramp(f, 0, 9), translate: `0 ${(1 - ramp(f, 0, 9)) * 12}px` }}>
        <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 30, letterSpacing: 5, color: L.steel }}>UNDER THE HOOD</div>
        <div style={{ fontFamily: L.serif, fontWeight: 600, fontSize: 72, color: L.ink, lineHeight: 1.05 }}>Models read. Code checks.</div>
      </div>

      <div style={{ position: "absolute", left: 96, top: 254 }}>
        <ModelPill on={t >= railAt[0] && t < railAt[1]} text={rail[0]?.sub ?? ""} k={pillK} />
      </div>

      <svg width={W} height={1080} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {rail.slice(1).map((_, i) => {
          const x1 = rx[i] + rw[i] + 6, x2 = rx[i + 1] - 8, y = RY + RH / 2;
          return <Arrow key={i} d={`M ${x1} ${y} L ${x2} ${y}`} k={draw(Math.max(railAt[i], railAt[i + 1]) - 0.2, 0.4)} head={[x2, y, 0]} />;
        })}
        <line x1={96} y1={620} x2={96 + 1728 * draw(planAt, 1.2)} y2={620} stroke={L.hairline} strokeWidth={1.5} />
        {loop.slice(1).map((_, i) => {
          const x1 = lx[i] + LW + 6, x2 = lx[i + 1] - 8, y = LY + LH / 2;
          return <Arrow key={i} d={`M ${x1} ${y} L ${x2} ${y}`} k={draw(loopAt[i + 1] - 0.2, 0.4)} head={[x2, y, 0]} />;
        })}
        {loop.length > 2 && (() => {
          // the one repair goes back to verify: dashed amber arc under the boxes
          const a = lx[2] + LW / 2, b = lx[1] + LW / 2, y = LY + LH + 8;
          return <Arrow d={`M ${a} ${y} C ${a} ${y + 70}, ${b} ${y + 70}, ${b} ${y + 4}`} k={draw(backAt, 0.5)} color={L.amber} dash head={[b, y + 4, -90]} />;
        })()}
        {t > t0 && <circle cx={wx} cy={LY + LH / 2} r={7} fill={L.ink} opacity={0.75 * Math.sin(Math.PI * walk)} />}
      </svg>

      {rail.map((n, i) => <Box key={i} x={rx[i]} y={RY} w={rw[i]} h={RH} k={draw(railAt[i])} n={n} fs={38} />)}

      <div style={{ position: "absolute", left: 96, top: 636, opacity: ramp(t, planAt, 0.3), translate: `0 ${(1 - ramp(t, planAt, 0.3)) * 12}px`,
        fontFamily: L.mono, fontWeight: 500, fontSize: 28, letterSpacing: 4, color: L.steel }}>THE WHAT-IF LOOP</div>
      {loop.map((n, i) => <Box key={i} x={lx[i]} y={LY} w={LW} h={LH} k={draw(loopAt[i])} n={n} fs={38} />)}

      <div style={{ position: "absolute", right: 96, top: 56, textAlign: "right", opacity: costK, translate: `0 ${(1 - costK) * 12}px` }}>
        <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 150, lineHeight: 0.95, color: L.green, letterSpacing: -4 }}>€0</div>
        <Tag text={costText} tone={L.green} />
      </div>
    </AbsoluteFill>
  );
};
