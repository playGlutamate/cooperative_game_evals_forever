// The timing of the "Is it fun?" trailer. Music reads the same numbers through `node src/fun/timeline.js`.
import { plan, print } from "../timeline.js";

export const FUN = plan([
  ["hook", 4],
  ["prompt", 3.5],
  ["play", 4],
  ["aloud", 4],
  ["judge", 4.5],
  ["improve", 3.5],
  ["land", 3],
  ["again", 3],
  ["end", 2.5],
]);

/** Seconds from the start of the film at which something happens inside a scene. */
export const MARK = { fun: 3.75, send: 11.25, crew: 17.8125, second: 25.3125, lights: 30.9375, merged: 47.8125 };
/** The moments light up one each half bar from `MARK.lights`. */
export const LIGHTS = 6;

FUN.CUES.push(
  ...Object.entries(MARK).filter(([name]) => name !== "lights").map(([name, time]) => ({ time, name })),
  ...Array.from({ length: LIGHTS }, (_, i) => ({ time: MARK.lights + (i * FUN.BAR) / 2, name: `light:${i}` })),
);
FUN.CUES.sort((a, b) => a.time - b.time);

print(import.meta.url, FUN);
