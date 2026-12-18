import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig, interpolate, Easing, spring } from "remotion";
import { type Caption } from "@remotion/captions";
import { L } from "./look";

export const OUT = Easing.bezier(0.16, 1, 0.3, 1);
export const ramp = (f: number, a: number, d: number, e = OUT) =>
  interpolate(f, [a, a + Math.max(1, d)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: e });
export const env = (f: number, a: number, b: number, i = 8, o = 8) => Math.min(ramp(f, a, i), 1 - ramp(f, b - o, o));

/** Ground: the app's plain warm paper with a slow light pool. No ruled lines. */
export const Ground: React.FC<{ tint?: string }> = ({ tint = L.navy }) => {
  const f = useCurrentFrame();
  const a = f / 240;
  return (
    <AbsoluteFill style={{ backgroundColor: L.paper }}>
      <AbsoluteFill style={{ background: `radial-gradient(60% 55% at ${32 + Math.sin(a) * 10}% ${30 + Math.cos(a * 0.8) * 8}%, #FFFDF6, transparent 70%),
        radial-gradient(55% 50% at ${72 + Math.cos(a * 0.7) * 10}% ${72 + Math.sin(a * 0.9) * 8}%, ${tint}14, transparent 70%)` }} />
    </AbsoluteFill>
  );
};

/** Film layer over everything: paper grain and a soft lamp falloff at the corners. */
export const FilmLayer: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <AbsoluteFill style={{ background: "radial-gradient(130% 100% at 45% 40%, transparent 60%, rgba(60,48,30,.16) 100%)" }} />
      <AbsoluteFill style={{ opacity: 0.07, mixBlendMode: "multiply" }}>
        <svg width="100%" height="100%">
          <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={f % 12} stitchTiles="stitch" /></filter>
          <rect width="100%" height="100%" filter="url(#grain)" />
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

type Page = { startMs: number; durationMs: number; text: string };
/** One page per sentence; a long sentence splits near its middle, at a comma or before a joining word. */
const JOIN = /^(that|the|and|for|so|only|her|of|to|if)$/i;
export const sentencePages = (caps: Caption[]): Page[] => {
  const text = (w: Caption[]) => w.map((c) => c.text.trim()).join(" ");
  const split = (w: Caption[]): Caption[][] => {
    const half = text(w).length / 2;
    if (half * 2 <= 56 || w.length < 4) return [w];
    let at = 0, best = 1e9;
    for (let i = 2; i < w.length - 1; i++) {
      const prev = w[i - 1].text.trim();
      const cost = Math.abs(text(w.slice(0, i)).length - half) + (/[,:]$/.test(prev) ? -14 : JOIN.test(w[i].text.trim()) && !JOIN.test(prev) ? -6 : 6);
      if (cost < best) { best = cost; at = i; }
    }
    return [...split(w.slice(0, at)), ...split(w.slice(at))];
  };
  const sentences: Caption[][] = [[]];
  for (const c of caps) { sentences[sentences.length - 1].push(c); if (/[.?!]$/.test(c.text.trim())) sentences.push([]); }
  const groups = sentences.filter((g) => g.length).flatMap(split);
  return groups.map((g, i) => {
    const end = g[g.length - 1].endMs + 500;
    return { startMs: g[0].startMs, durationMs: Math.min(end, groups[i + 1]?.[0].startMs ?? end) - g[0].startMs, text: text(g) };
  });
};

/** Burned-in captions on a paper chip, one phrase at a time. Reads Caption[] JSON from public/. */
export const Captions: React.FC<{ file: string }> = ({ file }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [caps, setCaps] = useState<Caption[] | null>(null);
  const [h] = useState(() => delayRender("captions"));
  useEffect(() => {
    fetch(staticFile(file)).then((r) => r.json()).then((c) => { setCaps(c); continueRender(h); }).catch(() => continueRender(h));
  }, [file, h]);
  const pages = useMemo(() => (caps ? sentencePages(caps) : []), [caps]);
  const ms = (f / fps) * 1000;
  const page = pages.find((p) => ms >= p.startMs && ms < p.startMs + p.durationMs);
  if (!page) return null;
  const k = ramp(ms, page.startMs, 200, OUT);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 40, pointerEvents: "none" }}>
      <div style={{ maxWidth: 1500, textAlign: "center", fontFamily: L.font, fontWeight: 600, fontSize: 48, lineHeight: 1.22,
        color: L.ink, background: "rgba(251,250,247,.94)", padding: "10px 28px 12px", borderRadius: 6, opacity: k,
        boxShadow: "0 2px 14px rgba(18,21,24,.12)", border: `1px solid ${L.hairline}` }}>
        {page.text}
      </div>
    </AbsoluteFill>
  );
};

/** A ledger figure: mono caps label over a big number, on a sheet with a coloured top rule. Rises 12 px and fades in. */
export const Chip: React.FC<{ k: number; label?: string; value: string; tone?: string; size?: number; style?: React.CSSProperties }> = ({ k, label, value, tone = L.amber, size = 76, style }) => (
  <div style={{ opacity: k, translate: `0 ${(1 - k) * 12}px`, padding: "14px 26px 18px", background: L.sheet,
    border: `1px solid ${L.hairline}`, borderTop: `4px solid ${tone}`, boxShadow: "0 6px 22px rgba(18,21,24,.10)", ...style }}>
    {label && <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 28, letterSpacing: 3, textTransform: "uppercase", color: L.steel }}>{label}</div>}
    <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: size, lineHeight: 1.02, color: tone, whiteSpace: "nowrap", letterSpacing: -1 }}>{value}</div>
  </div>
);

/** Provenance label like the Ulysses film's: hatched kind box + plain text, mono, 26 px.
 *  "live app · No-LLM mode · …" shows LIVE APP in the hatched box and the rest beside it. */
export const Tag: React.FC<{ text: string; k?: number; tone?: string; style?: React.CSSProperties }> = ({ text, k = 1, tone = L.amber, style }) => {
  const parts = text.split(" · ");
  const head = parts.length > 1 ? parts[0] : "";
  const rest = parts.length > 1 ? parts.slice(1).join(" · ") : text;
  return (
    <div style={{ opacity: k, display: "inline-flex", alignItems: "stretch", fontFamily: L.mono, fontWeight: 500, fontSize: 26,
      color: L.ink, background: L.sheet, border: `2px solid ${tone}`, ...style }}>
      {head && <div style={{ padding: "7px 14px", color: tone, letterSpacing: 2, textTransform: "uppercase", borderRight: `2px solid ${tone}`,
        background: `repeating-linear-gradient(45deg, ${tone}30 0 2px, transparent 2px 9px)` }}>{head}</div>}
      <div style={{ padding: "7px 16px", whiteSpace: "nowrap" }}>{rest}</div>
    </div>
  );
};

const rnd2 = (seed: number) => { const x = Math.sin(seed * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); };

/** Red ink stamp that lands (spring, slight overshoot), ink spreading into the paper. x/y = centre in px, at = frame. */
export const Stamp: React.FC<{ text: string; at: number; x: number; y: number; size?: number; color?: string; rotate?: number; seed?: number; sub?: string }> = ({
  text, at, x, y, size = 1, color = L.red, rotate = -7, seed = 3, sub,
}) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (f < at) return null;
  const p = spring({ frame: f - at, fps, config: { damping: 11, stiffness: 140, mass: 0.7 } });
  const sc = 1.9 - 0.9 * p;
  const spread = ramp(f, at + 2, Math.round(fps * 0.6));
  const id = `stamp${seed}`;
  const w = 760 * size, h = 210 * size;
  const fs = Math.min(104 * size, (w * 0.84 - text.length * 10 * size) / (text.length * 0.5));
  const blots = Array.from({ length: 14 }).map((_, i) => {
    const a = rnd2(seed * 31 + i) * Math.PI * 2, d = (0.55 + rnd2(seed * 17 + i) * 0.4) * w * 0.62;
    return { x: Math.cos(a) * d, y: Math.sin(a) * d * 0.45, r: (2 + rnd2(seed * 7 + i) * 7) * size };
  });
  return (
    <div style={{ position: "absolute", left: x, top: y, width: 0, height: 0, zIndex: 15 }}>
      <svg width={w * 1.6} height={h * 2.2} viewBox={`${-w * 0.8} ${-h * 1.1} ${w * 1.6} ${h * 2.2}`}
        style={{ position: "absolute", left: -w * 0.8, top: -h * 1.1, overflow: "visible", transform: `rotate(${rotate}deg) scale(${sc})`, opacity: Math.min(1, p * 3) }}>
        <defs>
          <filter id={id} x="-20%" y="-40%" width="140%" height="180%">
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={seed} result="n" />
            <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.5 1.55" result="m" />
            <feComposite in="SourceGraphic" in2="m" operator="in" result="ink" />
            <feTurbulence type="turbulence" baseFrequency="0.04" numOctaves="2" seed={seed + 1} result="w" />
            <feDisplacementMap in="ink" in2="w" scale={3 + spread * 2} />
          </filter>
        </defs>
        <ellipse cx={0} cy={0} rx={w * (0.45 + 0.2 * spread)} ry={h * (0.55 + 0.25 * spread)} fill={color} opacity={0.07 * spread} style={{ filter: "blur(18px)" }} />
        <g filter={`url(#${id})`}>
          <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={10 * size} fill="none" stroke={color} strokeWidth={12 * size} />
          <rect x={-w / 2 + 20 * size} y={-h / 2 + 20 * size} width={w - 40 * size} height={h - 40 * size} rx={5 * size} fill="none" stroke={color} strokeWidth={4 * size} />
          <text x={0} y={sub ? -4 * size : fs * 0.36} textAnchor="middle" fontFamily={L.font} fontWeight={600} fontSize={fs} letterSpacing={10 * size} fill={color}>{text}</text>
          {sub && <text x={0} y={58 * size} textAnchor="middle" fontFamily={L.mono} fontWeight={500} fontSize={34 * size} letterSpacing={3 * size} fill={color}>{sub}</text>}
          {blots.map((b, i) => <circle key={i} cx={b.x * (0.8 + 0.2 * spread)} cy={b.y * (0.8 + 0.2 * spread)} r={b.r * spread} fill={color} opacity={0.6} />)}
        </g>
      </svg>
    </div>
  );
};

/** The model that is working, named on screen while it works (pill, green dot when on). */
export const ModelPill: React.FC<{ on: boolean; text: string; k?: number; style?: React.CSSProperties }> = ({ on, text, k = 1, style }) => {
  const f = useCurrentFrame();
  const pulse = on ? 0.55 + 0.45 * Math.abs(Math.sin(f / 9)) : 0;
  return (
    <div style={{ display: "inline-flex", alignItems: "center", gap: 14, opacity: k, fontFamily: L.font, fontWeight: 600, fontSize: 32,
      color: on ? L.ink : L.steel, padding: "10px 26px 10px 20px", borderRadius: 999, background: L.sheet,
      border: `2px solid ${on ? L.ink : L.hairline}`, boxShadow: on ? `0 0 0 ${6 * pulse}px ${L.green}22` : undefined, ...style }}>
      <div style={{ width: 16, height: 16, borderRadius: 8, background: on ? L.green : L.hairline }} />
      {text}
      <span style={{ fontFamily: L.mono, fontSize: 26, fontWeight: 400, color: L.steel }}>{on ? "working" : "idle"}</span>
    </div>
  );
};

/** A sheet of paper on the desk with crop marks at its corners (the Ulysses frame). k = entrance 0..1. */
export const Sheet: React.FC<{ x: number; y: number; w: number; h: number; k?: number; children?: React.ReactNode; style?: React.CSSProperties }> = ({ x, y, w, h, k = 1, children, style }) => {
  const m = 14, c = L.rule;
  const mark = (l: number, t: number, key: string) => (
    <React.Fragment key={key}>
      <div style={{ position: "absolute", left: l - m, top: t, width: m * 2, height: 1.5, background: c }} />
      <div style={{ position: "absolute", left: l, top: t - m, width: 1.5, height: m * 2, background: c }} />
    </React.Fragment>
  );
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: h, opacity: k, translate: `0 ${(1 - k) * 16}px` }}>
      {[mark(-12, -12, "a"), mark(w + 12, -12, "b"), mark(-12, h + 12, "c"), mark(w + 12, h + 12, "d")]}
      <div style={{ position: "absolute", inset: 0, background: L.sheet, border: `1px solid ${L.hairline}`, boxShadow: "0 8px 30px rgba(18,21,24,.10)", overflow: "hidden", ...style }}>{children}</div>
    </div>
  );
};
