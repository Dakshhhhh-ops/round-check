import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, tpl } from "./look";
import { kt } from "./timing";
import { ramp } from "./global";

/** B14 recap: one line at a time, word by word; key words light in their meaning colour (amber = hers, green = checked / result);
 *  earlier lines step back but keep their colour accents; the last (strongest number) lands green with a light sweep. */
const tone = (w: string, last: boolean) =>
  /€/.test(w) ? L.gold
  : last && /\d|caught/.test(w) ? L.green
  : /^(guesses|locked|her|hers|decided)/i.test(w) ? L.amber
  : /^(quoted|checked|word)/i.test(w) ? L.green
  : /^(reason)/i.test(w) ? L.cyan : null;

export const Recap: React.FC<{ dur: number; lines: { text: string; word?: string }[]; kicker: string }> = ({ dur, lines, kicker }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const D = dur / fps, t = f / fps;
  const at = lines.map((l, i) => kt("B14", "B14", l.word, 0.3 + (i * (D - 1.5)) / lines.length) * fps);
  const cur = at.reduce((a, x, i) => (f >= x ? i : a), -1);
  const lineTone = (i: number) => (i === lines.length - 1 ? L.green : [L.amber, L.green, L.amber][i % 3]);
  const ct = cur < 0 ? L.amber : lineTone(cur);
  return (
    <AbsoluteFill style={{ padding: "90px 120px", justifyContent: "center", overflow: "hidden" }}>
      {/* coloured light following the current line */}
      <AbsoluteFill style={{ mixBlendMode: "screen", background: `radial-gradient(55% 35% at ${30 + Math.sin(t * 0.8) * 8}% ${45 + cur * 6}%, ${ct}33, transparent 70%),
        radial-gradient(40% 40% at 85% 20%, ${L.violet}44, transparent 70%)` }} />
      {Array.from({ length: 16 }, (_, i) => (
        <div key={i} style={{ position: "absolute", height: 3, width: 300 + (i % 4) * 180, top: `${4 + i * 6.2}%`, opacity: 0.3,
          left: `${((f * (8 + (i % 5) * 4) + i * 300) % 2600) - 600}px`, background: `linear-gradient(90deg, transparent, ${[L.amber, L.green, L.cyan, L.violet][i % 4]}, transparent)` }} />
      ))}
      <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 40, letterSpacing: 8, color: L.amber, marginBottom: 30, opacity: ramp(f, 0, 10),
        textShadow: `0 0 22px ${L.amber}aa`, translate: `${(1 - ramp(f, 0, 16)) * -40}px 0` }}>{kicker}</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 18, scale: `${1 + 0.05 * (f / dur)}`, transformOrigin: "left center" }}>
        {lines.map((l, i) => {
          if (f < at[i]) return null;
          const last = i === lines.length - 1, now = i === cur;
          const size = now ? (last ? 124 : 112) : 60;
          const words = tpl(l.text).split(" ");
          const lt = lineTone(i);
          return (
            <div key={i} style={{ display: "flex", alignItems: "stretch", gap: 28, opacity: now ? 1 : 0.72, position: "relative" }}>
              <div style={{ flex: "none", width: now ? 10 : 6, borderRadius: 5, background: lt, boxShadow: `0 0 ${now ? 24 : 8}px ${lt}`,
                scale: `1 ${ramp(f, at[i], 10)}`, transformOrigin: "top" }} />
              <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: size, lineHeight: 1.04, letterSpacing: now ? -3 : -1, flex: 1 }}>
                {words.map((w, wi) => {
                  const k = ramp(f, at[i] + wi * 2.2, 10);
                  const c = tone(w, last);
                  const col = c ?? (now ? L.ink : "#AFC0D4");
                  return <span key={wi} style={{ display: "inline-block", marginRight: "0.25em", opacity: k, translate: `0 ${(1 - k) * 0.6}em`, filter: `blur(${(1 - k) * 8}px)`,
                    color: col, textShadow: c && now ? `0 0 ${36 + 10 * Math.sin(t * 4 + wi)}px ${c}` : c ? `0 0 14px ${c}88` : undefined }}>{w}</span>;
                })}
              </div>
              {last && now && (   // green underline drawing out under the result, then breathing
                <div style={{ position: "absolute", left: 38, bottom: -14, height: 8, borderRadius: 4, width: `${88 * ramp(f, at[i] + 12, 1.2 * fps)}%`,
                  background: `linear-gradient(90deg, ${L.green}, ${L.cyan}, ${L.gold})`, boxShadow: `0 0 ${24 + 12 * Math.sin(t * 4)}px ${L.green}` }} />
              )}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
