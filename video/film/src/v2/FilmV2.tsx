import React from "react";
import { AbsoluteFill, Easing, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import filmJson from "../../film.json";
import { BEATS, filmEnd } from "./timing";
import { L, tpl } from "./look";
import { Captions, FilmLayer, Ground, ramp } from "./global";
import { Money3D } from "./Money3D";
import { Title } from "./Title";
import { Trados } from "./Trados";
import { FootageFrame } from "./FootageFrame";
import { Pipeline3D } from "./Pipeline3D";
import { ProofCells } from "./ProofCells";

/** v2 film: scenes from film.json, each spanning one or more beats; times from v2/timing.json (else BEATS.md).
 *  One paper world: a single Ground lies behind every scene and the camera moves across it. `out` names the move:
 *  "stay" (the app sheet is the same sheet, its page changes), "right" / "down" (the camera travels to the next sheet),
 *  "through" (leans into the sheet), "fade", "pen" (signature: a red-pen rule, the next sheet rises under it). */
type Move = "stay" | "right" | "down" | "through" | "fade" | "pen";
type SceneDef = { id: string; beats: string[]; type: string; out?: Move; [k: string]: any };
const film = filmJson as unknown as { fps: number; captions?: string; previewAudio?: string; scenes: SceneDef[] };
const LEN: Record<Move, number> = { stay: 2, right: 38, down: 34, through: 26, fade: 22, pen: 27 };
const IO = Easing.inOut(Easing.cubic);

export const v2Frames = (fps: number) => Math.round(filmEnd * fps);

const Body: React.FC<{ s: SceneDef; dur: number; t0: number; prev?: SceneDef }> = ({ s, dur, t0, prev }) => {
  const deep = (v: any): any => typeof v === "string" ? tpl(v) : Array.isArray(v) ? v.map(deep) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, deep(x)])) : v;
  const p = { ...deep(s), dur } as any;
  switch (s.type) {
    case "money": return <Money3D mode={s.mode} dur={dur} />;
    case "title": return <Title dur={dur} sub={s.sub} />;
    case "trados": return <Trados dur={dur} />;
    case "footage": return <FootageFrame {...p} shot={s.beats[0]} t0={t0} prev={prev?.out === "stay" ? prev : undefined} />;
    case "pipeline": return <Pipeline3D {...p} />;
    case "proof": return <ProofCells {...p} />;
    default: return null;
  }
};

/** Moves a scene in (`how` = the previous scene's out) and out again over the shared ground. */
const Travel: React.FC<{ how?: Move; out?: Move; dur: number; children: React.ReactNode }> = ({ how, out, dur, children }) => {
  const f = useCurrentFrame();
  const { width: W, height: H } = useVideoConfig();
  const a = how ? ramp(f, 0, LEN[how], IO) : 1, z = out ? ramp(f, dur, LEN[out], IO) : 0;
  const st: React.CSSProperties = { opacity: 1 };
  if (a < 1) {
    if (how === "right") st.translate = `${(1 - a) * W}px 0`;
    if (how === "down") st.translate = `0 ${(1 - a) * H}px`;
    if (how === "through") { st.opacity = a; st.scale = `${0.9 + 0.1 * a}`; }
    if (how === "fade" || how === "stay") st.opacity = a;
    if (how === "pen") { const k = ramp(f, LEN.pen * 0.25, LEN.pen * 0.75); st.opacity = k; st.translate = `0 ${(1 - k) * 40}px`; }
  } else if (z > 0) {
    if (out === "right") st.translate = `${-z * W}px 0`;
    if (out === "down") st.translate = `0 ${-z * H}px`;
    if (out === "through") { st.opacity = 1 - z; st.scale = `${1 + 0.25 * z}`; }
    if (out === "fade") st.opacity = 1 - z;
    if (out === "pen") st.opacity = 1 - ramp(f, dur + LEN.pen * 0.2, LEN.pen * 0.5);
  }
  return <>
    <AbsoluteFill style={st}>{children}</AbsoluteFill>
    {how === "pen" && f < LEN.pen && (
      <svg width={W} height={H} style={{ position: "absolute", inset: 0, opacity: 1 - ramp(f, LEN.pen * 0.6, LEN.pen * 0.4) }}>
        <path d={`M ${-20} ${H * 0.52} C ${W * 0.3} ${H * 0.5}, ${W * 0.6} ${H * 0.545}, ${W + 20} ${H * 0.51}`} fill="none" stroke={L.red}
          strokeWidth={7} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ramp(f, 0, LEN.pen * 0.55)} />
      </svg>
    )}
  </>;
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
        const next = film.scenes[i + 1], prev = film.scenes[i - 1];
        return (
          <Sequence key={s.id} from={Math.round(a * fps)} durationInFrames={dur + (next && s.out ? LEN[s.out] : 0)} name={`${s.id} · ${s.beats.join("+")} · ${s.type}`}>
            <Travel how={prev?.out} out={next ? s.out : undefined} dur={dur}>
              <Body s={s} dur={dur} t0={a} prev={prev} />
            </Travel>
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
