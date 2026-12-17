import raw from "@v2timing";
import caps from "../../public/captions/captions.json";

/** Beat times. Source: video/v2/timing.json (script agent) when it exists, else BEATS.md targets.
 *  Accepted shapes: {beats:[{id,start,end,keys?|words?}]}, [{id,start,end,...}], or {B01:{start,end,...}}.
 *  keys/words: {word: seconds} or [{word|text, t|start}]; absolute film seconds (values below the beat start are
 *  taken as relative to it). */
const FALLBACK: Record<string, [number, number]> = {
  B01: [0, 8], B02: [8, 17], B03: [17, 22], B04: [22, 30], B05: [30, 40], B06: [40, 52], B07: [52, 66], B08: [66, 80],
  B09: [80, 94], B10: [94, 114], B11: [114, 126], B12: [126, 142], B13: [142, 154], B14: [154, 165], B15: [165, 174],
};

type Beat = { start: number; end: number; keys: Record<string, number> };
const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}€%]/gu, "");

const parse = (): Record<string, Beat> => {
  const r: any = raw;
  const list: any[] = Array.isArray(r) ? r : Array.isArray(r?.beats) ? r.beats
    : r && typeof r === "object" ? Object.entries(r).filter(([k]) => /^B\d+/.test(k)).map(([id, v]: [string, any]) => ({ id, ...v })) : [];
  const out: Record<string, Beat> = {};
  for (const [id, [s, e]] of Object.entries(FALLBACK)) out[id] = { start: s, end: e, keys: {} };
  for (const b of list) {
    if (!b?.id || typeof b.start !== "number" || typeof b.end !== "number") continue;
    const keys: Record<string, number> = {};
    const src = [...(Array.isArray(b.words) ? b.words : []), ...(Array.isArray(b.key_words) ? b.key_words : [])].length ? [...(b.words ?? []), ...(b.key_words ?? [])] : b.keys ?? {};
    const add = (w: string, t: number) => { const k = norm(w); if (k && !(k in keys)) keys[k] = t < b.start ? b.start + t : t; };
    if (Array.isArray(src)) src.forEach((x: any) => add(x.word ?? x.w ?? x.text ?? "", x.t ?? x.start ?? x.time));
    else Object.entries(src).forEach(([w, t]) => typeof t === "number" && add(w, t));
    out[b.id] = { start: b.start, end: b.end, keys };
  }
  return out;
};

export const BEATS = parse();
export const fromTimingFile = Object.keys((raw as object) ?? {}).length > 0;
export const filmEnd = Math.max(...Object.values(BEATS).map((b) => b.end));

/** Seconds after the start of `scene` (a beat id) when `word` is spoken in beat `beat`; fallback = seconds into that beat. */
/** First time `word` is spoken inside beat b (captions.json has every word): exact match, else same 4-letter stem
 *  ("locks" finds "locked"). undefined when the voice never says it. */
const spoken = (b: Beat, word: string): number | undefined => {
  const w = norm(word);
  const inBeat = (caps as { text: string; startMs: number }[]).filter((x) => x.startMs / 1000 >= b.start && x.startMs / 1000 < b.end);
  const hit = inBeat.find((x) => norm(x.text) === w) ?? (w.length >= 4 ? inBeat.find((x) => norm(x.text).startsWith(w.slice(0, 4))) : undefined);
  return hit ? hit.startMs / 1000 : undefined;
};

export const kt = (scene: string, beat: string, word: string | undefined, fallback: number) => {
  const b = BEATS[beat];
  const abs = word && b.keys[norm(word)] !== undefined ? b.keys[norm(word)] : word ? spoken(b, word) ?? b.start + fallback : b.start + fallback;
  return abs - BEATS[scene].start;
};
