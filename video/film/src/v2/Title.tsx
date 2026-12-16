import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { L } from "./look";
import { CamRig, GlowPoints, camAt, fitFont, rnd, sampleText } from "./three";
import { Ground, ramp } from "./global";

/** B03: the pour from B02 keeps falling and settles into ROUND CHECK; the crisp title and the line fade in over it. */
const N = 5200, TW = 8.6, CAMZ = 10;
export const Title: React.FC<{ dur: number; sub: string }> = ({ dur, sub }) => {
  const f = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const [ok, set] = useState(false);
  const [h] = useState(() => delayRender("title font"));
  useEffect(() => { document.fonts.load(`900 100px ${L.font}`).finally(() => { set(true); continueRender(h); }); }, [h]);
  const pts = useMemo(() => (ok ? sampleText("ROUND CHECK", L.font, N, TW, 5) : []), [ok]);
  const t = f / fps;
  const cam = camAt(t, [{ t: 0, pos: [1.2, -0.6, CAMZ + 2.2], look: [0, 0, 0] }, { t: dur / fps, pos: [-0.4, 0.2, CAMZ - 0.4], look: [0, 0, 0] }], 0.6);
  const crisp = ramp(f, 1.7 * fps, 14);
  const pxPerUnit = H / (2 * CAMZ * Math.tan((17.5 * Math.PI) / 180));
  const shine = ((f - 1.9 * fps) / (1.6 * fps)) % 1.6;          // light sweep across the title, repeats
  const pulse = 0.8 + 0.2 * Math.sin(t * 2.4);
  const word = (c: string, glow: string): React.CSSProperties => ({
    backgroundImage: `linear-gradient(100deg, ${c} 0%, ${c} 38%, #ffffff 50%, ${c} 62%, ${c} 100%)`, backgroundSize: "300% 100%",
    backgroundPosition: `${100 - Math.max(0, Math.min(1, shine)) * 100}% 0`, WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent",
    filter: `drop-shadow(0 0 ${28 * pulse}px ${glow}) drop-shadow(0 0 80px ${glow}88)` });
  const subK = ramp(f, 2.3 * fps, 14);
  return (
    <AbsoluteFill>
      <Ground tint={L.green} />
      {/* two light pools behind the words: amber under ROUND, green under CHECK */}
      <AbsoluteFill style={{ mixBlendMode: "screen", opacity: 0.5 + 0.5 * ramp(f, 0.6 * fps, 30),
        background: `radial-gradient(28% 30% at ${30 + Math.sin(t) * 3}% 50%, ${L.amber}55, transparent 70%), radial-gradient(30% 32% at ${70 - Math.sin(t) * 3}% 50%, ${L.green}50, transparent 70%), radial-gradient(60% 40% at 50% 50%, ${L.violet}33, transparent 75%)` }} />
      <ThreeCanvas width={W} height={H} camera={{ fov: 35, position: cam.pos }}>
        <CamRig {...cam} />
        {pts.length > 0 && (
          <GlowPoints n={N} focus={CAMZ} fill={(pos, col, size, al) => {
            for (let i = 0; i < N; i++) {
              const [x, y] = pts[i];
              const arrive = 0.15 + ((x + TW / 2) / TW) * 0.9 + rnd(i * 3.3) * 0.35;   // left to right
              const u = Math.min(1, Math.max(0, (t - (arrive - 0.7)) / 0.7));
              const e = 1 - Math.pow(1 - u, 3);
              const sx = x + (rnd(i * 1.9) - 0.5) * 3, sy = 7 + rnd(i * 2.7) * 4;
              pos[i * 3] = sx + (x - sx) * e + Math.sin(t * 2 + i) * 0.012;
              pos[i * 3 + 1] = sy + (y - sy) * e + Math.cos(t * 1.7 + i) * 0.012;
              pos[i * 3 + 2] = (1 - e) * (rnd(i * 5.5) - 0.5) * 4;
              const settled = u >= 1;
              const green = settled && x > 0.2; // CHECK settles green
              col[i * 3] = green ? 0.24 : 1; col[i * 3 + 1] = green ? 1 : 0.76; col[i * 3 + 2] = green ? 0.56 : 0.28;
              size[i] = 0.3; al[i] = (u > 0 ? 0.9 : 0) * (1 - crisp * 0.55);
            }
          }} />
        )}
      </ThreeCanvas>
      {ok && (
        <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column" }}>
          {/* anamorphic flare through the title line */}
          <div style={{ position: "absolute", left: 0, right: 0, top: "50%", height: 4, marginTop: -2, opacity: crisp * (0.55 + 0.35 * Math.sin(t * 3)),
            background: `linear-gradient(90deg, transparent, ${L.cyan}, #ffffff, ${L.cyan}, transparent)`, filter: "blur(3px)", scale: `${0.4 + 0.6 * crisp} 1`, mixBlendMode: "screen" }} />
          <div style={{ opacity: crisp, scale: `${1.06 - 0.06 * crisp}`, fontFamily: L.font, fontWeight: 900, fontSize: fitFont("ROUND CHECK", L.font, TW * pxPerUnit) * (CAMZ / Math.hypot(...cam.pos)),
            lineHeight: 1.1, whiteSpace: "nowrap" }}>
            <span style={word(L.ink, L.amber)}>ROUND</span> <span style={word(L.green, L.green)}>CHECK</span>
          </div>
          <div style={{ marginTop: 34, fontFamily: L.mono, fontWeight: 700, fontSize: 56, letterSpacing: 2, color: L.amber, whiteSpace: "pre",
            textShadow: `0 0 24px ${L.amber}aa` }}>
            {sub.split("").map((ch, i) => { const k = ramp(f, 2.3 * fps + i * 0.9, 8);
              return <span key={i} style={{ opacity: k, display: "inline-block", translate: `0 ${(1 - k) * 18}px`, color: k < 1 ? "#fff" : undefined }}>{ch}</span>; })}
          </div>
          {/* underline drawing out from the centre: amber (her guess) into green (checked) */}
          <div style={{ marginTop: 22, height: 6, width: 1100 * ramp(f, 2.6 * fps, 1.2 * fps), borderRadius: 3, opacity: subK,
            background: `linear-gradient(90deg, transparent, ${L.amber}, ${L.green}, transparent)`, boxShadow: `0 0 24px ${L.green}aa` }} />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
