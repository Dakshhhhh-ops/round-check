import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";
import facts from "../../public/facts.json";
import shots from "../../../shots.json";

// v3 look (paper ledger, after the Ulysses film): IBM Plex Sans Condensed display, Source Serif 4 for quotes and
// story lines, IBM Plex Mono for numbers and provenance. OFL fonts in public/fonts, loaded offline.
const faces = [
  { family: "Plex Cond", file: "ibm-plex-sans-condensed-latin-500-normal.woff2", weight: "500" },
  { family: "Plex Cond", file: "ibm-plex-sans-condensed-latin-600-normal.woff2", weight: "600" },
  { family: "Plex Mono", file: "ibm-plex-mono-latin-400-normal.woff2", weight: "400" },
  { family: "Plex Mono", file: "ibm-plex-mono-latin-500-normal.woff2", weight: "500" },
  { family: "Source Serif", file: "source-serif-4-latin-opsz-normal.woff2", weight: "200 900" },
];
for (const f of faces) loadFont({ family: f.family, url: staticFile(`fonts/${f.file}`), weight: f.weight, format: "woff2" }).catch(() => undefined);

/** The app's own palette (web/frontend/src/styles.css). Navy = the product's own blue and "checked by code";
 *  amber-brown = her guesses / her decisions; green = verified money that reaches her; red ink = refusals, stamps.
 *  Old v2 key names are kept so every scene still compiles: bg/ink/steel/amber/green/red/gold/cyan/violet. */
export const L = {
  paper: "#F6F3EC",
  sheet: "#FDFCF9",
  hairline: "#E5E0D5",
  rule: "#8C8574",
  bg: "#F6F3EC",
  ink: "#1C2024",
  steel: "#59616A",
  navy: "#1F4E8C",
  amber: "#9A4F00",
  green: "#1E6B3A",
  red: "#A3361F",
  gold: "#9A4F00",
  cyan: "#1F4E8C",
  violet: "#CFCAB9",
  font: `"Plex Cond", "Arial Narrow", sans-serif`,
  serif: `"Source Serif", Georgia, serif`,
  mono: `"Plex Mono", Consolas, monospace`,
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
