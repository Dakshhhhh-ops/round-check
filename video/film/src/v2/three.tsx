import React, { useMemo } from "react";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { Easing } from "remotion";

const INOUT = Easing.bezier(0.65, 0, 0.35, 1);
export type V3 = [number, number, number];
export type CamKey = { t: number; pos: V3; look: V3; fov?: number };

/** Camera along eased keyframes (seconds), with a slow handheld drift so it is never still. */
export const camAt = (t: number, keys: CamKey[], drift = 1) => {
  let i = 0;
  while (i < keys.length - 1 && t > keys[i + 1].t) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  const k = b.t === a.t ? 1 : INOUT(Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t))));
  const mix = (x: V3, y: V3) => x.map((v, j) => v + (y[j] - v) * k) as V3;
  const pos = mix(a.pos, b.pos);
  pos[0] += Math.sin(t * 0.7) * 0.06 * drift; pos[1] += Math.sin(t * 0.53 + 1) * 0.05 * drift;
  return { pos, look: mix(a.look, b.look), fov: (a.fov ?? 35) + ((b.fov ?? 35) - (a.fov ?? 35)) * k };
};

/** Sets the R3F camera every frame (camera prop only applies on mount). */
export const CamRig: React.FC<{ pos: V3; look: V3; fov: number }> = ({ pos, look, fov }) => {
  const cam = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  cam.position.set(...pos); cam.fov = fov; cam.lookAt(...look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  return null;
};

/** Same camera outside the canvas, to pin HTML labels to 3D points. */
export const useProjector = (W: number, H: number, c: { pos: V3; look: V3; fov: number }) => {
  const cam = useMemo(() => new THREE.PerspectiveCamera(35, W / H, 0.1, 200), [W, H]);
  cam.position.set(...c.pos); cam.fov = c.fov; cam.lookAt(...c.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  return (p: V3): [number, number, boolean] => {
    const q = new THREE.Vector3(...p).project(cam);
    return [((q.x + 1) / 2) * W, ((1 - q.y) / 2) * H, q.z < 1];
  };
};

const vert = `
attribute vec3 color; attribute float size; attribute float alpha;
varying vec3 vC; varying float vA;
uniform float uFocus; uniform float uScale;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  float d = -mv.z;
  float blur = clamp(abs(d - uFocus) / uFocus, 0.0, 1.2);   // depth of field: out of focus = bigger, fainter
  gl_PointSize = size * uScale * (1.0 + blur * 2.2) / d;
  vC = color; vA = alpha / (1.0 + blur * 2.5);
  gl_Position = projectionMatrix * mv;
}`;
const frag = `
varying vec3 vC; varying float vA;
void main() {
  vec2 p = gl_PointCoord - 0.5; float r = length(p);
  if (r > 0.5) discard;
  float core = smoothstep(0.5, 0.0, r);
  gl_FragColor = vec4(vC * (0.6 + core * 1.4), vA * core * core);
}`;

/** Glowing additive points; caller fills the arrays every frame (frame-driven, no useFrame). */
export const GlowPoints: React.FC<{ n: number; fill: (pos: Float32Array, col: Float32Array, size: Float32Array, alpha: Float32Array) => void; focus?: number; scale?: number }> = ({ n, fill, focus = 12, scale = 1 }) => {
  const geo = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute("size", new THREE.BufferAttribute(new Float32Array(n), 1));
    g.setAttribute("alpha", new THREE.BufferAttribute(new Float32Array(n), 1));
    return g;
  }, [n]);
  const mat = useMemo(() => new THREE.ShaderMaterial({ vertexShader: vert, fragmentShader: frag, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending, uniforms: { uFocus: { value: focus }, uScale: { value: 300 * scale } } }), []);
  mat.uniforms.uFocus.value = focus; mat.uniforms.uScale.value = 300 * scale;
  const a = (k: string) => geo.getAttribute(k) as THREE.BufferAttribute;
  fill(a("position").array as Float32Array, a("color").array as Float32Array, a("size").array as Float32Array, a("alpha").array as Float32Array);
  ["position", "color", "size", "alpha"].forEach((k) => (a(k).needsUpdate = true));
  geo.computeBoundingSphere();
  return <points geometry={geo} material={mat} frustumCulled={false} />;
};

export const hex = (c: string) => new THREE.Color(c);

/** Sample a text's filled pixels into world points (centered, `width` world units wide). */
export const sampleText = (text: string, font: string, n: number, width: number, seed = 1): [number, number][] => {
  const c = document.createElement("canvas");
  const ctx = c.getContext("2d")!;
  const size = 220;
  ctx.font = `900 ${size}px ${font}`;
  const mw = ctx.measureText(text).width;
  const tw = Math.ceil(mw) + 20;
  c.width = tw; c.height = Math.ceil(size * 1.3);
  ctx.font = `900 ${size}px ${font}`; ctx.fillStyle = "#fff"; ctx.textBaseline = "middle";
  ctx.fillText(text, 10, c.height / 2);
  const d = ctx.getImageData(0, 0, c.width, c.height).data;
  const hits: [number, number][] = [];
  for (let y = 0; y < c.height; y += 2) for (let x = 0; x < c.width; x += 2) if (d[(y * c.width + x) * 4 + 3] > 140) hits.push([x, y]);
  const k = width / mw;
  const out: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    const h = hits[Math.floor(rnd(i * 7.13 + seed) * hits.length)] ?? [tw / 2, c.height / 2];
    out.push([(h[0] - tw / 2) * k, -(h[1] - c.height / 2) * k]);
  }
  return out;
};

/** Font size (px) at which `text` in `font` 900 is `px` wide. */
export const fitFont = (text: string, font: string, px: number) => {
  const ctx = document.createElement("canvas").getContext("2d")!;
  ctx.font = `900 220px ${font}`;
  return (220 * px) / ctx.measureText(text).width;
};

export const rnd = (s: number) => { const x = Math.sin(s * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); };

/** Soft radial glow texture (shared): stands in for bloom, since there is no post-processing pass. */
let glowTex: THREE.CanvasTexture | null = null;
const glowMap = () => {
  if (glowTex) return glowTex;
  const c = document.createElement("canvas"); c.width = c.height = 256;
  const ctx = c.getContext("2d")!;
  const g = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
  g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.18, "rgba(255,255,255,.55)"); g.addColorStop(0.5, "rgba(255,255,255,.12)"); g.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = g; ctx.fillRect(0, 0, 256, 256);
  return (glowTex = new THREE.CanvasTexture(c));
};

/** Camera-facing additive halo: fake bloom around anything lit. */
export const Halo: React.FC<{ position: V3; color: string; size: number; k?: number }> = ({ position, color, size, k = 1 }) =>
  k <= 0.001 ? null : (
    <sprite position={position} scale={[size, size, 1]}>
      <spriteMaterial map={glowMap()} color={color} transparent opacity={k} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
    </sprite>
  );

/** Coloured light pool lying on the floor (additive). */
export const Pool: React.FC<{ position: V3; color: string; size: number; k?: number }> = ({ position, color, size, k = 1 }) =>
  k <= 0.001 ? null : (
    <mesh position={position} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[size, size]} />
      <meshBasicMaterial map={glowMap()} color={color} transparent opacity={k} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
    </mesh>
  );
