import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { MeshReflectorMaterial, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { L } from "./look";
import { kt } from "./timing";
import { CamRig, GlowPoints, Halo, Pool, camAt, rnd, useProjector, type V3 } from "./three";
import { Tag, ramp } from "./global";

/** B12 "Under the hood": the read pipeline as glowing slabs on a rail (free model → quote check → follow-up →
 *  founder → plain-Python maths), then the what-if loop (plan → verify → repair → confirm → tools) as a ring.
 *  Each slab lights on the word that names it; packets travel lit rails; "€0" lands last. */
type Node = { label: string; sub: string; color: "amber" | "green" | "steel"; word?: string };
export type PipelineProps = { dur: number; rail: Node[]; loop: Node[]; costWord?: string; costText: string };
// steel nodes are the model's steps: cyan (model) / amber (her) / green (verified maths)
const C = (c: string) => (c === "green" ? L.green : c === "amber" ? L.amber : L.cyan);
const dark = (c: string) => "#" + new THREE.Color(c).multiplyScalar(0.12).getHexString();
const FLOOR = -4.8, TR = 6, DUST = 260;
const CYAN = new THREE.Color(L.cyan), VIOLET = new THREE.Color(L.violet);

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
    { t: 0, pos: [-11, 0.4, 7.5], look: [-6.5, 1.6, 0], fov: 40 },
    { t: railAt[0] + 0.8, pos: [-9.5, 2.4, 6.5], look: [-6.3, 1.4, 0] },
    { t: railAt[rail.length - 1], pos: [7.5, 2.8, 6.8], look: [5.5, 1.3, 0] },
    { t: mid + 0.9, pos: [2.2, 0.4, 13.8], look: [0, -2.2, 0] },
    { t: D, pos: [-1.8, -0.4, 12.8], look: [0, -2.3, 0] },
  ]);
  const proj = useProjector(W, H, cam);
  const lit = (a: number) => ramp(t, a, 0.35);

  const railCurve = useMemo(() => new THREE.CatmullRomCurve3(railPos.map((p) => new THREE.Vector3(...p))), []);
  const loopCurve = useMemo(() => new THREE.CatmullRomCurve3(loopPos.map((p) => new THREE.Vector3(...p)), true), []);
  const railTube = useMemo(() => new THREE.TubeGeometry(railCurve, 200, 0.05, 10, false), [railCurve]);
  const loopTube = useMemo(() => new THREE.TubeGeometry(loopCurve, 200, 0.05, 10, true), [loopCurve]);
  const drop = useMemo(() => new THREE.TubeGeometry(new THREE.CatmullRomCurve3([new THREE.Vector3(...railPos[rail.length - 2]), new THREE.Vector3(2, -0.6, 0), new THREE.Vector3(...loopPos[0])]), 80, 0.04, 8, false), []);
  const v = new THREE.Vector3();
  const NP = 432;
  const edges = useMemo(() => new THREE.EdgesGeometry(new THREE.BoxGeometry(2.5, 0.6, 1.7)), []);
  const railCol = useMemo(() => rail.map((n) => new THREE.Color(C(n.color))), []);
  const loopCol = useMemo(() => loop.map((n) => new THREE.Color(C(n.color))), []);
  const railDim = 1 - 0.85 * ramp(t, mid, 0.6);
  const nodes = [...rail.map((n, i) => ({ n, p: railPos[i], a: railAt[i], rail: true })), ...loop.map((n, i) => ({ n, p: loopPos[i], a: loopAt[i], rail: false }))];

  return (
    <AbsoluteFill>
      <ThreeCanvas width={W} height={H} camera={{ fov: 35, position: cam.pos }} flat gl={{ antialias: true, alpha: true }}>
        <CamRig {...cam} />
        <fog attach="fog" args={["#0B0D24", 16, 40]} />
        <ambientLight intensity={0.25} />
        <directionalLight position={[-6, 8, 6]} intensity={1.6} color={L.cyan} />
        <directionalLight position={[8, 4, -6]} intensity={1.4} color={L.violet} />
        <pointLight position={[0, -1, 4]} intensity={40 * lit(loopAt[0])} color={L.green} distance={12} />
        {/* glossy floor: reflects every lit slab and packet */}
        <mesh position={[0, FLOOR, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[80, 60]} />
          <MeshReflectorMaterial resolution={512} blur={[300, 80]} mixBlur={0.9} mixStrength={9} mirror={0.7} roughness={0.6} metalness={0.5} color="#0a0c1e" depthScale={0} />
        </mesh>
        <gridHelper args={[60, 60, "#2a2f6a", "#151a3c"]} position={[0, FLOOR + 0.01, 0]} />
        <mesh geometry={railTube}><meshBasicMaterial color={L.cyan} toneMapped={false} transparent opacity={(0.15 + 0.45 * lit(railAt[1])) * railDim} /></mesh>
        <mesh geometry={loopTube}><meshBasicMaterial color={L.green} toneMapped={false} transparent opacity={0.12 + 0.5 * lit(loopAt[0])} /></mesh>
        <mesh geometry={drop}><meshBasicMaterial color={L.cyan} toneMapped={false} transparent opacity={0.1 + 0.6 * lit(loopAt[0])} /></mesh>
        {nodes.map(({ n, p, a, rail: onRail }, i) => {
          const dim = onRail ? railDim : 1;
          const k = lit(a) * dim, hit = t > a ? Math.max(0, 1 - (t - a) / 0.6) : 0, pulse = 1 + 0.25 * hit;
          const c = C(n.color);
          return (
            <group key={i}>
              <group position={p} scale={[pulse, pulse, pulse]}>
                <RoundedBox args={[2.3, 0.42, 1.5]} radius={0.12} smoothness={4}>
                  <meshStandardMaterial color={dark(c)} emissive={c} emissiveIntensity={0.05 + 0.28 * k} metalness={0.85} roughness={0.22} />
                </RoundedBox>
                {/* lit top screen + glowing edge */}
                <mesh position={[0, 0.215, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[2.0, 1.2]} /><meshBasicMaterial color={c} toneMapped={false} transparent opacity={0.08 + 0.85 * k} blending={THREE.AdditiveBlending} depthWrite={false} /></mesh>
                <lineSegments geometry={edges}><lineBasicMaterial color={c} toneMapped={false} transparent opacity={0.25 + 0.75 * k} /></lineSegments>
                <pointLight position={[0, 0.9, 0.6]} intensity={14 * k + 30 * hit} color={c} distance={6} />
              </group>
              <Halo position={[p[0], p[1] + 0.1, p[2] + 0.2]} color={c} size={4.2 + 3 * hit} k={0.55 * k + 0.5 * hit} />
              <Pool position={[p[0], FLOOR + 0.03, p[2]]} color={c} size={onRail ? 7 : 5} k={0.5 * k} />
            </group>
          );
        })}
        <GlowPoints n={NP + DUST} focus={12} scale={1.2} fill={(pos, col, size, al) => {
          for (let j = 0; j < NP; j++) {
            const onLoop = j >= NP / 2, jj = j % (NP / 2), head = Math.floor(jj / TR), tr = jj % TR, nh = NP / 2 / TR;
            const u = ((((t * (onLoop ? 0.16 : 0.12) + head / nh) % 1) - tr * 0.007) + 1) % 1;
            const reach = onLoop ? lit(loopAt[loop.length - 1]) : Math.max(0, (t - railAt[0]) / Math.max(0.1, railAt[rail.length - 1] - railAt[0]));
            (onLoop ? loopCurve : railCurve).getPointAt(u, v);
            pos[j * 3] = v.x; pos[j * 3 + 1] = v.y; pos[j * 3 + 2] = v.z;
            const cc = onLoop ? loopCol[Math.round(u * loop.length) % loop.length] : railCol[Math.round(u * (rail.length - 1))];
            const w = tr === 0 ? 0.65 : 0.15; // white-hot heads so packets read against the lit tube
            col[j * 3] = cc.r + (1 - cc.r) * w; col[j * 3 + 1] = cc.g + (1 - cc.g) * w; col[j * 3 + 2] = cc.b + (1 - cc.b) * w;
            size[j] = (tr === 0 ? 1.3 : 0.75) * (1 - tr / TR); al[j] = (onLoop ? reach * lit(loopAt[0]) : (u <= reach ? 1 : 0) * railDim) * (1 - tr / TR);
          }
          for (let d = 0; d < DUST; d++) {
            const i = NP + d;
            pos[i * 3] = (rnd(d * 3.1) - 0.5) * 36; pos[i * 3 + 1] = FLOOR + rnd(d * 5.7) * 14 + ((t * 0.15 + rnd(d)) % 1) * 0.8; pos[i * 3 + 2] = -14 + rnd(d * 7.9) * 22;
            const cc = d % 3 === 0 ? VIOLET : CYAN;
            col[i * 3] = cc.r; col[i * 3 + 1] = cc.g; col[i * 3 + 2] = cc.b;
            size[i] = 0.3 + rnd(d) * 0.6; al[i] = 0.3;
          }
        }} />
      </ThreeCanvas>

      <div style={{ position: "absolute", left: 96, top: 60, opacity: ramp(f, 0, 12) }}>
        <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 34, letterSpacing: 5, color: L.cyan, textShadow: `0 0 18px ${L.cyan}88` }}>UNDER THE HOOD</div>
        <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 84, color: L.ink, letterSpacing: -2, lineHeight: 1 }}>
          {t < mid ? "Models read. Code checks." : "The what-if loop"}</div>
      </div>
      {[...rail.map((n, i) => ({ n, p: railPos[i], a: railAt[i], up: false })), ...loop.map((n, i) => ({ n, p: loopPos[i], a: loopAt[i], up: loopPos[i][1] > LC[1] }))].map(({ n, p, a, up }, i) => {
        const [x, y, vis] = proj([p[0], p[1] + (up ? 0.45 : -0.4), p[2]]);
        const k = ramp(t, a, 0.3) * Math.min(1, Math.max(0, (y - 250) / 90)); // never run into the title block
        if (!vis || k <= 0 || x < -200 || x > W + 200 || (i < rail.length && t > mid)) return null;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y, translate: up ? "-50% -100%" : "-50% 0", opacity: k, textAlign: "center", whiteSpace: "nowrap" }}>
            <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 54, color: C(n.color), textShadow: `0 0 28px ${C(n.color)}cc, 0 0 60px ${C(n.color)}55, 0 4px 14px #000` }}>{n.label}</div>
            <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 34, color: L.ink, textShadow: "0 0 10px #000, 0 3px 12px #000" }}>{n.sub}</div>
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
