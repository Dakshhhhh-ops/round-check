import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { L, F, GUESS, eur, eurM } from "./look";
import { kt } from "./timing";
import { Chip, Ground, Sheet, Tag, ramp } from "./global";

/** B01/B02 (mode "open") and B15 (mode "close"): the €20M exit written large, then an ink waterfall ledger where the
 *  money runs down the rows (investors' preference first, then the rest). Founder A's row fills to her real payout,
 *  her amber guess sits beside it and the gap is marked in red. Every value from facts.json, her guess from shots.json. */
const S = F.sample;
const others = S.exit - S.investor_20m - S.payout_20m;
const gap = GUESS.payout_20m - S.payout_20m;
const SX = 120, SY = 200, SW = 1180, SH = 700;     // the ledger sheet
const BX = 640, BW = 560;                           // bar track = the whole exit
const TX = 600;                                     // the ink trunk the money runs down
const px = (v: number) => (v / S.exit) * BW;
const ROWS = [
  { y: 450, title: "Investors", sub: `${S.liq_pref}x preference + participation`, v: S.investor_20m, tone: L.ink },
  { y: 610, title: "Founder A", sub: `owns ${S.founder_after_pct}% fully diluted`, v: S.payout_20m, tone: L.green },
  { y: 770, title: "Everyone else", sub: "rest of the cap table", v: others, tone: L.steel },
];
const ink = (k: number) => ({ pathLength: 1, strokeDasharray: 1, strokeDashoffset: 1 - k });
const IO = Easing.inOut(Easing.quad);

export const Money3D: React.FC<{ mode: "open" | "close"; dur: number }> = ({ mode, dur }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const open = mode === "open";
  const t = f / fps;
  const s = (sec: number) => sec * fps;
  // beat-driven times (seconds into this scene)
  const tFig = open ? kt("B01", "B01", "€20M", 2.04) : -99;
  const tAsk = tFig + 2.1;
  const tMove = open ? Math.max(tAsk + 1.6, 6.0) : -99;
  const tInv = tMove + 1.1;
  const tGuess = open ? kt("B01", "B02", "€7.5M", 3.05) : -99;
  const tPay = open ? kt("B01", "B02", "€6.68M", 6.76) : kt("B15", "B15", "€6.68M", 0.7);
  const tRest = open ? Math.min(tInv + 2.2, tPay - 2.5) : -99;
  const tGap = open ? tPay + 0.6 : -99;
  const tEnd = open ? 999 : kt("B15", "B15", "knows", 4.2) + 0.5; // the end card needs ~3 s: it carries the repo and the disclaimer

  // the figure: counts up to €20,000,000 on the word, then moves up into the ledger header
  const cnt = ramp(f, s(0.5), s(tFig - 0.5), Easing.out(Easing.cubic));
  const m = open ? ramp(f, s(tMove), s(0.9)) : 1;
  const fig = open ? eur(Math.round((S.exit * cnt) / 1e4) * 1e4) : eur(S.exit);
  const sheetK = open ? ramp(f, s(tMove + 0.2), s(0.7)) : 1;
  const ask = open ? ramp(f, s(tAsk), s(0.4)) * (1 - ramp(f, s(tMove - 0.2), s(0.4))) : 0;

  // ledger fills: investors' preference first, then the rest lands on the spoken payout
  const u1 = open ? ramp(f, s(tInv), s(1.8)) : 1;
  const u2 = open ? ramp(f, s(tRest), s(tPay - tRest), IO) : 1;
  const fills = [u1, u2, u2];
  const trunk1 = open ? ramp(f, s(tInv - 0.4), s(0.5)) : 1, trunk2 = open ? ramp(f, s(tRest - 0.4), s(0.6)) : 1;
  const rowK = (i: number) => (open ? ramp(f, s(tMove + 0.5 + i * 0.15), s(0.4)) : 1);
  const guessK = open ? ramp(f, s(tGuess), s(0.4)) : 1;
  const payK = ramp(f, s(tPay), s(0.4));
  const gapK = open ? ramp(f, s(tGap), s(0.5)) : 1;
  const strike = open ? ramp(f, s(tGap), s(0.4)) : 1;

  // camera: slow constant push; at the payout it leans in on her row
  const push = 1 + 0.03 * (f / dur) + (open ? 0.09 * ramp(f, s(tPay - 0.5), s(3.5), IO) : 0.02 * ramp(f, 0, s(tEnd), IO));
  const fa = ROWS[1];
  const gx = BX + px(GUESS.payout_20m), pxEnd = BX + px(S.payout_20m);
  const endK = open ? 0 : ramp(f, s(tEnd), s(0.6));

  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ scale: `${push}`, transformOrigin: open && t < tMove ? "50% 45%" : `${pxEnd}px ${fa.y}px` }}>
        <Sheet x={SX} y={SY} w={SW} h={SH} k={sheetK} />
        {/* the ink: header rule, trunk, branches into each row, scale ticks, her guess and the gap */}
        <svg width={1920} height={1080} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
          <path d={`M ${SX + 50} 368 H ${SX + SW - 50}`} stroke={L.ink} strokeWidth={2} fill="none" {...ink(ramp(f, s(tMove + 0.4), s(0.6)))} />
          <path d={`M ${TX} 380 V ${ROWS[0].y} H ${BX - 6}`} stroke={L.ink} strokeWidth={3} fill="none" {...ink(trunk1)} />
          <path d={`M ${TX} ${ROWS[0].y} V ${ROWS[2].y} H ${BX - 6} M ${TX} ${fa.y} H ${BX - 6}`} stroke={L.ink} strokeWidth={3} fill="none" {...ink(trunk2)} />
          {ROWS.map((r, i) => (
            <g key={i} opacity={rowK(i)}>
              <line x1={BX} x2={BX + BW} y1={r.y + 26} y2={r.y + 26} stroke={L.rule} strokeWidth={1.5} strokeDasharray="4 8" />
              <line x1={BX + BW} x2={BX + BW} y1={r.y + 18} y2={r.y + 34} stroke={L.rule} strokeWidth={1.5} />
              <rect x={BX} y={r.y - 22} width={px(r.v) * fills[i]} height={44} fill={r.tone} opacity={i === 2 ? 0.55 : 0.9} />
              <path d={`M ${BX - 16} ${r.y - 8} L ${BX - 4} ${r.y} L ${BX - 16} ${r.y + 8}`} stroke={L.ink} strokeWidth={3} fill="none" opacity={i ? trunk2 : trunk1} />
            </g>
          ))}
          <g opacity={guessK}>
            <path d={`M ${gx} ${fa.y - 44} L ${gx + 2} ${fa.y + 44}`} stroke={L.amber} strokeWidth={4} strokeLinecap="round" fill="none" {...ink(guessK)} />
          </g>
          <g opacity={gapK}>
            <path d={`M ${pxEnd} ${fa.y + 34} V ${fa.y + 46} H ${gx} V ${fa.y + 34}`} stroke={L.red} strokeWidth={3} fill="none" {...ink(gapK)} />
          </g>
        </svg>

        {/* ledger header: the figure lands here */}
        <div style={{ position: "absolute", left: interpolate(m, [0, 1], [960, SX + 52]), top: interpolate(m, [0, 1], [400, SY + 40]),
          translate: `${-50 * (1 - m)}% 0`, textAlign: m < 0.5 ? "center" : "left", whiteSpace: "nowrap" }}>
          <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: interpolate(m, [0, 1], [34, 28]), letterSpacing: 4, color: L.steel,
            opacity: ramp(f, s(0.3), s(0.4)) }}>SALE PRICE</div>
          <div style={{ fontFamily: L.mono, fontWeight: 500, fontSize: interpolate(m, [0, 1], [190, 76]), lineHeight: 1.02, letterSpacing: -2,
            color: L.ink, opacity: open ? ramp(f, s(0.4), s(0.3)) : 1 }}>{fig}</div>
          {open && m < 1 && (
            <svg width={1300} height={20} style={{ display: "block", margin: "6px auto 0", opacity: 1 - m }}>
              <path d="M 10 10 C 400 4, 900 16, 1290 8" stroke={L.navy} strokeWidth={5} strokeLinecap="round" fill="none" {...ink(ramp(f, s(tFig), s(0.6)))} />
            </svg>
          )}
        </div>
        <div style={{ position: "absolute", right: 1920 - SX - SW + 52, top: SY + 92, fontFamily: L.mono, fontSize: 28, color: L.steel, opacity: sheetK }}>
          paid out in this order ↓</div>
        <div style={{ position: "absolute", left: 0, right: 0, top: 690, textAlign: "center", opacity: ask, translate: `0 ${(1 - ask) * 12}px`,
          fontFamily: L.serif, fontSize: 84, color: L.ink }}>What do you <span style={{ color: L.navy, fontStyle: "italic" }}>take home?</span></div>

        {ROWS.map((r, i) => (
          <React.Fragment key={i}>
            <div style={{ position: "absolute", left: SX + 52, top: r.y - 44, opacity: rowK(i), translate: `0 ${(1 - rowK(i)) * 12}px` }}>
              <div style={{ fontFamily: L.font, fontWeight: 600, fontSize: 46, lineHeight: 1.05, color: i === 1 ? L.green : L.ink }}>{r.title}</div>
              <div style={{ fontFamily: L.mono, fontSize: 26, lineHeight: 1.2, color: L.steel, maxWidth: 400 }}>{r.sub}</div>
            </div>
            <div style={{ position: "absolute", right: 1920 - SX - SW + 40, top: r.y - 30, fontFamily: L.mono, fontWeight: 500, fontSize: 44,
              color: r.tone, opacity: rowK(i) * (fills[i] > 0 ? 1 : 0) }}>{eurM(Math.round((r.v * fills[i]) / 1e4) * 1e4)}</div>
          </React.Fragment>
        ))}
        <div style={{ position: "absolute", left: gx - 6, top: fa.y - 92, opacity: guessK, fontFamily: L.serif, fontStyle: "italic", fontSize: 32,
          color: L.amber, whiteSpace: "nowrap" }}>her guess</div>
        <div style={{ position: "absolute", left: pxEnd - 30, top: fa.y + 52, opacity: gapK, fontFamily: L.mono, fontWeight: 500, fontSize: 30, color: L.red }}>
          {"−" + eur(gap)}</div>

        {/* right margin: her guess against what the terms pay */}
        <div style={{ position: "absolute", left: 1370, top: 250, display: "flex", flexDirection: "column", gap: 30, alignItems: "flex-start" }}>
          <div style={{ position: "relative" }}>
            <Chip k={guessK} label="her guess" value={eurM(GUESS.payout_20m)} tone={L.amber} size={96} />
            <svg width={340} height={80} style={{ position: "absolute", left: 10, top: 60, overflow: "visible" }}>
              <path d="M 6 50 C 100 40, 220 30, 320 18" stroke={L.red} strokeWidth={6} strokeLinecap="round" fill="none" {...ink(strike)} />
            </svg>
          </div>
          <Chip k={payK} label="her terms pay" value={eurM(S.payout_20m)} tone={L.green} size={open ? 96 : 108} />
          <div style={{ opacity: gapK, translate: `0 ${(1 - gapK) * 12}px`, fontFamily: L.mono, fontWeight: 500, fontSize: 44, color: L.red }}>
            {"−" + eur(gap)}
            <div style={{ fontFamily: L.serif, fontStyle: "italic", fontSize: 32, color: L.steel, maxWidth: 420 }}>less than she guessed, at a {eurM(S.exit)} sale</div>
          </div>
        </div>
      </AbsoluteFill>
      <div style={{ position: "absolute", left: 96, top: 64, opacity: ramp(f, s(0.2), s(0.4)) * (1 - endK) }}>
        <Tag text={`sale · ${F.company} · made up`} tone={L.amber} /></div>

      {!open && <EndCard k={endK} f={f - s(tEnd)} />}
    </AbsoluteFill>
  );
};

/** End card after the Ulysses one: the name on paper, a navy rule, the serif claim, the repo in a mono box. */
export const EndCard: React.FC<{ k: number; f: number }> = ({ k, f }) => {
  if (k <= 0) return null;
  const r = (d: number) => ramp(f, d, 14);
  const rise = (d: number): React.CSSProperties => ({ opacity: r(d), translate: `0 ${(1 - r(d)) * 12}px` });
  return (
    <AbsoluteFill style={{ opacity: k }}>
      <Ground />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "column", paddingBottom: 60 }}>
        <div style={{ fontFamily: L.serif, fontWeight: 600, fontSize: 168, letterSpacing: -3, lineHeight: 1, color: L.ink,
          clipPath: `inset(-20% ${(1 - ramp(f, 4, 20)) * 100}% -20% 0)` }}>Round Check</div>
        <svg width={900} height={30} style={{ marginTop: 18 }}>
          <path d="M 20 15 H 880" stroke={L.navy} strokeWidth={4} fill="none" {...ink(ramp(f, 12, 18))} />
          <circle cx={450} cy={15} r={8} fill={L.sheet} stroke={L.navy} strokeWidth={4} opacity={r(22)} />
        </svg>
        <div style={{ ...rise(20), marginTop: 18, fontFamily: L.serif, fontSize: 60, color: L.steel }}>
          Check the round <span style={{ color: L.navy }}>before</span> you sign.</div>
        <div style={{ ...rise(32), marginTop: 50, fontFamily: L.mono, fontWeight: 500, fontSize: 44, color: L.ink, background: L.sheet,
          border: `2px solid ${L.ink}`, padding: "12px 30px" }}>round-check.onrender.com</div>
        <div style={{ ...rise(40), marginTop: 26, fontFamily: L.mono, fontSize: 30, color: L.steel }}>github.com/Dakshhhhh-ops/round-check · made-up company · not legal or financial advice</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
