import React from "react";
import { AbsoluteFill, Easing, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, eurM } from "./look";
import { kt } from "./timing";
import { Sheet, Stamp, Tag, ramp } from "./global";

/** B04: the real case as an ink bar chart on a sheet. The $60M sale is drawn as an empty bar, the preference stack
 *  fills it in ink, "Common: $0" lands as a red stamp. Figures from facts.json "trados" (CRV-sourced README paragraph). */
const BX = 190, BY = 520, BW = 1540, BH = 120;   // the bar, in frame px
const ink = (k: number) => ({ pathLength: 1, strokeDasharray: 1, strokeDashoffset: 1 - k });

export const Trados: React.FC<{ dur: number }> = ({ dur }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tr = F.trados as undefined | { sale_usd: number; preference_usd: number; common_usd: number };
  const b = kt("B04", "B04", "$60M", 1.75) * fps, c = kt("B04", "B04", "nothing", 7.75) * fps;
  const p0 = b + 2.1 * fps;                              // "The preferred holders were paid first."
  const usd = (v: number) => eurM(v, "$");
  const count = ramp(f, 0.3 * fps, b - 0.3 * fps, Easing.out(Easing.cubic));
  const box = ramp(f, b, 0.8 * fps);
  const fill = ramp(f, p0, 2.6 * fps, Easing.inOut(Easing.quad));
  const prefK = ramp(f, p0, 0.4 * fps);
  const pref = tr ? tr.preference_usd / tr.sale_usd : 0;
  const push = 1 + 0.04 * (f / dur);
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ scale: `${push}`, transformOrigin: "50% 55%" }}>
        <Sheet x={120} y={170} w={1680} h={740} k={ramp(f, 0, 0.5 * fps)} />
        {!tr ? <div style={{ position: "absolute", left: 190, top: 300, fontFamily: L.mono, fontSize: 48, color: L.red }}>facts.json has no "trados" yet (run video/facts.py)</div> : <>
          <div style={{ position: "absolute", left: BX, top: 220 }}>
            <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 30, letterSpacing: 4, color: L.steel, opacity: ramp(f, 0.2 * fps, 8) }}>TRADOS · SALE PRICE</div>
            <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 170, lineHeight: 1, letterSpacing: -4, color: L.ink, opacity: ramp(f, 0.3 * fps, 8) }}>
              {usd(Math.round((tr.sale_usd * count) / 1e6) * 1e6)}</div>
          </div>
          <div style={{ position: "absolute", right: 1920 - BX - BW, top: 240, textAlign: "right", opacity: prefK, translate: `0 ${(1 - prefK) * 12}px` }}>
            <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 30, letterSpacing: 4, color: L.steel }}>PAID FIRST · PREFERENCE STACK</div>
            <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: 110, lineHeight: 1.05, color: L.navy }}>{usd(Math.round((tr.preference_usd * fill) / 1e5) * 1e5)}</div>
          </div>
          <svg width={1920} height={1080} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
            <defs>
              <pattern id="hatch" width={14} height={14} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <rect width={14} height={14} fill={L.navy} opacity={0.82} />
                <line x1={0} y1={0} x2={0} y2={14} stroke={L.sheet} strokeWidth={2} opacity={0.35} />
              </pattern>
            </defs>
            {/* the whole sale: an empty ink box */}
            <rect x={BX} y={BY} width={BW} height={BH} fill="none" stroke={L.ink} strokeWidth={3} {...ink(box)} />
            {/* preference stack fills it, left to right */}
            <rect x={BX + 3} y={BY + 3} width={Math.max(0, (BW - 6) * pref * fill)} height={BH - 6} fill="url(#hatch)" />
            <line x1={BX + BW * pref * fill} x2={BX + BW * pref * fill} y1={BY - 14} y2={BY + BH + 14} stroke={L.navy} strokeWidth={3} opacity={prefK} />
            {/* axis */}
            {[0, 1 / 3, 2 / 3, 1].map((q, i) => (
              <g key={i} opacity={ramp(f, b + 0.5 * fps + i * 3, 8)}>
                <line x1={BX + BW * q} x2={BX + BW * q} y1={BY + BH + 8} y2={BY + BH + 26} stroke={L.rule} strokeWidth={2} />
                <text x={BX + BW * q} y={BY + BH + 64} textAnchor={i === 0 ? "start" : i === 3 ? "end" : "middle"} fontFamily={L.mono} fontSize={28} fill={L.steel}>
                  {usd((tr.sale_usd * q))}</text>
              </g>
            ))}
            {/* bracket over the stack: who is paid first */}
            <path d={`M ${BX} ${BY - 24} V ${BY - 40} H ${BX + BW * pref} V ${BY - 24}`} stroke={L.navy} strokeWidth={3} fill="none" {...ink(ramp(f, p0 + 2.4 * fps, 0.6 * fps))} />
          </svg>
          <div style={{ position: "absolute", left: BX + 30, top: BY + 34, fontFamily: L.font, fontWeight: 600, fontSize: 46, color: L.sheet, opacity: ramp(f, p0 + 0.8 * fps, 10) }}>
            preferred holders, paid first</div>
          <div style={{ position: "absolute", left: BX, top: BY + BH + 110, fontFamily: L.serif, fontStyle: "italic", fontSize: 44, color: L.steel,
            opacity: ramp(f, c - 0.6 * fps, 10) }}>and what reached the common holders:</div>
          <Stamp text={`COMMON: ${usd(tr.common_usd)}`} at={Math.round(c)} x={1380} y={BY + BH + 150} size={0.72} rotate={-6} seed={5} />
        </>}
      </AbsoluteFill>
      <div style={{ position: "absolute", left: 96, top: 64, opacity: ramp(f, 0, 10) }}>
        <Tag text="real case · Trados · source: CRV, liquidation preference" tone={L.amber} /></div>
    </AbsoluteFill>
  );
};
