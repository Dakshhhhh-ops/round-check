import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import * as THREE from "three";
import { L, F, GUESS, eur, eurM } from "./look";
import { kt, BEATS } from "./timing";
import { CamRig, GlowPoints, Halo, Pool, camAt, fitFont, rnd, sampleText, useProjector, type CamKey, type V3 } from "./three";
import { MeshReflectorMaterial } from "@react-three/drei";
import { Chip, Tag, env, ramp } from "./global";

/** B01/B02 (mode "open") and B15 (mode "close"): the €20M exit as gold particles pouring through glass basins.
 *  Investor basin (preference + participation) fills first; Founder A's glass stops below her amber guess line.
 *  Heights are euros (same scale in every glass); every value from facts.json, her guess from shots.json. */
const S = F.sample;
const KM = 0.3;                       // world units per €1M
const N = 6000, DUST = 420;
const TEXT_Y = 3.4, TEXT_W = 6.6;     // camera at z 7.5, fov 35 → 6.6 units ≈ 1500 px
const FUN: V3 = [0, 2.95, 0];
const others = S.exit - S.investor_20m - S.payout_20m;
const B = {
  inv: { x: 0, y: 0, r: 1.35, h: 2.4, v: S.investor_20m, col: L.amber },
  fa: { x: -2.9, y: -3.4, r: 0.8, h: 2.8, v: S.payout_20m, col: L.green, rim: "#9FB6D6" },
  ot: { x: 2.9, y: -3.4, r: 0.95, h: 2.8, v: others, col: "#C9A55A" },
};
type BK = keyof typeof B;

const useFont = (font: string) => {
  const [ok, set] = useState(false);
  const [h] = useState(() => delayRender("font " + font));
  useEffect(() => { document.fonts.load(`900 100px ${font}`).then(() => { set(true); continueRender(h); }).catch(() => { set(true); continueRender(h); }); }, [font, h]);
  return ok;
};

export const Money3D: React.FC<{ mode: "open" | "close"; dur: number }> = ({ mode, dur }) => {
  const f = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const fontOk = useFont(L.font);
  const open = mode === "open";
  const sc = open ? "B01" : "B15";
  const t = f / fps;
  // beat-driven times (seconds into this scene)
  const tShatter = open ? kt(sc, "B01", "euros", 3.2) + 0.3 : -99;
  const tHome = open ? kt(sc, "B01", "home", 5.6) - 0.5 : -99;
  const tPour0 = tShatter + 0.7;
  const tPour1 = open ? Math.max(tPour0 + 5, kt(sc, "B02", "less", 6.2)) : -50;
  const tMid = tPour0 + 0.42 * (tPour1 - tPour0);
  const tGuess = open ? kt(sc, "B02", "guessed", 1.0) : 0.4;
  const tMaths = open ? Math.max(tGuess + 1.5, kt(sc, "B02", "less", 5.2)) : 1.2;
  const tEnd = open ? 999 : kt(sc, "B15", "signs", 4.4) + 0.4;
  const T = open ? t : t + 200;      // close: everything already settled

  const pts = useMemo(() => (fontOk ? sampleText("€20,000,000", L.font, N, TEXT_W, 3) : []), [fontOk]);
  const parts = useMemo(() => {
    const nInv = Math.round((N * S.investor_20m) / S.exit), nFa = Math.round((N * S.payout_20m) / S.exit);
    const low: BK[] = [];
    for (let j = 0; j < N - nInv; j++) low.push(j < nFa ? "fa" : "ot");
    const mix = low.map((g, j) => ({ g, k: rnd(j * 3.7 + 11) })).sort((a, b) => a.k - b.k).map((x) => x.g);
    const cnt = { inv: 0, fa: 0, ot: 0 };
    const tot = { inv: nInv, fa: nFa, ot: N - nInv - nFa };
    return Array.from({ length: N }, (_, i) => {
      const g: BK = i < nInv ? "inv" : mix[i - nInv];
      const j = cnt[g]++;
      const b = B[g];
      const lvl = (j / tot[g]) * (b.v / 1e6) * KM;
      const a = rnd(i * 1.7) * Math.PI * 2, rr = Math.sqrt(rnd(i * 2.3)) * b.r * 0.82;
      const frac = g === "inv" ? j / nInv : (i - nInv) / (N - nInv);
      return { g, slot: [b.x + Math.cos(a) * rr, b.y + 0.06 + lvl + (rnd(i * 5.1) - 0.5) * 0.06, Math.sin(a) * rr] as V3,
        rel: g === "inv" ? tPour0 + frac * (tMid - tPour0) : tMid + frac * (tPour1 - tMid),
        dir: [rnd(i * 9.1) - 0.5, rnd(i * 4.3) - 0.35, rnd(i * 6.7) - 0.5] as V3, side: g === "fa" ? -1 : 1 };
    });
  }, [tPour0, tMid, tPour1]);

  const keys: CamKey[] = open ? [
    { t: 0, pos: [0, TEXT_Y, 7.9], look: [0, TEXT_Y, 0] },
    { t: tShatter, pos: [0, TEXT_Y, 7.3], look: [0, TEXT_Y, 0] },
    { t: tShatter + 1.8, pos: [3.6, 2.6, 12.5], look: [0, 0.9, 0] },
    { t: tMid, pos: [6.5, 0.8, 14.5], look: [0, -0.7, 0] },
    { t: tGuess + 0.6, pos: [-1.6, 0.2, 12.5], look: [-1.0, -1.2, 0] },
    { t: tMaths + 0.4, pos: [-3.2, -0.8, 7.4], look: [-2.6, -1.9, 0] },
    { t: dur / fps, pos: [-3.7, -1.0, 6.3], look: [-2.9, -1.9, 0] },
  ] : [
    { t: 0, pos: [-7.5, 1.5, 10.5], look: [-1.4, -1.6, 0] },
    { t: tEnd, pos: [-4.0, -0.9, 6.4], look: [-2.9, -1.9, 0] },
    { t: dur / fps + 1, pos: [-3.4, -0.4, 9.5], look: [-2.9, -1.2, 0] },
  ];
  const cam = camAt(t, keys);
  const grid = useMemo(() => { const g = new THREE.PolarGridHelper(12, 24, 10, 96, "#3a3f8a", "#1c2150"); g.position.y = -3.41; return g; }, []);
  const proj = useProjector(W, H, cam);

  const landed = { inv: 0, fa: 0, ot: 0 };
  const fill = (pos: Float32Array, col: Float32Array, size: Float32Array, alpha: Float32Array) => {
    const gold = [1, 0.78, 0.3];
    for (let i = 0; i < N; i++) {
      const p = parts[i], p0 = pts[i] ?? [0, 0];
      const home: V3 = [p0[0], TEXT_Y + p0[1], 0];
      let x = home[0], y = home[1], z = 0, c = gold, s = 0.3, al = T < tShatter - 0.04 ? 0 : 0.95;
      const travel = 0.85, fall = p.g === "inv" ? 0.5 : 1.0;
      if (T >= tShatter) {
        const b = Math.min(1, (T - tShatter) / 0.9), e = 1 - Math.pow(1 - b, 3);
        const amp = 0.4 + rnd(i * 8.8) * 1.3;
        x = home[0] + p.dir[0] * amp * e + Math.sin(T * 1.3 + i) * 0.04;
        y = home[1] + p.dir[1] * amp * e - 0.25 * e + Math.cos(T * 1.1 + i) * 0.04;
        z = p.dir[2] * amp * 1.4 * e;
      }
      if (T >= p.rel - travel) {
        const u = Math.min(1, (T - (p.rel - travel)) / travel), q = u * u * (3 - 2 * u);
        const cx = x * 0.25, cy = Math.max(y, FUN[1]) + 0.9;
        x = (1 - q) * (1 - q) * x + 2 * (1 - q) * q * cx + q * q * FUN[0];
        y = (1 - q) * (1 - q) * y + 2 * (1 - q) * q * cy + q * q * FUN[1];
        z = (1 - q) * (1 - q) * z + q * q * FUN[2];
        s = 0.3 - 0.06 * q;
      }
      if (T >= p.rel) {
        const u = Math.min(1, (T - p.rel) / fall), sl = p.slot;
        if (p.g === "inv") {
          x = FUN[0] + (sl[0] - FUN[0]) * u; z = FUN[2] + (sl[2] - FUN[2]) * u; y = FUN[1] - (FUN[1] - sl[1]) * u * u;
        } else {
          const rim: V3 = [p.side * (B.inv.r + 0.05), B.inv.y + B.inv.h + 0.05, 0.2];
          if (u < 0.3) { const v = u / 0.3; x = FUN[0] + (rim[0] - FUN[0]) * v; y = FUN[1] + (rim[1] - FUN[1]) * v + Math.sin(v * Math.PI) * 0.25; z = rim[2] * v; }
          else { const v = (u - 0.3) / 0.7; x = rim[0] + (sl[0] - rim[0]) * (1 - (1 - v) * (1 - v)); y = rim[1] - (rim[1] - sl[1]) * v * v; z = rim[2] + (sl[2] - rim[2]) * v; }
        }
        if (u >= 1) {
          landed[p.g]++;
          c = p.g === "inv" ? [1, 0.66, 0.12] : p.g === "fa" ? [0.24, 1, 0.56] : [0.62, 0.55, 0.38];
          s = 0.22; al = p.g === "ot" ? 0.45 : 0.85;
          y += Math.sin(T * 2 + i) * 0.01;
        }
      }
      pos[i * 3] = x; pos[i * 3 + 1] = y; pos[i * 3 + 2] = z;
      col[i * 3] = c[0]; col[i * 3 + 1] = c[1]; col[i * 3 + 2] = c[2];
      size[i] = s; alpha[i] = al;
    }
    for (let d = 0; d < DUST; d++) {
      const i = N + d;
      pos[i * 3] = (rnd(d * 3.1) - 0.5) * 34; pos[i * 3 + 1] = (rnd(d * 5.7) - 0.5) * 18 + Math.sin(t * 0.3 + d) * 0.3 + ((t * 0.12 + rnd(d)) % 1) * 0.6;
      pos[i * 3 + 2] = -6 - rnd(d * 7.9) * 18;
      const hue = rnd(d * 2.2);   // warm gold, cyan, violet bokeh
      const dc = hue > 0.6 ? [1, 0.7, 0.25] : hue > 0.3 ? [0.18, 0.9, 1] : [0.49, 0.36, 1];
      col[i * 3] = dc[0]; col[i * 3 + 1] = dc[1]; col[i * 3 + 2] = dc[2];
      size[i] = 0.5 + rnd(d) * 1.1; alpha[i] = 0.3;
    }
  };

  const level = (g: BK) => (landed[g] / Math.max(1, parts.filter((p) => p.g === g).length)) * (B[g].v / 1e6) * KM;
  // run the fill once here so the liquid levels below match the particles of this frame
  const bufs = useMemo(() => [new Float32Array((N + DUST) * 3), new Float32Array((N + DUST) * 3), new Float32Array(N + DUST), new Float32Array(N + DUST)] as const, []);
  if (pts.length) fill(...bufs);
  const lv = { inv: level("inv"), fa: level("fa"), ot: level("ot") };
  const lowA = Math.min(1, lv.fa / 1.2);

  const guessY = B.fa.y + (GUESS.payout_20m / 1e6) * KM, mathsY = B.fa.y + (S.payout_20m / 1e6) * KM;
  const guessK = ramp(f, tGuess * fps, 18), mathsK = ramp(f, tMaths * fps, 18);
  const gap = GUESS.payout_20m - S.payout_20m;
  const [tx, ty] = [W / 2, H / 2];
  const slam = open ? ramp(f, 0.25 * fps, 9) : 0;
  const textA = open ? (t < tShatter ? slam : 0) : 0;
  const flash = open ? env(f, tShatter * fps, tShatter * fps + 12, 2, 10) : 0;
  const shake = open && t > 0.25 && t < 0.55 ? Math.sin(f * 7) * 10 * (1 - (t - 0.25) / 0.3) : 0;
  const lbl = (p: V3, a: number, title: string, sub: string, tone: string, align: "left" | "right" | "center" = "center") => {
    const [x, y] = proj(p);
    return <div style={{ position: "absolute", left: x, top: y, translate: align === "center" ? "-50% -100%" : align === "left" ? "0 -50%" : "-100% -50%",
      opacity: a, textAlign: align === "right" ? "right" : align === "left" ? "left" : "center", whiteSpace: "nowrap" }}>
      <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 52, letterSpacing: 1, color: tone, textShadow: `0 0 24px ${tone}aa` }}>{title}</div>
      {sub && <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 32, color: L.steel }}>{sub}</div>}
    </div>;
  };
  const lowK = ramp(f, (tMid + 0.3) * fps, 15) * env(f, 0, (open ? 99999 : tEnd * fps), 1, 12);
  const invK = ramp(f, Math.max(tShatter + 1.4, BEATS.B02.start - BEATS.B01.start + 1.3) * fps, 15) * (open ? 1 - ramp(f, (tGuess + 0.2) * fps, 12) : 0);

  return (
    <AbsoluteFill>
      <ThreeCanvas width={W} height={H} camera={{ fov: 35, position: cam.pos, near: 0.1, far: 200 }} flat gl={{ antialias: true, alpha: true }}>
        <CamRig {...cam} />
        <fog attach="fog" args={["#0B0D24", 16, 42]} />
        <ambientLight intensity={0.3} />
        <pointLight position={[0, 3, 3]} intensity={45} color={L.amber} />
        <pointLight position={[-3, -1, 3]} intensity={30 * (0.4 + 0.6 * lowA)} color={L.green} />
        <pointLight position={[4, 6, -4]} intensity={30} color={L.cyan} />
        <pointLight position={[-6, 4, -5]} intensity={30} color={L.violet} />
        {/* light pools + halos: fake bloom over each glass, scaled by what has landed */}
        <Pool position={[B.inv.x, -3.39, 0]} color={L.amber} size={9} k={0.25 + 0.45 * Math.min(1, lv.inv / 1.2)} />
        <Pool position={[B.fa.x, -3.39, 0]} color={L.green} size={6.5} k={0.15 + 0.6 * Math.min(1, lv.fa / 1.2)} />
        <Pool position={[B.ot.x, -3.39, 0]} color="#C9A55A" size={6} k={0.1 + 0.25 * Math.min(1, lv.ot / 1.2)} />
        {lv.inv > 0.05 && <Halo position={[B.inv.x, B.inv.y + lv.inv, 0]} color={L.amber} size={6} k={0.45} />}
        {lv.fa > 0.05 && <Halo position={[B.fa.x, B.fa.y + lv.fa, 0]} color={L.green} size={4.5} k={0.5} />}
        {(Object.keys(B) as BK[]).map((k) => <Basin key={k} {...B[k]} level={lv[k]} glow={k === "inv" ? 1 : k === "fa" ? 0.9 : 0.35} />)}
        {/* guess line (amber) and maths line (green) on Founder A's glass */}
        <Ring x={B.fa.x} y={guessY} r={B.fa.r + 0.07} color={L.amber} k={guessK} />
        <Ring x={B.fa.x} y={mathsY} r={B.fa.r + 0.05} color={L.green} k={mathsK} />
        <mesh position={[0, -3.42, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <circleGeometry args={[40, 64]} />
          <MeshReflectorMaterial resolution={512} blur={[260, 70]} mixBlur={0.8} mixStrength={20} mirror={0.85} roughness={0.45} metalness={0.4} color="#12153a" depthScale={0} />
        </mesh>
        <primitive object={grid} />
        {pts.length > 0 && <GlowPoints n={N + DUST} focus={open && t < tShatter + 1 ? 7.4 : 11} fill={(a, b, c, d) => { a.set(bufs[0]); b.set(bufs[1]); c.set(bufs[2]); d.set(bufs[3]); }} />}
      </ThreeCanvas>

      {/* the number, slammed in as crisp type, then it shatters into the particles */}
      {open && textA > 0 && fontOk && (
        <div style={{ position: "absolute", left: tx, top: ty, translate: `calc(-50% + ${shake}px) -50%`, scale: `${1 + (1 - slam) * 0.7}`, opacity: textA,
          fontFamily: L.font, fontWeight: 900, fontSize: fitFont("€20,000,000", L.font, TEXT_W * (H / (2 * 7.9 * Math.tan((17.5 * Math.PI) / 180)))),
          lineHeight: 1, whiteSpace: "nowrap", color: L.gold, textShadow: `0 0 60px ${L.amber}aa, 0 0 140px ${L.amber}55` }}>€20,000,000</div>
      )}
      {open && <AbsoluteFill style={{ background: `radial-gradient(50% 40% at 50% 50%, ${L.gold}, transparent 70%)`, opacity: flash * 0.7, mixBlendMode: "screen" }} />}
      {open && (
        <div style={{ position: "absolute", left: 0, right: 0, top: 60, textAlign: "center", opacity: env(f, tHome * fps, (BEATS.B02.start + 1.2 - BEATS.B01.start) * fps, 8, 12),
          scale: `${1.04 - 0.04 * ramp(f, tHome * fps, 20)}`, fontFamily: L.font, fontWeight: 900, fontSize: 128, letterSpacing: -3, color: L.ink,
          textShadow: "0 0 30px #000, 0 8px 40px rgba(0,0,0,.95)" }}>What do you <span style={{ color: L.amber }}>take home?</span></div>
      )}
      {open && <div style={{ position: "absolute", left: 96, top: 64, opacity: ramp(f, 0.4 * fps, 12) * (1 - ramp(f, tHome * fps, 10)) }}>
        <Tag text={`exit · ${F.company} · synthetic`} tone={L.amber} /></div>}

      {lbl([B.inv.x, B.inv.y + B.inv.h + 0.5, 0], invK, "INVESTOR", `${S.liq_pref}x preference + participation`, L.amber)}
      {lbl(open ? [B.fa.x, B.fa.y - 0.15, 1.0] : [B.fa.x - B.fa.r - 0.25, B.fa.y + 1.2, 0], lowK * (open ? 1 - ramp(f, (tMaths + 0.2) * fps, 10) : 1), "FOUNDER A", `owns ${S.founder_after_pct}% fully diluted`, L.green, open ? "center" : "right")}
      {lbl([B.ot.x, B.ot.y - 0.15, 1.0], lowK * 0.8 * (open ? 1 - ramp(f, (tGuess + 0.2) * fps, 10) : 1), "EVERYONE ELSE", "", L.steel, "center")}

      {/* her guess vs the maths */}
      <div style={{ position: "absolute", right: 110, top: 130, display: "flex", flexDirection: "column", gap: 26, alignItems: "flex-end",
        opacity: open ? 1 : 1 - ramp(f, tEnd * fps, 12) }}>
        <Chip k={guessK} label="her guess" value={eurM(GUESS.payout_20m)} tone={L.amber} size={110} />
        <Chip k={mathsK} label="the terms say" value={eurM(S.payout_20m)} tone={L.green} size={110} />
        <div style={{ opacity: ramp(f, (tMaths + 0.6) * fps, 12), fontFamily: L.mono, fontWeight: 700, fontSize: 44, color: L.red, textShadow: `0 0 20px ${L.red}88` }}>
          {"−" + eur(gap)} at a {eurM(S.exit)} exit</div>
      </div>

      {!open && <EndCard k={ramp(f, tEnd * fps, 18)} f={f - tEnd * fps} />}
    </AbsoluteFill>
  );
};

const Basin: React.FC<{ x: number; y: number; r: number; h: number; col: string; rim?: string; level: number; glow: number }> = ({ x, y, r, h, col, rim, level, glow }) => (
  <group position={[x, y, 0]}>
    <mesh position={[0, h / 2, 0]}>
      <cylinderGeometry args={[r, r * 0.92, h, 64, 1, true]} />
      <meshPhysicalMaterial color="#b8d4ff" emissive={col} emissiveIntensity={0.08} transparent opacity={0.16} roughness={0.05} metalness={0.3} side={THREE.DoubleSide} depthWrite={false} />
    </mesh>
    <mesh position={[0, h, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[r, 0.03, 12, 96]} /><meshBasicMaterial color={rim ?? col} toneMapped={false} transparent opacity={rim ? 0.7 : 0.6 + 0.4 * glow} /></mesh>
    <mesh position={[0, 0.01, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[r * 0.92, 0.02, 12, 96]} /><meshBasicMaterial color="#9fb6d6" transparent opacity={0.5} /></mesh>
    {level > 0.01 && (
      <mesh position={[0, level / 2 + 0.02, 0]}>
        <cylinderGeometry args={[r * 0.9, r * 0.88, level, 64]} />
        <meshStandardMaterial color={col} emissive={col} emissiveIntensity={0.6 * glow + 0.2} transparent opacity={0.4} depthWrite={false} />
      </mesh>
    )}
    {level > 0.01 && (
      <mesh position={[0, level + 0.025, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[r * 0.9, 64]} />
        <meshBasicMaterial color={col} toneMapped={false} transparent opacity={0.35 + 0.4 * glow} blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
    )}
  </group>
);

const Ring: React.FC<{ x: number; y: number; r: number; color: string; k: number }> = ({ x, y, r, color, k }) =>
  k <= 0 ? null : (
    <mesh position={[x, y, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[0.6 + 0.4 * k, 0.6 + 0.4 * k, 1]}>
      <torusGeometry args={[r, 0.035, 12, 96, Math.PI * 2 * k]} />
      <meshBasicMaterial color={color} />
    </mesh>
  );

export const EndCard: React.FC<{ k: number; f: number }> = ({ k, f }) => {
  if (k <= 0) return null;
  const r = (d: number) => ramp(f, d, 14);
  return (
    <AbsoluteFill style={{ background: `rgba(4,5,9,${0.78 * k})`, justifyContent: "center", alignItems: "center", flexDirection: "column", gap: 30 }}>
      <div style={{ fontFamily: L.font, fontWeight: 900, fontSize: 190, letterSpacing: -6, lineHeight: 0.9, color: L.ink, opacity: r(0),
        scale: `${1.06 - 0.06 * r(0)}`, textShadow: `0 0 80px ${L.amber}55` }}>ROUND <span style={{ color: L.amber }}>CHECK</span></div>
      <div style={{ fontFamily: L.font, fontWeight: 700, fontSize: 56, color: L.green, opacity: r(8), textShadow: `0 0 30px ${L.green}66` }}>Check the round before you sign.</div>
      <div style={{ fontFamily: L.mono, fontWeight: 700, fontSize: 46, color: L.ink, opacity: r(16), marginTop: 26 }}>github.com/Dakshhhhh-ops/round-check</div>
      <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 32, color: L.steel, opacity: r(22) }}>synthetic data · not legal or financial advice</div>
    </AbsoluteFill>
  );
};
