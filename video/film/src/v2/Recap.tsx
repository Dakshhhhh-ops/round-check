import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, tpl } from "./look";
import { kt } from "./timing";
import { ramp } from "./global";

/** B14 recap: one line at a time slams in big; earlier lines step up and dim; the last (strongest number) lands green. */
export const Recap: React.FC<{ dur: number; lines: { text: string; word?: string }[]; kicker: string }> = ({ dur, lines, kicker }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const D = dur / fps;
  const at = lines.map((l, i) => kt("B14", "B14", l.word, 0.3 + (i * (D - 1.5)) / lines.length) * fps);
  const cur = at.reduce((a, t, i) => (f >= t ? i : a), -1);
  return (
    <AbsoluteFill style={{ padding: "90px 120px", justifyContent: "center", overflow: "hidden" }}>
      {Array.from({ length: 14 }, (_, i) => (
        <div key={i} style={{ position: "absolute", height: 2, width: 300 + (i % 4) * 160, top: `${6 + i * 7}%`, opacity: 0.18,
          left: `${((f * (6 + (i % 5) * 3) + i * 300) % 2600) - 600}px`, background: `linear-gradient(90deg, transparent, ${i % 3 ? L.amber : L.green}, transparent)` }} />
      ))}
      <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 36, letterSpacing: 6, color: L.amber, marginBottom: 30, opacity: ramp(f, 0, 10) }}>{kicker}</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 18, scale: `${1 + 0.04 * (f / dur)}`, transformOrigin: "left center" }}>
        {lines.map((l, i) => {
          if (f < at[i]) return null;
          const k = ramp(f, at[i], 9), last = i === lines.length - 1, now = i === cur;
          const size = now ? (last ? 150 : 112) : 60;
          return (
            <div key={i} style={{ overflow: "hidden" }}>
              <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: size, lineHeight: 1.02, letterSpacing: now ? -3 : -1,
                color: last ? L.green : now ? L.ink : L.steel, opacity: now ? 1 : 0.6, translate: `0 ${(1 - k) * 100}%`,
                filter: `blur(${(1 - k) * 8}px)`, textShadow: last && now ? `0 0 60px ${L.green}88` : undefined }}>{tpl(l.text)}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
