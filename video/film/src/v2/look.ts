import { loadFont as interTight } from "@remotion/google-fonts/InterTight";
import { loadFont as mono } from "@remotion/google-fonts/IBMPlexMono";
import facts from "../../public/facts.json";
import shots from "../../../shots.json";

const display = interTight("normal", { weights: ["700", "800", "900"], subsets: ["latin"] });
const code = mono("normal", { weights: ["500", "700"], subsets: ["latin"] });

/** v2 look (BEATS.md): near-black, amber = her guess / warnings, green = verified / money that reaches her. */
export const L = {
  bg: "#05060F",
  ink: "#F4F1EA",
  steel: "#8FA3B8",
  amber: "#FFB020",
  green: "#3DFF8F",
  red: "#FF4D4D",
  gold: "#FFC94D",
  cyan: "#2EE6FF",
  violet: "#7C5CFF",
  font: display.fontFamily,
  mono: code.fontFamily,
};

export const F = facts as any;
/** The founder's three guesses are capture inputs (shots.json _guesses), not results. */
export const GUESS = (shots as any)._guesses as { dilution_pts: number; payout_20m: number; runway_months: number };

/** €6,677,419 -> "€6.68M"; 600000 -> "€600k" */
export const eurM = (v: number, cur = "€") =>
  v >= 1e6 ? `${cur}${(v / 1e6).toFixed(v % 1e6 === 0 ? 0 : v % 1e5 === 0 ? 1 : 2)}M` : v >= 1e3 ? `${cur}${Math.round(v / 1e3)}k` : `${cur}${v}`;
export const eur = (v: number) => "€" + Math.round(v).toLocaleString("en-US");
export const pct = (v: number) => `${Math.round(v * 100)}%`;

/** "{sample.payout_20m}" -> value from facts.json; unknown keys throw so nothing is ever typed by hand. */
export const tpl = (x: string) =>
  x.replace(/\{([\w.]+)(\|(\w+))?\}/g, (_, k: string, __: string, fmt?: string) => {
    const v = k.split(".").reduce<any>((o, key) => o?.[key], facts);
    if (v === undefined) throw new Error(`facts.json has no ${k}`);
    return fmt === "pct" ? pct(v) : fmt === "m" ? eurM(v) : fmt === "eur" ? eur(v) : String(v);
  });
