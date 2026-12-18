import React, { useEffect, useState } from "react";
import { AbsoluteFill, Sequence, Easing, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Video } from "@remotion/media";
import { L } from "./look";
import { kt } from "./timing";
import { Chip, Tag, Stamp, Sheet, ramp } from "./global";

/** Product shots: the real app, recorded by capture.py, on one white sheet that stays put from scene to scene.
 *  The film is cut into slots, one per `focus` beat: each slot plays the take from that beat's time, and the camera
 *  travels from where the last slot left it to this beat's element box (raw/<take>.events.json). It never resets to the
 *  top of the page unless the slot asks for `wide`. How the element is pointed at is chosen per slot (`mark`), so no device
 *  repeats back to back. */
type Box = { x: number; y: number; w: number; h: number };
type Ev = { t: number; beat: string; box?: Box };
type Focus = {
  beat: string; word?: string; lead?: number; rate?: number;
  maxY?: number; // never show the page below this y (take px)
  box?: Box; // frame this part of the page instead of the captured box
  wide?: boolean; // the top of the page at full column width, not the box
  mark?: "ring" | "spot" | "bar"; // outline, dimmed surroundings, margin bar; none = the pointer or the typing does it
};
export type FootageProps = {
  take: string; shot: string; dur: number; t0: number;
  prev?: { take: string; focus: Focus[] }; // the footage scene before this one, when the sheet continues
  focus: Focus[];
  provenance: string; what: string;
  bg?: string; // page colour behind the take when it is not the app's own (phone take)
  chips?: { label: string; value: string; tone?: "amber" | "green" | "red" | "steel"; word?: string; at?: number }[];
  special?: "lock";
  specialWord?: string;
};
const APP_BG = "#fdfbf8"; // the app's page colour
const VW = 1920, VH = 1200; // capture.py records 1920x1200 (16:10)
const tone = (t?: string) => (t === "green" ? L.green : t === "red" ? L.red : t === "steel" ? L.steel : L.amber);

const useTake = (take: string) => {
  const [ev, setEv] = useState<Ev[] | null | undefined>(undefined);
  const [h] = useState(() => delayRender("take " + take));
  useEffect(() => {
    Promise.all([fetch(staticFile(`captures/${take}.events.json`)), fetch(staticFile(`captures/${take}.mp4`), { method: "HEAD" })])
      .then(async ([e, v]) => (e.ok && v.ok ? setEv(await e.json()) : setEv(null)))
      .catch(() => setEv(null))
      .finally(() => continueRender(h));
  }, [take, h]);
  return ev;
};


const SX = 64, SY = 112;
type Cam = { S: number; px: number; py: number };
/** Where the camera rests on a slot: the box as large as it fits (never cropped), or the whole page. */
const rest = (box: Box | undefined, wide: boolean | undefined, vw: number, vh: number): Cam => {
  const s0 = Math.min(vw / VW, vh / VH);
  const b = wide ? { x: 178, y: 0, w: 1563, h: 700 } : box ?? { x: VW * 0.2, y: VH * 0.18, w: VW * 0.6, h: VH * 0.45 };
  const fit = Math.min((vw * 0.9) / b.w, (vh * 0.86) / b.h);
  return { S: Math.max(s0, Math.min(fit, 1.5)), px: b.x + b.w / 2, py: b.y + b.h / 2 };
};
const find = (ev: Ev[] | null | undefined, beat: string) => ev?.find((y) => y.beat === beat) ?? ev?.find((y) => y.beat.startsWith(beat));
const CREEP = 0.03; // a resting camera still leans in a little
const DISSOLVE = 2; // frames: longer leaves two layers of text on top of each other
const IO = Easing.inOut(Easing.cubic);

export const FootageFrame: React.FC<FootageProps> = (p) => {
  const f = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const ev = useTake(p.take), prevEv = useTake(p.prev?.take ?? p.take);
  const live = Array.isArray(ev);
  const at = (word: string | undefined, fb: number) => kt(p.shot, p.shot, word, fb);
  const n = p.focus.length, D = p.dur / fps;
  const starts = p.focus.map((x, i) => (i === 0 ? 0 : Math.max(0.8 * i, Math.min(D - 1, at(x.word, (D * i) / n)))));
  const slots = p.focus.map((x, i) => {
    const e = live ? find(ev, x.beat) : undefined;
    return { ...x, a: starts[i], b: i < n - 1 ? starts[i + 1] : D, src: e ? Math.max(0, e.t - (x.lead ?? 0.8)) : 0, box: x.box ?? e?.box, found: !!e };
  });
  const t = f / fps, T = p.t0 + t; // T: film time, so the drift runs on across scenes
  const si = Math.max(0, slots.reduce((k, s, i) => (t >= s.a ? i : k), 0));
  const s = slots[si];
  const ts = t - s.a;

  // the sheet: full width; bottom ~150 px kept for captions
  const SW = W - 64 - SX, SH = H - SY - 150, vw = SW, vh = SH;

  // camera: from the last resting place to this one, longer journeys take longer
  const camOf = (i: number): Cam => rest(slots[i].box, slots[i].wide, vw, vh);
  const last = p.prev?.focus[p.prev.focus.length - 1];
  const prevCam = last ? rest(last.box ?? find(prevEv, last.beat)?.box, last.wide, vw, vh) : undefined;
  const to = camOf(si), from0 = si > 0 ? camOf(si - 1) : prevCam;
  const from = from0 ? { ...from0, S: from0.S * (1 + CREEP) } : to;
  const trip = 0.9 + 0.5 * Math.abs(Math.log(to.S / from.S)) + Math.hypot(to.px - from.px, to.py - from.py) / 2200;
  const k = ramp(ts, 0, trip, IO);
  const S = from.S * Math.pow((to.S * (1 + CREEP * Math.min(1, ts / Math.max(1, s.b - s.a)))) / from.S, k);
  const px = from.px + (to.px - from.px) * k + Math.sin(T * 0.35) * 8, py = from.py + (to.py - from.py) * k + Math.cos(T * 0.3) * 5;
  const place = (c: number, v: number, size: number) => (size * S > v ? Math.min(0, Math.max(v - size * S, v / 2 - c * S)) : (v - size * S) / 2);
  const tx = place(px, vw, VW), ty = Math.max(place(py, vh, VH), s.maxY ? vh - s.maxY * S : -Infinity);

  const markK = s.box && s.mark ? ramp(ts, trip * 0.8, 0.7) * (1 - ramp(ts, s.b - s.a - 0.35, 0.35)) : 0;
  const pad = 12;
  const R = { x: tx + (s.box?.x ?? 0) * S - pad, y: ty + (s.box?.y ?? 0) * S - pad, w: (s.box?.w ?? 0) * S + pad * 2, h: (s.box?.h ?? 0) * S + pad * 2 };
  const speed = s.rate ?? 1; // label only while a compressed slot plays

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill>
        <Sheet x={SX} y={SY} w={SW} h={SH}>
          <div style={{ position: "absolute", left: 0, top: 0, width: vw, height: vh, overflow: "hidden", background: p.bg ?? APP_BG }}>
            <div style={{ position: "absolute", left: 0, top: 0, width: VW, height: VH, transformOrigin: "0 0", transform: `translate(${tx}px, ${ty}px) scale(${S})` }}>
              {live ? slots.map((x, i) => (
                <Sequence key={i} from={Math.round(x.a * fps)} durationInFrames={Math.max(1, Math.round((x.b - x.a) * fps)) + (i < n - 1 ? DISSOLVE : 45)} layout="none">
                  <Video src={staticFile(`captures/${p.take}.mp4`)} trimBefore={Math.round(x.src * fps)} playbackRate={x.rate ?? 1} muted
                    style={{ position: "absolute", left: 0, top: 0, width: VW, height: VH, display: "block", opacity: i ? ramp(f, Math.round(x.a * fps), DISSOLVE, (z) => z) : 1 }} />
                </Sequence>
              )) : <StandIn f={f} what={p.what} />}
            </div>
            {/* soft edges: text cut by the frame reads as a scrolled page, not a cropped heading */}
            {["top", "bottom"].filter((e) => !p.bg && (e === "bottom" || ty < -1)).map((e) => <div key={e} style={{ position: "absolute", left: 0, right: 0, [e]: 0, height: 56, background: `linear-gradient(to ${e === "top" ? "bottom" : "top"}, ${APP_BG} 35%, transparent)` }} />)}
            {markK > 0 && (
              <svg width={vw} height={vh} style={{ position: "absolute", left: 0, top: 0 }}>
                {s.mark === "spot" && <path fillRule="evenodd" fill={APP_BG} opacity={0.72 * markK}
                  d={`M0 0H${vw}V${vh}H0Z M${R.x} ${R.y}V${R.y + R.h}H${R.x + R.w}V${R.y}Z`} />}
                {s.mark === "ring" && <rect x={R.x} y={R.y} width={R.w} height={R.h} rx={8} fill="none" stroke={L.navy} strokeWidth={3.5}
                  pathLength={1} strokeDasharray={`${markK} 1`} />}
                {s.mark === "bar" && <rect x={R.x - 12} y={R.y + pad} width={7} height={(R.h - pad * 2) * markK} fill={L.amber} />}
              </svg>
            )}
          </div>
        </Sheet>
      </AbsoluteFill>

      <div style={{ position: "absolute", left: 52, top: 36, display: "flex", gap: 12, alignItems: "flex-start" }}>
        <Tag text={live ? p.provenance : "stand-in · footage arrives from capture"} tone={live ? L.amber : L.red} k={p.prev ? 1 : ramp(f, 12, 14)} />
        {live && speed > 1.05 && <Tag text={`sped up ${speed}x`} tone={L.amber} />}
        {live && slots.some((x) => !x.found) && <Tag text={`beat missing in take: ${slots.filter((x) => !x.found).map((x) => x.beat).join(", ")}`} tone={L.red} />}
      </div>
      {/* a figure the app does not show, on the empty right side of the page */}
      {p.chips?.map((c, i) => <div key={i} style={{ position: "absolute", right: 150, top: 300 + i * 190 }}>
        <Chip k={ramp(f, (c.at ?? at(c.word, 2 + i * 2)) * fps, 12)} label={c.label} value={c.value} tone={tone(c.tone)} size={110} /></div>)}
      {p.special === "lock" && <Stamp text="LOCKED" sub="guesses first" at={Math.round(at(p.specialWord, 6) * fps) + 8} x={SX + SW * 0.72} y={SY + 330} size={0.62} color={L.amber} rotate={-6} seed={6} />}
    </AbsoluteFill>
  );
};

/** Designed stand-in until capture lands: pale app skeleton on white, labelled. */
const StandIn: React.FC<{ f: number; what: string }> = ({ f, what }) => (
  <AbsoluteFill style={{ background: "#fff", padding: 80 }}>
    {[0, 1, 2, 3, 4].map((i) => (
      <div key={i} style={{ height: i === 0 ? 70 : 120, width: i === 0 ? "45%" : `${92 - i * 9}%`, marginBottom: 34,
        background: L.paper, border: `1px solid ${L.hairline}`, opacity: 0.6 + 0.4 * ramp(f, i * 6, 12) }} />
    ))}
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column", gap: 24 }}>
      <div style={{ fontFamily: L.font, fontWeight: 600, fontSize: 84, color: L.amber }}>footage arrives from capture</div>
      <div style={{ fontFamily: L.mono, fontSize: 40, color: L.ink, maxWidth: 1400, textAlign: "center" }}>{what}</div>
    </AbsoluteFill>
  </AbsoluteFill>
);

