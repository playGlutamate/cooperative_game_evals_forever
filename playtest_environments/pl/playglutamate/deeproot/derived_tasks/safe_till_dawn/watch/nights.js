"use strict";
// One night twice, on one clock: the bot as the agent got it, and the repaired one. Both worlds are cut open at the
// bot, from the same side, so that the depth of the two holes can be compared. Text from the data only reaches the
// page through textContent.

const QUICK = 1 / 45, BEGINNING = 30, LAST_LOOK = 4; // seconds for a dull step; steps shown at leisure; seconds at the end

// The first step in which the two do not do the same, or null if there is none.
function firstDifference(films) {
  const [a, b] = films.map((film) => film.frames), same = (f) => JSON.stringify([a[f].player, a[f].set]) === JSON.stringify([b[f].player, b[f].set]);
  let f = 0;
  while (f < a.length && f < b.length && same(f)) f++;
  return f === a.length && f === b.length ? null : f;
}

// How long each step lasts: long for every blow, longer for the first and the last one, and longest for the moment
// in which the two bots part, because it explains all the rest.
class NightClock {
  constructor(films, differ) {
    const n = Math.max(...films.map((f) => f.count)), cost = new Float32Array(n).fill(QUICK);
    const slow = (from, to, seconds) => { for (let f = Math.max(0, from); f < Math.min(n, to); f++) cost[f] = Math.max(cost[f], seconds); };
    slow(0, BEGINNING, 0.16);
    for (const film of films) {
      const blows = film.events.filter((e) => e.kind === "hurt").map((e) => e.frame);
      blows.forEach((f, k) => { slow(f - 4, f + 3, 0.09); if (!k || k === blows.length - 1) slow(f - 7, f + 4, 0.22); });
      slow(film.count - 1, film.count + 6, 0.2);
    }
    // Ease between fast and slow.
    const soft = cost.map((_, f) => { let sum = 0, w = 0; for (let k = -3; k <= 3; k++) if (cost[f + k]) { sum += cost[f + k]; w++; } return sum / w; });
    if (differ !== null) {
      for (let f = Math.max(0, differ - 1); f < Math.min(n, differ + 4); f++) soft[f] = 0.7;
      if (differ + 4 < n) soft[differ + 4] = 1.5;
    }
    this.count = n; this.at = new Float64Array(n + 1);
    for (let f = 0; f < n; f++) this.at[f + 1] = this.at[f] + soft[f];
    this.length = this.at[n] + LAST_LOOK;
  }
  frame(second) {
    const { at, count } = this;
    let lo = 0, hi = count;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (at[mid] <= second) lo = mid; else hi = mid; }
    return Math.min(count - 1, lo + clamp((second - at[lo]) / (at[lo + 1] - at[lo])));
  }
  second(frame) { return this.at[clamp(Math.floor(frame), 0, this.count)]; }
  rate(second) { return (this.frame(second + 0.25) - this.frame(second - 0.25)) * 2; }
}

// Creatures beside the bot that have just struck it.
const strikers = (film, f) => (film.frames[f].mobs ?? []).filter((m) => m.act === "attack" && Math.hypot(m.pos[0] - film.frames[f].player.pos[0], m.pos[2] - film.frames[f].player.pos[2]) < 1.6);

// From which side to cut the world open, so that whoever strikes is not on the half that is taken away.
function openSide(films) {
  const ways = [2, 0].flatMap((axis) => [1, -1].map((side) => ({ axis, side, worth: 0 })));
  for (const film of films) for (const e of film.events) if (e.kind === "hurt") for (const mob of strikers(film, e.frame)) for (const way of ways) {
    const off = (mob.pos[way.axis] - film.frames[e.frame].player.pos[way.axis]) * way.side;
    way.worth += Math.abs(off) < 0.5 ? 3 : off < 0 ? 1 : -4;
  }
  return ways.sort((a, b) => b.worth - a.worth)[0];
}

const blocks = (n) => `${n} ${n === 1 ? "block" : "blocks"}`;

class Night {
  constructor({ name, ending }, film, clock, way) {
    this.film = film; this.way = way; this.ground = film.frames[0].player.pos[1];
    const canvas = make("canvas", { role: "img", ariaLabel: `${name}: ${ending}` });
    this.hearts = make("span", { className: "hearts" }, ...Array.from({ length: 10 }, () => make("i")));
    this.deep = make("p", { className: "deep" });
    this.end = make("p", { className: "end", hidden: true, textContent: ending[0].toUpperCase() + ending.slice(1) }); this.now = make("p", { className: "now" });
    this.box = make("article", { className: "night" }, make("h2", {}, name, this.hearts), make("div", { className: "picture" }, canvas, this.deep, this.end), this.now);
    this.canvas = canvas; this.clock = clock;
  }

  // Once the canvas is on the page and has a size.
  begin() {
    const { film, way } = this, seen = film.mobsAt.bind(film);
    // Creatures on the half that is cut away would hang in the air.
    film.mobsAt = (f) => { const at = film.playerAt(f).pos[way.axis]; return seen(f).filter((m) => way.side * (m.pos[way.axis] - at) < 0.75); };
    this.player = new Runner(film, { canvas: this.canvas, clock: this.clock });
    this.player.renderer.setQuality({ ...this.player.renderer.quality, shadow: 1024, shadowEvery: 2 });
    this.player.manual = {};
    // The light follows the bot, and only one of the two holes is open to the sky. So both get the same.
    this.player.manualView = (keeper) => { this.player.sky = 0.15; return this.view(keeper); };
    this.blows = film.events.filter((e) => e.kind === "hurt");
  }

  view(keeper) {
    const { axis, side } = this.way, second = this.player.second, first = this.nearAt, near = smooth(first - 3, first - 0.5, second);
    const calm = this.player.calm, sway = calm ? 0 : Math.sin(second * 0.25) * 0.8, far = mix(12.5, 9, calm ? 1 : near);
    // Between the bot and the ground above it, but never far from a bot that has fallen into a cave.
    const target = [keeper.pos[0], keeper.pos[1] + 1 + clamp((this.ground - keeper.pos[1]) / 2, 0, 1.8), keeper.pos[2]];
    const eye = add3(target, axis === 2 ? [sway + 1.5, far * 0.26, far * side] : [far * side, far * 0.26, sway + 1.5]);
    return { eye, target, fov: 0.85, shot: "cut", free: true, slice: { axis, side, at: Math.floor(keeper.pos[axis]) } };
  }

  show(frame, second) {
    const { film } = this, f = Math.min(film.count - 1, frame), { health, act } = film.frames[f].player, over = frame >= film.count - 1;
    [...this.hearts.children].forEach((i, k) => { i.className = health >= k * 2 + 2 ? "full" : health > k * 2 ? "half" : ""; });
    this.hearts.title = `Health ${health} of 20`;
    const blow = this.blows.findLast((e) => e.frame <= f), fresh = blow && second - this.clock.second(blow.frame) < 1.3;
    this.box.classList.toggle("struck", Boolean(fresh));
    const deep = this.depth(f);
    this.deep.textContent = deep > 0 ? `${blocks(deep)} deep` : "On the ground";
    const does = act === "mine" ? "Digs" : act === "place" ? "Closes the hole" : act === "move" ? "Walks" : "Waits";
    this.now.textContent = fresh ? `Struck by a ${blow.name}, health ${health}` : over ? this.struck() : does;
    this.end.hidden = !over;
  }

  depth(f) { return Math.round(this.ground - this.film.frames[f].player.pos[1]); }
  struck() { return ["Never struck", "Struck once"][this.blows.length] ?? `Struck ${this.blows.length} times`; }
}

async function twoNights() {
  const { title, said, nights: told } = JSON.parse($("facts-data").textContent), films = [];
  document.title = $("title").textContent = title; $("said").textContent = said;
  for (let n = 0; n < told.length; n++) films.push(await unpackFilm($(`film-${n}`).textContent));
  const differ = firstDifference(films), clock = new NightClock(films, differ), way = openSide(films), nights = films.map((film, n) => new Night(told[n], film, clock, way));
  $("nights").replaceChildren(...nights.map((n) => n.box));
  const first = Math.min(...films.flatMap((film) => film.events.filter((e) => e.kind === "hurt").map((e) => e.frame)), BEGINNING + 60);
  for (const night of nights) { night.nearAt = clock.second(first); night.begin(); }

  // Everything that this sentence says is read from the two films.
  const [one, two] = nights, end = (night) => night.depth(night.film.count - 1), deeper = end(two) - end(one);
  $("alike").textContent = differ === null ? "Both bots do exactly the same, all night." : [
    `Both do exactly the same until step ${films[0].frames[Math.max(0, differ - 1)].step}.`,
    `In "${told[1].name}" the bot ends ${deeper ? `${blocks(Math.abs(deeper))} ${deeper > 0 ? "deeper" : "less deep"}` : "equally deep"} and is ${two.struck().toLowerCase()}. In "${told[0].name}" it is ${one.struck().toLowerCase()}.`,
  ].join(" ");

  const along = (second) => { const part = second / clock.length; return `calc(${part * 100}% + ${8 - part * 16}px)`; };
  const mark = (frame, className, title) => { const i = make("i", { className, title }); i.style.left = along(clock.second(frame)); $("marks").append(i); };
  films.forEach((film, n) => { for (const e of film.events) if (e.kind === "hurt") mark(e.frame, "", `${told[n].name}: struck`); mark(film.count - 1, "end-mark", `${told[n].name}: ${told[n].ending}`); });

  const speeds = [1, 2, 4], film = films[films[0].count >= films[1].count ? 0 : 1];
  let second = 0, playing = false, speed = 1, turn = 0;
  const show = () => {
    const frame = Math.floor(clock.frame(second));
    // The first night to end stays on its last picture while the other goes on.
    for (const night of nights) night.show(frame, second);
    $("step").textContent = `Step ${film.frames[frame].step}`;
    if (document.activeElement !== $("scrub") || playing) $("scrub").value = (second / clock.length) * 1000;
  };
  const seek = (to) => { second = clamp(to, 0, clock.length); for (const { player } of nights) { player.seek(second, 1); player.draw(); } show(); };
  const play = (on = !playing) => { if (on && second >= clock.length) seek(0); playing = on; $("play").textContent = on ? "Pause" : second >= clock.length ? "Again" : "Play"; };
  $("play").addEventListener("click", () => play());
  $("speed").addEventListener("click", () => { speed = speeds[(speeds.indexOf(speed) + 1) % speeds.length]; $("speed").textContent = `${speed}×`; });
  $("scrub").addEventListener("input", () => seek(($("scrub").value / 1000) * clock.length));
  addEventListener("keydown", (e) => { if (e.key === " " && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); play(); } });

  let before = performance.now(), spent = 0, counted = 0;
  const tick = (now) => {
    const real = (now - before) / 1000, dt = Math.min(0.25, real); before = now;
    if (playing) { second = Math.min(clock.length, second + dt * speed); if (second >= clock.length) play(false); }
    for (const { player } of nights) { player.second = second; if (playing || !player.calm) player.advance(dt); }
    nights[turn++ % nights.length].player.draw(dt * nights.length);
    show();
    spent += real; counted++;
    if (counted === 45 || spent > 1.2) { // a slow machine gets a coarser picture
      if (spent / counted > 0.022 && !document.hidden) for (const { player: { renderer } } of nights) renderer.setQuality({ ...renderer.quality, shadowEvery: 4, scale: Math.max(0.45, renderer.quality.scale * 0.75) });
      spent = counted = 0;
    }
    requestAnimationFrame(tick);
  };
  window.nights = { seek, play, clock, films, at: () => ({ second, playing }) };
  seek(options.has("at") ? clock.second(Number(options.get("at"))) : 0);
  if (!options.has("still")) { requestAnimationFrame(tick); play(!nights[0].player.calm); }
  document.documentElement.dataset.ready = "yes";
}
twoNights().catch((error) => { $("said").textContent = error.message; console.error(error); });
