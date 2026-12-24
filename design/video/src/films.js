// The films that this folder can render. `render.mjs --film <name>` picks one.
import { DENDROLOGY } from "./dendrology/timeline.js";
import { FUN } from "./fun/timeline.js";
import { CARROT } from "./timeline.js";

export const FILMS = { trailer: CARROT, dendrology: DENDROLOGY, fun: FUN };
