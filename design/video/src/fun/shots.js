// Every moving picture of Deeproot in the film. `film` is a file of out/fun/, or a run that lies beside the game (films/...).
// `frames` is [second, frame of the film] marks. `camera`: how `far` and `high` it stands ([from, to] while the shot lasts), the
// `turn` it looks from (left out: the best side is found), how far it `sweep`s, and `side`, which makes room for words.
export const RATE = 30;
const WIN = "films/first_win.json"; // The reference bot, seed 23.

// Stand-ins, until the real runs are here. They carry a mark in the film.
const draft = (id, seconds, from, camera = { far: 7, high: 3 }) => ({ id, stand_in: true, rate: 6, film: WIN, seconds, frames: [[0, from], [seconds, from + seconds * 7]], size: [640, 360], camera });

export const SHOTS = [
  { id: "hook_island", film: WIN, seconds: 2.1, frames: [[0, 326], [2.1, 346]], camera: { kind: "wide", at: [32, 28, 32], up: 2, far: [60, 44], high: [22, 14], turn: 2.6, sweep: 0.4, fov: 0.75, even: true } },
  { id: "hook_worm", film: WIN, seconds: 2.1, frames: [[0, 1215], [2.1, 1229]], camera: { own: true } },
  { id: "hook_quiet", film: WIN, seconds: 4, frames: [[0, 338], [4, 344]], camera: { far: [6.4, 4.8], high: [1.9, 1.4], turn: 2.09, sweep: 0.25, side: 1.5 } },
  { id: "prompt_world", film: WIN, seconds: 6.8, frames: [[0, 120], [6.8, 160]], camera: { kind: "wide", at: [32, 28, 32], up: 2, far: 52, high: 19, turn: 0.7, sweep: 0.5, fov: 0.75, even: true } },
  { id: "end_bloom", film: WIN, seconds: 5, frames: [[0, 1392], [4, 1435]], camera: { kind: "bloom", far: [26, 34], high: [11, 13], up: 6, turn: 0.35, sweep: 0.5, side: -11, even: true } },
  draft("play_lead", 3.9, 8),
  ...[20, 70, 130, 300, 890, 1000].map((from, i) => draft(`crew_${i + 1}`, 3.9, from)),
  draft("aloud_1", 3.9, 100, { far: 6, high: 2.4, side: -2 }),
  draft("aloud_2", 3.9, 900, { far: 6, high: 2.4, side: -2 }),
  ...[30, 120, 205, 340, 880, 1180].map((from, i) => draft(`light_${i}`, i === 5 ? 3 : 1.1, from)),
  draft("improve", 6.7, 210),
  draft("before", 5.7, 205),
  draft("after", 5.7, 205),
];
