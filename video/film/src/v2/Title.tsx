import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { L } from "./look";
import { CamRig, GlowPoints, camAt, fitFont, rnd, sampleText } from "./three";
import { ramp } from "./global";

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
  return (
    <AbsoluteFill>
      <ThreeCanvas width={W} height={H} camera={{ fov: 35, position: cam.pos }}>
        <CamRig {...cam} />
        <color attach="background" args={[L.bg]} />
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
          <div style={{ opacity: crisp, fontFamily: L.font, fontWeight: 900, fontSize: fitFont("ROUND CHECK", L.font, TW * pxPerUnit) * (CAMZ / Math.hypot(...cam.pos)),
            lineHeight: 1, whiteSpace: "nowrap", color: L.ink, textShadow: `0 0 50px ${L.amber}66` }}>
            ROUND <span style={{ color: L.green, textShadow: `0 0 50px ${L.green}88` }}>CHECK</span>
          </div>
          <div style={{ marginTop: 40, opacity: ramp(f, 2.3 * fps, 14), translate: `0 ${(1 - ramp(f, 2.3 * fps, 14)) * 16}px`,
            fontFamily: L.mono, fontWeight: 700, fontSize: 48, letterSpacing: 2, color: L.amber }}>{sub}</div>
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
