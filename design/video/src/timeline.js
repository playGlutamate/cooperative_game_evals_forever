// The single source of truth for timing. Music reads the same numbers through `node src/timeline.js`.
export const WIDTH = 1920;
export const HEIGHT = 1080;
export const FPS = 60;
export const BPM = 128;
export const BEAT = 60 / BPM;
export const BAR = 4 * BEAT;

const bars = [
  ["hook", 2.5],
  ["play", 2.5],
  ["multiview", 2.5],
  ["multiplayer", 3],
  ["holes", 2.5],
  ["finale", 3],
];

let at = 0;
export const SCENES = bars.map(([id, count]) => {
  const scene = { id, start: at * BAR, duration: count * BAR, bars: count };
  at += count;
  return scene;
});
export const DURATION = at * BAR;
export const FRAMES = Math.round(DURATION * FPS);

// Moments the sound must hit, in seconds from the start of the film. Scenes add theirs here.
export const CUES = SCENES.map(({ id, start }) => ({ time: start, name: `cut:${id}` }));

if (typeof process !== "undefined" && process.argv?.[1]?.endsWith("timeline.js")) {
  console.log(JSON.stringify({ BPM, BEAT, BAR, FPS, DURATION, SCENES, CUES }, null, 2));
}
