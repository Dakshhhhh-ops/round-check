import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { L } from "./look";
import { Ground, ramp } from "./global";

/** B03: calm paper title after the Ulysses card: the name wipes in, a navy rule draws out, the serif line rises. */
export const Title: React.FC<{ dur: number; sub: string }> = ({ dur, sub }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const name = ramp(f, 0.4 * fps, 0.7 * fps);
  const rule = ramp(f, 1.0 * fps, 0.8 * fps);
  const subK = ramp(f, 2.9 * fps, 0.4 * fps);
  const [pre, post] = sub.includes(" before ") ? sub.split(" before ") : [sub, null];
  return (
    <AbsoluteFill>
      <Ground />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column", paddingBottom: 70, scale: `${1 + 0.035 * (f / dur)}` }}>
        <div style={{ fontFamily: L.font, fontWeight: 600, fontSize: 190, letterSpacing: 22, lineHeight: 1, color: L.ink, paddingLeft: 22,
          clipPath: `inset(0 ${(1 - name) * 100}% 0 0)` }}>ROUND CHECK</div>
        <svg width={1000} height={30} style={{ marginTop: 22 }}>
          {["M 500 15 H 20", "M 500 15 H 980"].map((d) => <path key={d} d={d} stroke={L.navy} strokeWidth={4} fill="none" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rule} />)}
          <circle cx={500} cy={15} r={9} fill={L.sheet} stroke={L.navy} strokeWidth={4} opacity={rule} />
        </svg>
        <div style={{ marginTop: 26, fontFamily: L.serif, fontSize: 64, color: L.steel, opacity: subK, translate: `0 ${(1 - subK) * 12}px` }}>
          {post === null ? sub : <>{pre} <span style={{ color: L.navy }}>before</span> {post}</>}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
