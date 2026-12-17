import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L, tpl } from "./look";
import { kt } from "./timing";
import { ramp } from "./global";

/** B14 recap, after the Ulysses "where Ulysses differs from an approval gate" list: a small mono caps kicker, each line
 *  rises in with a small ink tick in its meaning colour (amber = hers, navy = checked by code, green = result);
 *  older lines step back to grey; the last line (the result) lands large. */
const GREY = "#A39E90";
const lineTone = (i: number, n: number) => (i === n - 1 ? L.green : [L.amber, L.navy, L.amber][i % 3]);

export const Recap: React.FC<{ dur: number; lines: { text: string; word?: string }[]; kicker: string }> = ({ dur, lines, kicker }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const D = dur / fps;
  const at = lines.map((l, i) => kt("B14", "B14", l.word, 0.3 + (i * (D - 1.5)) / lines.length) * fps);
  const cur = at.reduce((a, x, i) => (f >= x ? i : a), -1);
  return (
    <AbsoluteFill style={{ padding: "250px 160px 0", scale: `${1 + 0.025 * (f / dur)}`, transformOrigin: "20% 50%" }}>
      <div>
        <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 30, letterSpacing: 5, color: L.steel, marginBottom: 40,
          opacity: ramp(f, 0, 9), translate: `0 ${(1 - ramp(f, 0, 9)) * 12}px` }}>{kicker}</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
          {lines.map((l, i) => {
            if (f < at[i]) return null;
            const last = i === lines.length - 1, now = i === cur, k = ramp(f, at[i], 9);
            const tone = lineTone(i, lines.length);
            const back = 1 - ramp(f, at[i + 1] ?? 1e9, 9);        // 1 while current, 0 once the next line lands
            const ink = last ? tone : now ? L.ink : GREY;
            return (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 30, opacity: k, translate: `0 ${(1 - k) * 12}px`, marginTop: last ? 18 : 0 }}>
                <svg width={44} height={44} style={{ flex: "none", overflow: "visible" }}>
                  <path d="M 6 24 L 17 35 L 39 9" fill="none" stroke={back > 0.5 || last ? tone : GREY} strokeWidth={last ? 5 : 4} strokeLinecap="round" strokeLinejoin="round"
                    pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ramp(f, at[i] + 3, 10, (x) => x)} />
                </svg>
                <div style={{ fontFamily: L.font, fontWeight: 600, fontSize: last ? 84 : 60, lineHeight: 1.1,
                  color: ink }}>{tpl(l.text)}</div>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
