// The single source of truth for timing. Music reads the same numbers through `node src/timeline.js`.
export const WIDTH = 1920;
export const HEIGHT = 1080;
export const FPS = 60;
export const BPM = 128;
export const BEAT = 60 / BPM;
export const BAR = 4 * BEAT;

/** The timing of a film from its scenes, `[id, bars]` in order. */
export function plan(bars) {
  let at = 0;
  const SCENES = bars.map(([id, count]) => {
    const scene = { id, start: at * BAR, duration: count * BAR, bars: count };
    at += count;
    return scene;
  });
  const DURATION = at * BAR;
  // Moments the sound must hit, in seconds from the start of the film. Scenes add theirs here.
  const CUES = SCENES.map(({ id, start }) => ({ time: start, name: `cut:${id}` }));
  return { BPM, BEAT, BAR, FPS, DURATION, SCENES, CUES };
}

/** Prints a plan as JSON when its module, given by `import.meta.url`, is what Node was asked to run. */
export function print(url, film) {
  if (typeof process === "undefined" || !process.argv?.[1]) return;
  if (decodeURI(url).endsWith(process.argv[1].replaceAll("\\", "/"))) console.log(JSON.stringify(film, null, 2));
}

/** The Carrot Count Sheep trailer. */
export const CARROT = plan([
  ["hook", 2.5],
  ["play", 2.5],
  ["multiview", 2.5],
  ["multiplayer", 3],
  ["holes", 2.5],
  ["finale", 3],
]);
export const { SCENES, DURATION, CUES } = CARROT;
export const FRAMES = Math.round(DURATION * FPS);

print(import.meta.url, CARROT);
