import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig, interpolate, Easing } from "remotion";
import { type Caption } from "@remotion/captions";
import { L } from "./look";

export const OUT = Easing.bezier(0.16, 1, 0.3, 1);
export const ramp = (f: number, a: number, d: number, e = OUT) =>
  interpolate(f, [a, a + Math.max(1, d)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: e });
export const env = (f: number, a: number, b: number, i = 8, o = 8) => Math.min(ramp(f, a, i), 1 - ramp(f, b - o, o));

/** Ground: near-black with a blue-black vignette and two slow coloured light pools. */
export const Ground: React.FC<{ tint?: string }> = ({ tint = L.amber }) => {
  const f = useCurrentFrame();
  const a = f / 200;
  return (
    <AbsoluteFill style={{ background: `radial-gradient(75% 65% at ${50 + Math.sin(a) * 8}% ${42 + Math.cos(a) * 6}%, #1B2148 0%, #0B0D24 45%, ${L.bg} 80%)` }}>
      <AbsoluteFill style={{ background: `radial-gradient(45% 40% at ${78 + Math.cos(a * 0.6) * 8}% ${22 + Math.sin(a * 0.8) * 8}%, ${L.violet}40, transparent 70%)` }} />
      <AbsoluteFill style={{ background: `radial-gradient(45% 40% at ${25 + Math.sin(a * 0.7) * 10}% ${70 + Math.cos(a * 0.9) * 8}%, ${tint}38, transparent 70%)` }} />
    </AbsoluteFill>
  );
};

/** Film layer over everything: grain, vignette, drifting light leaks, thin letterbox. */
export const FilmLayer: React.FC = () => {
  const f = useCurrentFrame();
  const t = f / 30;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <AbsoluteFill style={{ mixBlendMode: "screen", opacity: 0.2,
        background: `radial-gradient(35% 60% at ${-10 + ((t * 3) % 130)}% 20%, ${L.amber}, transparent 70%),
                     radial-gradient(30% 50% at ${110 - ((t * 2.2 + 40) % 130)}% 85%, ${L.green}88, transparent 70%)` }} />
      <AbsoluteFill style={{ background: "radial-gradient(120% 90% at 50% 50%, transparent 62%, rgba(2,4,14,.6) 100%)" }} />
      <AbsoluteFill style={{ opacity: 0.11, mixBlendMode: "overlay" }}>
        <svg width="100%" height="100%">
          <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed={f % 24} stitchTiles="stitch" /></filter>
          <rect width="100%" height="100%" filter="url(#grain)" />
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

type Page = { startMs: number; durationMs: number; tokens: { text: string; fromMs: number; toMs: number }[] };
/** Pages of ~1.1 s that never run across a sentence end and never overlap the next page. */
export const sentencePages = (caps: Caption[]): Page[] => {
  const pages: Page[] = [];
  let cur: Page | null = null;
  for (const c of caps) {
    const prev = cur?.tokens[cur.tokens.length - 1];
    const brk = !cur || !prev || /[.?!]$/.test(prev.text.trim()) || c.startMs - cur.startMs > 1100 || c.startMs - prev.toMs > 600;
    if (brk) { cur = { startMs: c.startMs, durationMs: 0, tokens: [] }; pages.push(cur); }
    cur!.tokens.push({ text: c.text, fromMs: c.startMs, toMs: c.endMs });
  }
  pages.forEach((p, i) => {
    const end = p.tokens[p.tokens.length - 1].toMs + 500;
    p.durationMs = Math.min(end, pages[i + 1]?.startMs ?? end) - p.startMs;
  });
  return pages;
};

/** Burned-in captions: big, bottom-safe, spoken word in amber. Reads Caption[] JSON from public/. */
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
  const k = ramp(ms, page.startMs, 120, OUT);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 58, pointerEvents: "none" }}>
      <AbsoluteFill style={{ background: "linear-gradient(transparent 66%, rgba(3,4,8,.88) 92%)" }} />
      <div style={{ position: "relative", maxWidth: 1500, textAlign: "center", fontFamily: L.font, fontWeight: 800, fontSize: 58,
        lineHeight: 1.18, letterSpacing: -0.5, color: L.ink, opacity: k, translate: `0 ${(1 - k) * 10}px`,
        textShadow: "0 4px 18px rgba(0,0,0,.9), 0 0 2px rgba(0,0,0,.9)" }}>
        {page.tokens.map((t, i) => {
          const on = ms >= t.fromMs && ms < t.toMs;
          return <span key={i} style={{ display: "inline-block", marginRight: "0.26em", color: on ? L.amber : L.ink, scale: on ? "1.07" : "1",
            textShadow: on ? `0 0 24px ${L.amber}99, 0 4px 18px rgba(0,0,0,.9)` : undefined }}>{t.text.trim().replace("\u00e2\u201a\u00ac", "€")}</span>;
        })}
      </div>
    </AbsoluteFill>
  );
};

/** A glowing chip: label in mono caps + big value. Rises 14 px and fades in. */
export const Chip: React.FC<{ k: number; label?: string; value: string; tone?: string; size?: number; style?: React.CSSProperties }> = ({ k, label, value, tone = L.amber, size = 76, style }) => (
  <div style={{ opacity: k, translate: `0 ${(1 - k) * 14}px`, padding: "18px 30px 22px", borderRadius: 18,
    background: "linear-gradient(160deg, rgba(20,24,34,.92), rgba(8,10,16,.92))", border: `2px solid ${tone}aa`,
    boxShadow: `0 0 40px ${tone}44, inset 0 0 30px ${tone}14`, ...style }}>
    {label && <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 32, letterSpacing: 3, textTransform: "uppercase", color: L.steel }}>{label}</div>}
    <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: size, lineHeight: 1.02, color: tone, textShadow: `0 0 28px ${tone}88`, whiteSpace: "nowrap" }}>{value}</div>
  </div>
);

/** Small mono tag (provenance, sources). Still ≥ 32 px. */
export const Tag: React.FC<{ text: string; k?: number; tone?: string; style?: React.CSSProperties }> = ({ text, k = 1, tone = L.steel, style }) => (
  <div style={{ opacity: k, display: "inline-flex", alignItems: "center", gap: 14, padding: "8px 18px", borderRadius: 999,
    background: "rgba(8,10,16,.82)", border: `1.5px solid ${tone}66`, fontFamily: L.mono, fontWeight: 500, fontSize: 32, color: tone, ...style }}>
    <span style={{ width: 12, height: 12, borderRadius: 6, background: tone, boxShadow: `0 0 12px ${tone}` }} />{text}
  </div>
);
