// Every moving picture of Deeproot in the film. `film` is a file of out/fun/, or a run that lies beside the game (films/...).
// `from` leaves out the pictures before a second that the film never shows.
// `web` is the commit whose art is shown, or nothing for the art of today.
// `frames` is [second, frame of the film] marks. `camera`: how `far` and `high` it stands ([from, to] while the shot lasts), the
// `turn` it looks from (left out: the best side is found), how far it `sweep`s, and `side`, which makes room for words.
export const RATE = 30;
const WIN = "films/first_win.json"; // The reference bot, seed 23.

const FIRST = "opus_1.json"; // The session that the film follows.
const NEW = "2931e33"; // The first commit with the change that they asked for.
const OLD = "f8b6f3095f"; // The game as the first six players saw it.
// The island cut open beside the keeper, for a camera underground. `axis` is 0 for x and 2 for z, `side` is where the camera stands.
const cut = (axis, side, more = {}) => ({
  kind: "section", slice: { axis, side }, turn: axis === 0 ? (side * Math.PI) / 2 : side > 0 ? 0 : Math.PI,
  far: 8.5, high: 2, sweep: 0.4, ...more,
});

export const SHOTS = [
  { id: "hook_island", film: WIN, seconds: 2.1, frames: [[0, 326], [2.1, 346]], camera: { kind: "wide", at: [32, 28, 32], up: 2, far: [60, 44], high: [22, 14], turn: 2.6, sweep: 0.4, fov: 0.75, even: true } },
  { id: "hook_worm", film: WIN, seconds: 2.1, frames: [[0, 1215], [2.1, 1229]], camera: { own: true } },
  { id: "hook_quiet", film: WIN, seconds: 4, frames: [[0, 338], [4, 344]], camera: { far: [6.4, 4.8], high: [1.9, 1.4], turn: 2.09, sweep: 0.25, side: 1.5 } },
  { id: "prompt_world", film: WIN, seconds: 6.8, frames: [[0, 120], [6.8, 160]], camera: { kind: "wide", at: [32, 28, 32], up: 2, far: 52, high: 19, turn: 0.7, sweep: 0.5, fov: 0.75, even: true } },
  { id: "end_bloom", film: WIN, seconds: 5, frames: [[0, 1392], [4, 1435]], camera: { kind: "bloom", far: [26, 34], high: [11, 13], up: 6, turn: 0.35, sweep: 0.5, side: -11, even: true } },
  { id: "play_lead", film: "haiku_1.json", web: OLD, seconds: 3.9, frames: [[0, 0], [1.3, 5], [3.9, 22]], camera: { far: [8, 6], high: [3, 2.4], sweep: 0.5 } },
  { id: "aloud_1", film: FIRST, web: OLD, seconds: 3.9, frames: [[0, 0], [3.9, 6]], camera: { far: [15, 10], high: [6, 3.4], turn: 0.6, sweep: 0.6, side: -3.4 } },
  { id: "aloud_2", film: FIRST, web: OLD, seconds: 3.9, frames: [[0, 28], [3.9, 36]], camera: { far: [6, 4.6], high: [3.6, 2.8], sweep: 0.5, side: -1.5, up: -0.2 } },
  { id: "crew_1", film: "haiku_1.json", web: OLD, size: [800, 450], seconds: 3.9, frames: [[0, 57], [3.9, 85]], camera: cut(2, 1) },
  { id: "crew_6", film: FIRST, web: OLD, size: [800, 450], seconds: 3.9, frames: [[0, 5], [3.9, 27]], camera: { far: 7, high: 3, sweep: 0.5 } },
  { id: "light_0", film: FIRST, web: OLD, seconds: 1.05, frames: [[0, 0], [1.05, 4]], camera: { far: 5.5, high: 2 } },
  { id: "light_1", film: FIRST, web: OLD, seconds: 1.05, frames: [[0, 25.6], [1.05, 28]], camera: { far: 4.6, high: 2 } },
  { id: "light_2", film: FIRST, web: OLD, seconds: 1.05, frames: [[0, 30], [1.05, 36]], camera: { far: 4.8, high: 3, up: -0.1 } },
  { id: "light_3", film: FIRST, web: OLD, seconds: 1.05, frames: [[0, 40], [1.05, 48]], camera: cut(2, 1, { up: -1.1 }) },
  { id: "light_4", film: FIRST, web: OLD, seconds: 1.05, frames: [[0, 54], [1.05, 62]], camera: cut(2, 1, { far: 7.5, up: -2.8 }) },
  { id: "light_5", film: FIRST, web: OLD, seconds: 3, frames: [[0, 68], [0.5, 68.4], [3, 69]], camera: { far: [6, 5], high: 2 } },
  { id: "ground_old", film: FIRST, web: OLD, seconds: 5.7, frames: [[0, 27.5], [5.7, 28]], camera: { far: [10, 8], high: [6, 5], turn: 3.3, sweep: 0.4, up: 0 } },
  { id: "crew_2", film: "haiku_2.json", web: OLD, size: [800, 450], seconds: 3.9, frames: [[0, 22], [3.9, 45]], camera: { far: 7.5, high: 3, sweep: 0.5 } },
  { id: "crew_3", film: "haiku_3.json", web: OLD, size: [800, 450], seconds: 3.9, frames: [[0, 60], [3.9, 80]], camera: cut(2, 1) },
  { id: "crew_4", film: "haiku_4.json", web: OLD, size: [800, 450], seconds: 3.9, frames: [[0, 92], [3.9, 118]], camera: cut(0, 1) },
  { id: "crew_5", film: "haiku_5.json", web: OLD, size: [800, 450], seconds: 3.9, frames: [[0, 28], [3.9, 50]], camera: { far: 7.5, high: 3, sweep: 0.5 } },
  { id: "improve", film: FIRST, web: OLD, seconds: 6.7, frames: [[0, 30], [6.7, 38]], camera: { far: [9, 7.5], high: [5, 4.2], sweep: 0.4 } },
  { id: "ground_new", film: FIRST, web: NEW, seconds: 5.7, from: 3.7, frames: [[0, 27.5], [5.7, 28]], camera: { far: [10, 8], high: [6, 5], turn: 3.3, sweep: 0.4, up: 0 } },
  { id: "before", film: FIRST, web: OLD, size: [960, 576], seconds: 5.7, frames: [[0, 27], [5.7, 36]], camera: { far: 6.5, high: 4, up: 0, sweep: 0.5 } },
  { id: "after", film: "opus_after.json", web: NEW, size: [960, 576], seconds: 5.7, frames: [[0, 22], [5.7, 29.4]], camera: { far: 6.5, high: 4, up: 0, sweep: 0.5 } },
];
