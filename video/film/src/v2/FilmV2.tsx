import React, { useLayoutEffect, useRef } from "react";
import { AbsoluteFill, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import filmJson from "../../film.json";
import { BEATS, filmEnd } from "./timing";
import { L, tpl } from "./look";
import { Captions, FilmLayer, Ground, ramp } from "./global";
import { rnd } from "./three";
import { Money3D } from "./Money3D";
import { Title } from "./Title";
import { Trados } from "./Trados";
import { FootageFrame } from "./FootageFrame";
import { Pipeline3D } from "./Pipeline3D";
import { ProofCells } from "./ProofCells";
import { Recap } from "./Recap";

/** v2 film: scenes from film.json, each spanning one or more beats; times from v2/timing.json (else BEATS.md).
 *  Transitions: "pour" (signature: a sheet of gold particles sweeps across and the next scene is behind it),
 *  "whip" (fast push + blur + flash), "cut". */
type SceneDef = { id: string; beats: string[]; type: string; out?: "pour" | "whip" | "cut"; [k: string]: any };
const film = filmJson as unknown as { fps: number; captions?: string; previewAudio?: string; scenes: SceneDef[] };
const WIPE = 27;

export const v2Frames = (fps: number) => Math.round(filmEnd * fps);

const Body: React.FC<{ s: SceneDef; dur: number }> = ({ s, dur }) => {
  const deep = (v: any): any => typeof v === "string" ? tpl(v) : Array.isArray(v) ? v.map(deep) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, deep(x)])) : v;
  const p = { ...deep(s), dur } as any;
  switch (s.type) {
    case "money": return <Money3D mode={s.mode} dur={dur} />;
    case "title": return <Title dur={dur} sub={s.sub} />;
    case "trados": return <Trados dur={dur} />;
    case "footage": return <FootageFrame {...p} shot={s.beats[0]} />;
    case "pipeline": return <Pipeline3D {...p} />;
    case "proof": return <ProofCells {...p} />;
    case "recap": return <Recap {...p} />;
    default: return null;
  }
};

/** The pour wipe: gold particle sheet sweeping left → right; the incoming scene is revealed behind its front. */
const front = (p: number, y: number, W: number, H: number) => (-0.3 + 1.6 * p) * W - (y / H) * 0.3 * W;
const PourOverlay: React.FC<{ p: number }> = ({ p }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const { width: W, height: H } = useVideoConfig();
  useLayoutEffect(() => {
    const c = ref.current!.getContext("2d")!;
    c.clearRect(0, 0, W, H);
    if (p <= 0 || p >= 1) return;
    c.globalCompositeOperation = "lighter";
    const band = c.createLinearGradient(front(p, 0, W, H) - 260, 0, front(p, 0, W, H) + 80, 0);
    band.addColorStop(0, "rgba(255,176,32,0)"); band.addColorStop(0.75, "rgba(255,190,70,.45)"); band.addColorStop(1, "rgba(255,230,160,0)");
    c.fillStyle = band;
    c.beginPath(); c.moveTo(front(p, 0, W, H) - 300, 0); c.lineTo(front(p, 0, W, H) + 80, 0); c.lineTo(front(p, H, W, H) + 80, H); c.lineTo(front(p, H, W, H) - 300, H); c.fill();
    for (let i = 0; i < 1600; i++) {
      const y0 = rnd(i * 1.3) * H, y = (y0 + p * 420 * (0.5 + rnd(i * 2.9))) % H;
      const x = front(p, y, W, H) - Math.pow(rnd(i * 4.1), 2) * 420 + 40;
      const r = 1.5 + rnd(i * 6.3) * 6;
      const g = c.createRadialGradient(x, y, 0, x, y, r * 2.4);
      g.addColorStop(0, "rgba(255,236,170,1)"); g.addColorStop(0.35, "rgba(255,190,60,.8)"); g.addColorStop(1, "rgba(255,150,20,0)");
      c.fillStyle = g; c.beginPath(); c.arc(x, y, r * 2.4, 0, Math.PI * 2); c.fill();
    }
  }, [p, W, H]);
  return <canvas ref={ref} width={W} height={H} style={{ position: "absolute", inset: 0 }} />;
};

const Enter: React.FC<{ how?: string; children: React.ReactNode }> = ({ how, children }) => {
  const f = useCurrentFrame();
  const { width: W, height: H } = useVideoConfig();
  if (how === "pour" && f < WIPE) {
    // signature transition: a red-pen rule draws across the page, then the next sheet slides up under it
    const draw = ramp(f, 0, WIPE * 0.55), k = ramp(f, WIPE * 0.25, WIPE * 0.75), gone = ramp(f, WIPE * 0.6, WIPE * 0.4);
    return <AbsoluteFill>
      <AbsoluteFill style={{ opacity: k, translate: `0 ${(1 - k) * 40}px` }}>{children}</AbsoluteFill>
      <svg width={W} height={H} style={{ position: "absolute", inset: 0, opacity: 1 - gone }}>
        <path d={`M ${-20} ${H * 0.52} C ${W * 0.3} ${H * 0.5}, ${W * 0.6} ${H * 0.545}, ${W + 20} ${H * 0.51}`} fill="none" stroke={L.red}
          strokeWidth={7} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
      </svg>
    </AbsoluteFill>;
  }
  if (how === "whip" && f < 10) {
    const k = ramp(f, 0, 10);
    return <AbsoluteFill style={{ opacity: k, translate: `0 ${(1 - k) * 24}px` }}>{children}</AbsoluteFill>;
  }
  return <AbsoluteFill>{children}</AbsoluteFill>;
};

export const FilmV2: React.FC = () => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: L.bg }}>
      <Ground />
      <AbsoluteFill>
      {film.scenes.map((s, i) => {
        const a = BEATS[s.beats[0]].start, b = BEATS[s.beats[s.beats.length - 1]].end;
        const dur = Math.round((b - a) * fps);
        const tail = s.out === "pour" && i < film.scenes.length - 1 ? WIPE : 0;
        return (
          <Sequence key={s.id} from={Math.round(a * fps)} durationInFrames={dur + tail} name={`${s.id} · ${s.beats.join("+")} · ${s.type}`}>
            <Enter how={i > 0 ? film.scenes[i - 1].out : undefined}>
              {s.type !== "money" && s.type !== "title" && s.type !== "pipeline" && <Ground tint={s.type === "proof" ? L.green : L.navy} />}
              <Body s={s} dur={dur} />
            </Enter>
          </Sequence>
        );
      })}
      </AbsoluteFill>
      <FilmLayer />
      {film.captions && <Captions file={film.captions} />}
      {film.previewAudio && <Audio src={staticFile(film.previewAudio)} />}
    </AbsoluteFill>
  );
};
