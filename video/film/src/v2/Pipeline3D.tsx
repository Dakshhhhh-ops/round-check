import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { L } from "./look";
import { kt } from "./timing";
import { CamRig, GlowPoints, camAt, useProjector, type V3 } from "./three";
import { Tag, ramp } from "./global";

/** B12 "Under the hood": the read pipeline as glowing slabs on a rail (free model → quote check → follow-up →
 *  founder → plain-Python maths), then the what-if loop (plan → verify → repair → confirm → tools) as a ring.
 *  Each slab lights on the word that names it; packets travel lit rails; "€0" lands last. */
type Node = { label: string; sub: string; color: "amber" | "green" | "steel"; word?: string };
export type PipelineProps = { dur: number; rail: Node[]; loop: Node[]; costWord?: string; costText: string };
const C = (c: string) => (c === "green" ? L.green : c === "amber" ? L.amber : "#7FA6FF");

export const Pipeline3D: React.FC<PipelineProps> = ({ dur, rail, loop, costWord, costText }) => {
  const f = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const t = f / fps, D = dur / fps;
  const railPos: V3[] = rail.map((_, i) => [-8 + (16 * i) / (rail.length - 1), 1.6, 0]);
  const LC: V3 = [0, -2.6, -1];
  const loopPos: V3[] = loop.map((_, i) => { const a = Math.PI / 2 - (i * 2 * Math.PI) / loop.length; return [LC[0] + Math.cos(a) * 3.4, LC[1] + Math.sin(a) * 1.6, LC[2] + Math.sin(a) * 0.4]; });
  const railAt = rail.map((n, i) => kt("B12", "B12", n.word, 0.6 + (i * D * 0.5) / rail.length));
  const loopAt = loop.map((n, i) => kt("B12", "B12", n.word, D * 0.56 + (i * D * 0.3) / loop.length));
  const costAt = kt("B12", "B12", costWord, D * 0.88);
  const mid = (railAt[rail.length - 1] + loopAt[0]) / 2;
  const cam = camAt(t, [
    { t: 0, pos: [-9.5, 2.6, 6.5], look: [-6.5, 1.4, 0] },
    { t: railAt[rail.length - 1], pos: [7.5, 2.8, 6.8], look: [5.5, 1.3, 0] },
    { t: mid + 0.9, pos: [2.5, 2.0, 17], look: [0, -1.4, 0] },
    { t: D, pos: [-1.5, 1.0, 15.5], look: [0, -1.6, 0] },
  ]);
  const proj = useProjector(W, H, cam);
  const lit = (a: number) => ramp(t, a, 0.35);

  const railCurve = useMemo(() => new THREE.CatmullRomCurve3(railPos.map((p) => new THREE.Vector3(...p))), []);
  const loopCurve = useMemo(() => new THREE.CatmullRomCurve3(loopPos.map((p) => new THREE.Vector3(...p)), true), []);
  const railTube = useMemo(() => new THREE.TubeGeometry(railCurve, 200, 0.05, 10, false), [railCurve]);
  const loopTube = useMemo(() => new THREE.TubeGeometry(loopCurve, 200, 0.05, 10, true), [loopCurve]);
  const drop = useMemo(() => new THREE.TubeGeometry(new THREE.CatmullRomCurve3([new THREE.Vector3(...railPos[rail.length - 2]), new THREE.Vector3(2, -0.6, 0), new THREE.Vector3(...loopPos[0])]), 80, 0.04, 8, false), []);
  const v = new THREE.Vector3();
  const NP = 220;

  return (
    <AbsoluteFill>
      <ThreeCanvas width={W} height={H} camera={{ fov: 35, position: cam.pos }}>
        <CamRig {...cam} />
        <color attach="background" args={[L.bg]} />
        <fog attach="fog" args={[L.bg, 12, 34]} />
        <ambientLight intensity={0.3} />
        <pointLight position={[0, 6, 6]} intensity={40} color="#9db4ff" />
        <gridHelper args={[60, 60, "#1b2738", "#111a26"]} position={[0, -5.4, 0]} />
        <mesh geometry={railTube}><meshBasicMaterial color={L.gold} transparent opacity={0.15 + 0.6 * lit(railAt[1])} /></mesh>
        <mesh geometry={loopTube}><meshBasicMaterial color={L.green} transparent opacity={0.1 + 0.6 * lit(loopAt[0])} /></mesh>
        <mesh geometry={drop}><meshBasicMaterial color={L.steel} transparent opacity={0.1 + 0.4 * lit(loopAt[0])} /></mesh>
        {[...rail.map((n, i) => ({ n, p: railPos[i], a: railAt[i] })), ...loop.map((n, i) => ({ n, p: loopPos[i], a: loopAt[i] }))].map(({ n, p, a }, i) => {
          const k = lit(a), pulse = 1 + 0.25 * Math.max(0, 1 - (t - a) / 0.6) * (t > a ? 1 : 0);
          return (
            <group key={i} position={p} scale={[pulse, pulse, pulse]}>
              <RoundedBox args={[2.3, 0.42, 1.5]} radius={0.12} smoothness={4}>
                <meshStandardMaterial color="#121926" emissive={C(n.color)} emissiveIntensity={0.08 + 0.9 * k} metalness={0.6} roughness={0.3} transparent opacity={0.92} />
              </RoundedBox>
              <mesh position={[0, 0.23, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[2.0, 1.2]} /><meshBasicMaterial color={C(n.color)} transparent opacity={0.05 + 0.45 * k} /></mesh>
            </group>
          );
        })}
        <GlowPoints n={NP} focus={12} fill={(pos, col, size, al) => {
          for (let j = 0; j < NP; j++) {
            const onLoop = j >= NP / 2;
            const u = ((t * (onLoop ? 0.16 : 0.12) + (j % (NP / 2)) / (NP / 2)) % 1);
            const reach = onLoop ? lit(loopAt[loop.length - 1]) : Math.max(0, (t - railAt[0]) / Math.max(0.1, railAt[rail.length - 1] - railAt[0]));
            (onLoop ? loopCurve : railCurve).getPointAt(u, v);
            pos[j * 3] = v.x; pos[j * 3 + 1] = v.y; pos[j * 3 + 2] = v.z;
            const c = onLoop ? [0.24, 1, 0.56] : [1, 0.78, 0.3];
            col[j * 3] = c[0]; col[j * 3 + 1] = c[1]; col[j * 3 + 2] = c[2];
            size[j] = j % 11 === 0 ? 0.9 : 0.28; al[j] = (onLoop ? reach * lit(loopAt[0]) : u <= reach ? 1 : 0) * 0.95;
          }
        }} />
      </ThreeCanvas>

      <div style={{ position: "absolute", left: 96, top: 60, opacity: ramp(f, 0, 12) }}>
        <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 34, letterSpacing: 5, color: L.steel }}>UNDER THE HOOD</div>
        <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 84, color: L.ink, letterSpacing: -2, lineHeight: 1 }}>
          {t < mid ? "Models read. Code checks." : "The what-if loop"}</div>
      </div>
      {[...rail.map((n, i) => ({ n, p: railPos[i], a: railAt[i], up: true })), ...loop.map((n, i) => ({ n, p: loopPos[i], a: loopAt[i], up: loopPos[i][1] > LC[1] }))].map(({ n, p, a, up }, i) => {
        const [x, y, vis] = proj([p[0], p[1] + (up ? 0.45 : -0.4), p[2]]);
        const k = ramp(t, a, 0.3);
        if (!vis || k <= 0 || x < -200 || x > W + 200 || (i < rail.length && t > mid)) return null;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y, translate: up ? "-50% -100%" : "-50% 0", opacity: k, textAlign: "center", whiteSpace: "nowrap" }}>
            <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 46, color: C(n.color), textShadow: `0 0 24px ${C(n.color)}99, 0 4px 14px #000` }}>{n.label}</div>
            <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 32, color: L.ink, textShadow: "0 3px 12px #000" }}>{n.sub}</div>
          </div>
        );
      })}
      <div style={{ position: "absolute", right: 110, top: 70, opacity: ramp(t, costAt, 0.3), scale: `${1.4 - 0.4 * ramp(t, costAt, 0.3)}`, textAlign: "right" }}>
        <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 170, lineHeight: 0.9, color: L.green, textShadow: `0 0 60px ${L.green}88` }}>€0</div>
        <Tag text={costText} tone={L.green} />
      </div>
    </AbsoluteFill>
  );
};
