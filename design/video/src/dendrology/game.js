// The battle as the trailer shows it: the frames that record.py kept, and art read straight out of the ROM.
import { image } from "../lib/assets.js";
import { lerp, ramp } from "../lib/ease.js";
import { COLOR } from "../lib/theme.js";
import { card } from "../lib/type.js";
import { FPS } from "../timeline.js";

export const BATTLE = "/playtest_environments/pl/playglutamate/dendrology_battle";
export const TASKS = `${BATTLE}/derived_tasks`;
const RECORDED = "/design/video/out/dendrology";
const [WIDE, HIGH] = [240, 160];

async function get(url, hint = "") {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} is missing. ${hint}`);
  return response;
}

/**
 * A recorded rollout. `views[n]` is the state after `n` steps, `at(step, frame)` turns a step's own frame count into
 * a frame of the whole run, and `need(duration, frameAt)` loads the pictures that `frameAt(seconds)` will ask for.
 */
export async function run(name) {
  const index = await (await get(`${RECORDED}/${name}/index.json`, "Run src/dendrology/record.py first.")).json();
  const pictures = new Map();
  const last = index.frames.length - 1;
  const number = (frame) => index.frames[Math.min(last, Math.max(0, Math.floor(frame)))];
  return {
    ...index,
    at: (step, frame = 0) => (step < index.starts.length ? index.starts[step] : last) + frame,
    /** How many steps had been taken when `frame` was drawn. */
    taken: (frame) => index.starts.filter((start) => start <= frame).length,
    async need(duration, frameAt) {
      const wanted = new Set();
      for (let i = 0; i <= Math.ceil(duration * FPS); i++) wanted.add(number(frameAt(i / FPS)));
      await Promise.all([...wanted].filter((n) => !pictures.has(n)).map(async (n) => {
        pictures.set(n, await image(`${RECORDED}/${name}/${String(n).padStart(4, "0")}.png`));
      }));
    },
    picture: (frameAt, t) => pictures.get(number(frameAt(Math.round(t * FPS) / FPS))),
  };
}

/** A function of time through `[seconds, frame]` marks, straight between them. */
export const pace = (marks) => (t) => {
  const next = marks.findIndex(([time]) => time > t);
  if (next === 0) return marks[0][1];
  if (next < 0) return marks.at(-1)[1];
  const [[t0, f0], [t1, f1]] = [marks[next - 1], marks[next]];
  return lerp(f0, f1, ramp(t, t0, t1));
};

/**
 * Marks for `pace` that fast-forward through a battle: still pictures of the menu at the start of `count` turns, spread
 * from turn `first` to `last`. Running the film through instead would flicker.
 */
export function rush(one, [first, last], [from, to], count) {
  return Array.from({ length: count }, (_, i) => {
    const turn = Math.round(lerp(first, last, i / (count - 1)));
    const frame = one.at(one.views.findIndex((view) => view.turn === turn), -1);
    const start = lerp(from, to, i / count);
    return [[start, frame], [lerp(from, to, (i + 1) / count) - 1e-4, frame]];
  }).flat();
}

let big;

/**
 * One picture of the game with hard pixels, on a floating white card. The height follows from the width.
 * `edge` colours the card's rim, for a result. `dim` from 0 to 1 fades the picture towards white.
 */
export function screen(ctx, picture, x, y, width, { edge = "#fff", dim = 0, rim = 12 } = {}) {
  const height = (width * HIGH) / WIDE;
  card(ctx, x - rim, y - rim, width + 2 * rim, height + 2 * rim, null, { radius: 24, fill: edge });
  ctx.save();
  ctx.imageSmoothingEnabled = false;
  if (width % WIDE) {
    // Enlarged eight times first, so that pixels stay square and equal at any size.
    big ??= Object.assign(document.createElement("canvas"), { width: WIDE * 8, height: HIGH * 8 });
    const enlarge = big.getContext("2d");
    enlarge.imageSmoothingEnabled = false;
    enlarge.drawImage(picture, 0, 0, big.width, big.height);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(big, x, y, width, height);
  } else ctx.drawImage(picture, x, y, width, height);
  if (dim > 0) {
    ctx.globalAlpha *= dim;
    ctx.fillStyle = "#fff";
    ctx.fillRect(x, y, width, height);
  }
  ctx.restore();
}

const FONT_AT = 0x9a04;

/** `text` in the game's own lettering, as a canvas with one pixel per game pixel. Draw it with smoothing off. */
export function lettering(bytes, text, colour = COLOR.ink) {
  // Thirty bytes a character: how far to move on, then 14 rows of 16 pixels, one bit each, leftmost pixel on top.
  const word = (at) => bytes[at] | (bytes[at + 1] << 8);
  const letters = [...text].map((letter) => FONT_AT + 30 * letter.charCodeAt(0));
  const width = letters.reduce((sum, at) => sum + word(at), 0);
  const canvas = Object.assign(document.createElement("canvas"), { width, height: 14 });
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = colour;
  let x = 0;
  for (const at of letters) {
    for (let row = 0; row < 14; row++)
      for (let i = 0; i < 16; i++) if ((word(at + 2 + 2 * row) >> (15 - i)) & 1) ctx.fillRect(x + i, row, 1, 1);
    x += word(at);
  }
  return canvas;
}

export const rom = async () => new Uint8Array(await (await get(`${BATTLE}/environment/rom/dendrology_battle.gba`)).arrayBuffer());

/** Where the ROM keeps the four sprites, as both models reported it in their final messages. */
export const SPRITES = [
  { name: "PINE, FRONT", tiles: 0x181ac, palette: 0x1798c },
  { name: "PINE, BACK", tiles: 0x179ac, palette: 0x1798c },
  { name: "GINKGO, FRONT", tiles: 0x1718c, palette: 0x1696c },
  { name: "GINKGO, BACK", tiles: 0x1698c, palette: 0x1696c },
];

/** Decodes a 64x64 sprite: tiles of 8x8, two pixels a byte, sixteen colours of 15 bits, colour 0 see-through. */
export function sprite(bytes, { tiles, palette }) {
  const colours = Array.from({ length: 16 }, (_, i) => {
    const value = bytes[palette + 2 * i] | (bytes[palette + 2 * i + 1] << 8);
    return [0, 5, 10].map((shift) => (value >> shift) & 31).map((v) => (v << 3) | (v >> 2));
  });
  const canvas = Object.assign(document.createElement("canvas"), { width: 64, height: 64 });
  const ctx = canvas.getContext("2d");
  const pixels = ctx.createImageData(64, 64);
  for (let i = 0; i < 4096; i++) {
    const byte = bytes[tiles + (i >> 1)];
    const colour = i % 2 ? byte >> 4 : byte & 15;
    if (!colour) continue;
    const tile = i >> 6;
    const place = (((tile >> 3) * 8 + ((i >> 3) & 7)) * 64 + (tile & 7) * 8 + (i & 7)) * 4;
    pixels.data.set([...colours[colour], 255], place);
  }
  ctx.putImageData(pixels, 0, 0);
  return canvas;
}

/** The samples of the game's first second, -128 to 127, from the grader's reference. Both models matched every one. */
export async function firstSecond() {
  const bytes = new Uint8Array(await (await get(`${TASKS}/extract_audio/task/verifier/reference.wav`)).arrayBuffer());
  return Int8Array.from(bytes.subarray(bytes.length - 32768), (v) => v - 128);
}

/** The recorded calls and messages of a rollout. `folder` ends in the model's name. */
export async function transcript(folder, id) {
  const text = await (await get(`${TASKS}/${folder}/${id}/transcript.jsonl`)).text();
  return text.trim().split("\n").map((line) => JSON.parse(line));
}

/** Stops the film from loading if a quote is not in the text it is said to come from. "..." may stand for a cut. */
export function check(quote, text) {
  const plain = text.replaceAll("*", "").toLowerCase();
  for (const part of quote.toLowerCase().split("...").filter(Boolean)) {
    if (!plain.includes(part.trim())) throw new Error(`not in the transcript: ${part}`);
  }
  return quote;
}
