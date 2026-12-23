// Makes a level on the page. It holds the level as lists that are easy to change, and writes the same text that
// community_levels/ takes. The server reads that text, strictly, whether it comes from here or from a stranger's link.
import { place } from "./fall.js";

const KEY = "perihelion-draft";
const LONGEST = 2000; // Letters in a level's text. The server has the same limit.
const PULL = 3250; // As in shared_levels.py: the pull of a planet for its size.
const LOOKS = ["ember", "tide", "rose", "gold", "moss", "frost"];
const MOST_BODIES = 6, MOST_RINGS = 8;
export const BROKEN = "This link holds no level that the game can open. Ask for it once more.";
const between = (low, value, high) => Math.min(high, Math.max(low, value));
const whole = (value) => Math.round(value * 100) / 100;

export function fromLevel({ start, bodies, rings }) {
  return {
    start: start.map(Math.round),
    bodies: bodies.map(({ look, radius, mass, x, y, orbit }) => ({
      look, size: Math.round(radius), weight: whole(between(0.2, mass / (PULL * radius * radius), 3)),
      ...(orbit ? { x: Math.round(orbit.x), y: Math.round(orbit.y), distance: Math.round(orbit.radius), phase: Math.round(orbit.phase), period: orbit.period }
        : { x: Math.round(x), y: Math.round(y) }),
    })),
    rings: rings.map((ring) => ring.map(Math.round)),
  };
}

export function toLevel({ start, bodies, rings }, title) {
  return {
    title, count: 1, start, rings,
    bodies: bodies.map(({ look, size, weight, x, y, distance, phase, period }) => ({
      look, radius: size, mass: PULL * size * size * weight,
      ...(distance ? { orbit: { x, y, radius: distance, phase, period } } : { x, y }),
    })),
  };
}

export function toText({ start, bodies, rings }, { title, by, first, win }) {
  const aim = (name, { angle, power }) => `${name} angle=${angle} power=${power}`;
  return [
    `title=${title}`, `by=${by}`, `start x=${start[0]} y=${start[1]}`,
    ...bodies.map((b) => `${b.distance ? "moon" : "planet"} ${b.look} x=${b.x} y=${b.y} size=${b.size}`
      + (b.weight === 1 ? "" : ` weight=${b.weight}`) + (b.distance ? ` distance=${b.distance} phase=${b.phase} period=${b.period}` : "")),
    ...rings.map(([x, y, size]) => `ring x=${x} y=${y} size=${size}`),
    ...(first ? [aim("first", first)] : []), ...(win ? [aim("win", win)] : []),
  ].join("\n");
}

// What lies under a finger: { kind: "body" | "ring" | "start", n }, or null.
export function hit(made, x, y) {
  const level = toLevel(made, ""), things = [
    ...level.bodies.map((body, n) => ({ kind: "body", n, at: place(body, 0), size: body.radius })),
    ...made.rings.map(([rx, ry, size], n) => ({ kind: "ring", n, at: [rx, ry], size })),
    { kind: "start", n: 0, at: made.start, size: 30 },
  ];
  const near = things.map((thing) => ({ ...thing, far: Math.hypot(thing.at[0] - x, thing.at[1] - y) }))
    .filter(({ far, size }) => far < Math.max(size + 12, 58)).sort((a, b) => a.far / a.size - b.far / b.size);
  return near[0] ?? null;
}

export function where(made, { kind, n }) {
  if (kind === "start") return [...made.start, 34];
  if (kind === "ring") return made.rings[n];
  return [...place(toLevel(made, "").bodies[n], 0), made.bodies[n].size];
}

export function move(made, { kind, n }, x, y) {
  x = Math.round(between(20, x, 1580));
  y = Math.round(between(20, y, 880));
  // Somebody may open the level on a wide screen, where the title and the numbers lie in these two corners.
  if (x < 480) y = Math.max(y, 170);
  if (x > 1240) y = Math.min(y, 760);
  if (kind === "start") made.start = [x, y];
  else if (kind === "ring") made.rings[n] = [x, y, made.rings[n][2]];
  else {
    const body = made.bodies[n], { x: ox, y: oy } = body;
    if (body.distance) { // A moon stays on its circle: a drag changes how far out it is, and where it starts.
      body.distance = Math.round(between(30, Math.hypot(x - ox, y - oy), 700));
      body.phase = Math.round(Math.atan2(oy - y, x - ox) * 180 / Math.PI + 360) % 360;
      return;
    }
    for (const other of made.bodies) if (other.distance && other.x === ox && other.y === oy) [other.x, other.y] = [x, y];
    [body.x, body.y] = [x, y];
  }
}

export function resize(made, { kind, n }, step) {
  if (kind === "ring") made.rings[n][2] = between(30, made.rings[n][2] + 6 * step, 80);
  if (kind === "body") made.bodies[n].size = between(15, made.bodies[n].size + 6 * step, 120);
}

export function remove(made, { kind, n }) {
  if (kind === "ring") made.rings.splice(n, 1);
  if (kind === "body") {
    const [gone] = made.bodies.splice(n, 1);
    if (!gone.distance) made.bodies = made.bodies.filter((b) => !b.distance || b.x !== gone.x || b.y !== gone.y);
  }
}

// A level needs one planet and one ring, so the last of each stays.
export function canRemove(made, thing) {
  if (!thing || thing.kind === "start") return false;
  if (thing.kind === "ring") return made.rings.length > 1;
  const after = { ...made, bodies: made.bodies.map((b) => ({ ...b })) };
  remove(after, thing);
  return after.bodies.length > 0;
}

// The emptiest of some places, so that a new thing does not cover an old one.
function free(made) {
  const taken = [...toLevel(made, "").bodies.map((b) => [...place(b, 0), b.radius]), ...made.rings, [...made.start, 60]];
  let best = [800, 450], most = -Infinity;
  for (let x = 260; x <= 1400; x += 95) {
    for (let y = 200; y <= 700; y += 100) {
      const room = Math.min(...taken.map(([tx, ty, size]) => Math.hypot(tx - x, ty - y) - size)) - Math.hypot(x - 800, y - 450) / 8;
      if (room > most) [best, most] = [[x, y], room];
    }
  }
  return best;
}

export function add(made, kind, chosen) {
  const [x, y] = free(made);
  if (kind === "ring") {
    if (made.rings.length >= MOST_RINGS) return null;
    return { kind: "ring", n: made.rings.push([x, y, 48]) - 1 };
  }
  if (made.bodies.length >= MOST_BODIES) return null;
  const look = LOOKS.find((name) => !made.bodies.some((b) => b.look === name)) ?? LOOKS[0];
  if (kind === "planet") return { kind: "body", n: made.bodies.push({ look, x, y, size: 60, weight: 1 }) - 1 };
  // A moon goes around the chosen planet, or the first.
  const picked = chosen?.kind === "body" ? made.bodies[chosen.n] : null, home = picked && !picked.distance ? picked : made.bodies.find((b) => !b.distance) ?? made.bodies[0];
  const distance = between(30, home.size + 130, 700), phase = home.y - distance > 60 ? 90 : 270; // Inside the picture.
  return { kind: "body", n: made.bodies.push({ look, x: home.x, y: home.y, size: 28, weight: 1, distance, phase, period: 12 }) - 1 };
}

export function saveDraft(made) {
  try {
    localStorage.setItem(KEY, JSON.stringify(made));
  } catch { /* A private window may have no storage. */ }
}

export function loadDraft() {
  try {
    const made = JSON.parse(localStorage.getItem(KEY));
    toText(made, { title: "", by: "" }); // Throws if it is not a level that this page has saved.
    return made;
  } catch {
    return null;
  }
}

// The whole level fits into the address, after #, which browsers keep to themselves and send to no server.
export function pack(text, launches) {
  const letters = Array.from(new TextEncoder().encode(text), (byte) => String.fromCharCode(byte)).join("");
  return `#made=${btoa(letters).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "")}.${launches}`;
}

// A stranger may have written this. It becomes text here, and only the server decides whether that is a level.
export function unpack(hash) {
  const [, packed, launches] = /^#made=([\w-]{1,4000})(?:\.(\d{1,3}))?$/.exec(hash) ?? [];
  try {
    const bytes = Uint8Array.from(atob(packed.replaceAll("-", "+").replaceAll("_", "/")), (letter) => letter.charCodeAt(0));
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    if (text.length <= LONGEST) return { text, launches: Number(launches) || null };
  } catch { /* Cut off, or not one of ours. */ }
  throw new Error(BROKEN);
}

// `read` asks the server. Its complaints repeat words of the text, and a stranger's words must not look like the
// game's own. So every link that fails says the same.
export async function fromLink(hash, read) {
  const { text, launches } = unpack(hash);
  let found;
  try {
    found = await read(text);
  } catch {
    throw new Error(BROKEN);
  }
  // The number of launches is a claim. Without a throw that wins, it is not even that.
  return { text, found, launches: found.proven ? launches : null };
}

export function invitation(by, proven, launches) {
  if (!proven) return "Nobody has shown that this can be won. Drag anywhere to aim.";
  if (!launches) return "Drag anywhere to aim. Let go to throw.";
  return `${by} won this in ${launches === 1 ? "1 launch. Can you?" : `${launches} launches. Can you do better?`}`;
}
