"use strict";
// The page: loads a film, runs the clock, and shows what the film says about health, food, bag and milestones.
// Text from a film only ever reaches the page through textContent.

const $ = (id) => document.getElementById(id);
const TITLES = {
  wood: ["Wood", "The first tree falls"], workbench: ["Workbench", "Now there is something to build on"],
  stone_tools: ["Stone tools", "Harder rock gives way"], first_night: ["First night", "Dawn, and still alive"],
  iron: ["Iron", "A vein in the dark"], armour: ["Armour", "Ready for what is below"],
  rootworld: ["The Rootworld", "Down where the tree is dying"], boss_down: ["The Gnaw is dead", "The roots can breathe again"],
  bloom: ["The tree blooms", "The game is won"],
};
const titleOf = (name) => TITLES[name] ?? [name.replaceAll("_", " "), ""];
const options = new URLSearchParams(location.search);

// Two keepers may stand on the same block. Then each is drawn a little to one side, so that both can be seen.
function beside(one, other, who) {
  const aside = 0.36 * clamp(1 - len3(sub3(one.pos, other.pos)) / 0.8);
  return aside ? { ...one, pos: add3(one.pos, [who ? aside : -aside, 0, who ? -aside : aside]) } : one;
}

class Player {
  // `given` is for pages that show several films at once: a canvas of its own, and a clock that they share.
  constructor(film, { canvas = $("view"), clock = null, place = { health: $("health"), food: $("food"), bag: $("bag") } } = {}) {
    this.clock = clock; this.place = place;
    this.film = film;
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches && !options.has("motion");
    this.narrow = matchMedia("(max-width: 760px)"); // no room beside the buttons
    this.world = new World(film);
    this.world.load(film.start);
    this.renderer = new Renderer(canvas, this.world);
    this.actors = new Actors(this.renderer.actors);
    this.dust = new Particles(this.world, this.renderer.dust, this.calm);
    this.rig = new Rig(this.world);
    this.cut = !options.has("every");
    this.second = 0; this.speed = 1; this.time = 0; this.frame = 0; this.playing = false;
    this.manual = null; this.sky = 1; this.ending = { name: "ending" };
    this.direct();
    this.labels();
    this.input();
    this.applyFrame(0);
    this.renderer.refresh();
  }

  direct() {
    this.timeline = new Timeline(this.film, this.cut);
    this.director = new Director(this.film, this.world, this.timeline, this.calm);
    $("marks").replaceChildren(...this.film.milestones.map((m) => {
      const li = document.createElement("li");
      li.style.left = `${(this.timeline.second(m.frame) / this.timeline.length) * 100}%`;
      li.title = titleOf(m.name)[0]; li.dataset.frame = m.frame;
      if (m.name === "bloom") li.className = "last";
      return li;
    }));
  }

  labels() {
    const { film } = this, { status, steps } = film.json.result ?? {};
    drawLogo($("logo"));
    $("facts").textContent = `Seed ${film.json.seed}, ${steps ?? film.count} steps, ${{ won: "won", lost: "lost", playing: `${film.reached} of 9 milestones` }[status] ?? status}`;
    const note = $("film")?.dataset.note || film.json.by || "It is not stated who played";
    if (!film.synthetic) $("facts").textContent += `. ${note}`;
    $("badge").hidden = !film.synthetic;
    $("badge").textContent = "Synthetic film: scripted to build this player. No bot played it.";
    $("opening-note").textContent = this.calm ? "Reduced motion is on: still cameras, no particles." : "";
    this.rows();
  }

  rows() { this.hearts = [this.place.health, this.place.food].map((row) => (row.replaceChildren(), Array.from({ length: 10 }, () => row.appendChild(document.createElement("i"))))); }

  // Moves the world to film frame `f`. Going forward a little replays the changes, with chips flying.
  applyFrame(f, quiet = false) {
    const { film, world } = this;
    if (f < this.frame || f - this.frame > 240) {
      const blocks = film.blocksAt(f), { X, Y, Z } = world;
      for (let y = 0, i = 0; y < Y; y++) for (let z = 0; z < Z; z++) for (let x = 0; x < X; x++, i++) if (world.cells[world.at(x, y, z)] !== blocks[i]) world.set(x, y, z, blocks[i]);
      this.frame = f;
      return;
    }
    let budget = quiet ? 0 : 90;
    while (this.frame < f) {
      const now = film.frames[++this.frame];
      for (const [x, y, z, id] of now.set ?? []) {
        const old = world.get(x, y, z);
        world.set(x, y, z, id);
        const gone = world.shape[id] === "none", count = gone ? 14 : world.looks[id].leafy ? 1 : 4;
        if (budget > 0) { this.dust.chips([x, y, z], gone ? old : id, count, gone ? 1 : 0.5); budget -= count; }
      }
      if (!quiet) for (const m of now.mobs ?? []) {
        if (m.act === "hurt" && film.frames[this.frame - 1]?.mobs?.find((o) => o.id === m.id)?.act !== "hurt") this.dust.sparks(add3(m.pos, [0, 1, 0]), 10, [1, 0.75, 0.35], 1.6);
        if (m.act === "burn") this.dust.sparks(add3(m.pos, [0, 1, 0]), 3, [1, 0.5, 0.15], 4, 1.5);
      }
      if (!quiet) for (const event of now.events ?? []) this.#celebrate(event, now);
    }
  }

  #celebrate({ kind, name, player: who, block }, { player, players }) {
    // What died is already gone from this frame, so look one frame back.
    const at = add3((players?.[who] ?? player).pos, [0, 1.2, 0]), before = this.film.frames[Math.max(0, this.frame - 1)].mobs ?? [];
    const far = (m) => len3(sub3(m.pos, player.pos)), foe = before.filter((m) => m.kind === name).sort((a, b) => far(a) - far(b))[0];
    const there = foe ? add3(foe.pos, [0, 0.8, 0]) : at, worm = name.startsWith("gnaw");
    if (kind === "boss" && name === "wounded") { const head = before.find((m) => m.kind === "gnaw"); if (head) this.dust.sparks(add3(head.pos, [0, 0.8, 0]), 22, [1, 0.35, 0.62], 1.8); }
    if (kind === "hurt") this.dust.sparks(at, 10, [1, 0.3, 0.3], 1.5, 4);
    if (kind === "kill" && !worm) this.dust.sparks(there, 34, [1, 0.7, 0.3], 2, 6);
    if (kind === "kill" && worm) for (const part of before.filter((m) => m.kind.startsWith("gnaw"))) this.dust.sparks(add3(part.pos, [0, 0.6, 0]), 45, [1, 0.4, 0.68], 2.6, 10);
    if (kind === "milestone") this.dust.sparks(at, 34, [1, 0.8, 0.35], 1.4, 5);
    if (kind === "grip_lost") this.dust.sparks(at, 40, [1, 0.35, 0.55], 2.6, 6);
    // With two keepers, only the broken block tells whose it was.
    if (players ? kind === "break" && block === "gall" : kind === "gall") this.dust.sparks(add3(at, [Math.sin((player.yaw * Math.PI) / 180) * 1.5, 0, Math.cos((player.yaw * Math.PI) / 180) * 1.5]), 60, [0.9, 1, 0.35], 2.4, 7);
    if (kind === "grow") this.dust.petals(add3(this.film.heart, [0, 4, 0]), 7, 160);
  }

  // Everything that moves by itself, advanced by `dt` seconds.
  advance(dt) {
    this.time += dt;
    const f = this.timeline.frame(this.second), player = this.film.playerAt(f);
    this.applyFrame(Math.floor(f));
    const mining = this.film.mining[Math.floor(f)];
    if (mining && Math.floor(this.time * 2.4) !== Math.floor((this.time - dt) * 2.4)) {
      this.dust.chips(mining.cell, this.world.get(...mining.cell), 4, 0.6);
    }
    const p = player.pos.map(Math.floor), i = this.world.at(clamp(p[0], 0, this.world.X - 1), Math.min(p[1] + 1, this.world.Y - 1), clamp(p[2], 0, this.world.Z - 1));
    if (this.world.stale === false) this.sky = mix(this.sky, this.world.sky[i] / 15, 1 - Math.exp(-dt * 2.5));
    this.enclosed = mix(this.enclosed ?? this.rockAround(p), this.rockAround(p), 1 - Math.exp(-dt * 2.5));
    const day = this.film.dayAt(f), since = this.second - this.timeline.second(Math.min(this.film.bloomFrame, this.film.count));
    this.wave = this.film.bloomFrame < Infinity && since > 0 ? (this.calm ? 200 : since * 9) : -1;
    this.dust.ambience(dt, { focus: player.pos, night: smooth(0.05, -0.2, Math.sin((day - 0.25) * Math.PI * 2)), sky: this.sky, wave: this.wave, heart: this.film.heart, blossoms: since > 5 });
    this.dust.step(dt, this.time);
  }

  draw(dt = 1 / 60) {
    const { film, renderer } = this, f = this.timeline.frame(this.second), player = film.playerAt(f), whole = Math.floor(f);
    let view = this.manual ? this.manualView(player) : this.director.camera(this.second);
    this.world.cutAway(view.slice ?? null);
    renderer.refresh();
    const mining = film.mining[whole];
    renderer.actors.clear(); renderer.dust.clear();
    this.actors.keeper(film.partner ? beside(player, film.partner.playerAt(f), film.who) : player, this.time, this.time * 2.4 % 1, OUTFITS[film.who]);
    if (film.partner) this.actors.keeper(beside(film.partner.playerAt(f), player, film.partner.who), this.time + 1.3, (this.time * 2.4 + 0.4) % 1, OUTFITS[film.partner.who]);
    const mobs = film.mobsAt(f).filter((m) => !this.manual || !this.world.isCutAway(m.pos) || len3(sub3(m.pos, player.pos)) < 3), open = film.frames[whole].shell === "open";
    for (const mob of mobs) this.actors.creature({ ...mob, open }, this.time);
    if (film.partner) this.grip(f, mobs);
    this.dust.draw(this.time);
    this.decorate(renderer.dust);
    const box = this.renderer.canvas.getBoundingClientRect(), ratio = Math.min(devicePixelRatio || 1, 1.6);
    renderer.resize(box.width * ratio, box.height * ratio);
    // On a tall screen the whole island only fits from further away.
    const tall = clamp(1 - box.width / box.height) * smooth(18, 60, len3(sub3(view.eye, view.target)));
    if (!this.manual && view.free) view = { ...view, eye: add3(view.target, sub3(view.eye, view.target), 1 + tall * 0.95) };
    view = this.rig.settle(view, dt);
    // The island and the tree are framed as a whole; every other shot is about the keeper.
    if (!this.manual && !["opening", "wide", "bloom"].includes(view.shot.kind)) view = keepInFrame(view, add3(player.pos, [0, 0.9, 0]), box.width / box.height);
    if (view.shot.kind === "duel" && !view.shot.pair && !this.manual) view = this.withWorm(view, player, mobs, box.width / box.height, dt);
    if (view.shot.pair && !this.manual) view = bothInFrame(view, [player.pos, film.partner.playerAt(f).pos].map((p) => add3(p, [0, 0.9, 0])), box.width / box.height);
    const lantern = view.shot?.kind === "section" ? mix(0.3, 1, smooth(0.3, 0.7, this.enclosed)) : 0;
    renderer.draw(view, {
      shot: view.shot, keeper: player.pos, clear: view.clear ?? 0, day: film.dayAt(f), time: this.time, wave: this.wave ?? -1, heart: film.heart, wind: this.calm ? 0 : 1, underground: Math.max(smooth(0.45, 0.05, this.sky), lantern * 0.8), lantern,
      crack: mining ? [...mining.cell, clamp((f - mining.start) / Math.max(1, mining.end - mining.start))] : [0, 0, 0, 0],
      fade: this.calm || this.clock ? 1 : mix(0.6, 1, smooth(0, 1.2, this.second)),
    });
    this.hud(whole, player, film.dayAt(f));
  }

  // A fight shows the keeper and the whole worm, as soon as it is near. The camera takes a moment to turn to it.
  withWorm(view, player, mobs, aspect, dt) {
    const near = mobs.filter((m) => m.kind.startsWith("gnaw") && len3(sub3(m.pos, player.pos)) < 13), parts = [player, ...near].map((b) => add3(b.pos, [0, 0.9, 0]));
    const want = near.length ? bothInFrame(view, parts, aspect) : { ...view, target: mix3(view.target, parts[0], 0.75) }, last = this.fit?.shot === view.shot ? this.fit : null, soft = last ? 1 - Math.exp(-dt * 4) : 1;
    this.fit = { shot: view.shot, target: last ? mix3(last.target, want.target, soft) : want.target, fov: last ? mix(last.fov, want.fov, soft) : want.fov };
    return keepInFrame({ ...view, target: this.fit.target, fov: this.fit.fov }, parts[0], aspect);
  }

  // Whoever holds the heartroot joins it to the worm.
  grip(f, mobs) {
    const worm = mobs.find((m) => m.kind === "gnaw");
    for (const film of [this.film, this.film.partner]) {
      const p = film.playerAt(f);
      if (p.act !== "hold" || !p.target) continue;
      const root = add3(p.target, [0.5, 0.5, 0.5]), hands = add3(p.pos, [Math.sin((p.yaw * Math.PI) / 180) * 0.6, 1.1, Math.cos((p.yaw * Math.PI) / 180) * 0.6]);
      this.actors.stream(root, hands, this.time, 0.2);
      if (worm) this.actors.stream(root, add3(worm.pos, [0, 0.8, 0]), this.time, 1.6);
    }
  }

  // Where a place in the world shows on the page, after the last drawing.
  onScreen(at) {
    const box = this.renderer.canvas.getBoundingClientRect(), [x, y, z] = M.point(this.renderer.lens.view, at), side = z > 1 ? -1 : 1;
    return { x: box.left + (x * side * 0.5 + 0.5) * box.width, y: box.top + (0.5 - y * side * 0.5) * box.height, box };
  }

  // A picture of the world alone, for tasks: no keeper, no creatures, nothing in the air, and a level camera.
  // `yaw` counts clockwise from north, as in the film.
  photo({ eye, yaw, fov, day }, width, height) {
    const a = (yaw * Math.PI) / 180;
    this.renderer.refresh();
    this.renderer.actors.clear(); this.renderer.dust.clear();
    this.renderer.resize(width, height);
    this.renderer.draw({ eye, target: add3(eye, [Math.sin(a), 0, -Math.cos(a)]), fov, shot: eye }, {
      shot: eye, keeper: eye, day, time: 40, wave: -1, heart: this.film.heart, wind: 0, underground: 0, crack: [0, 0, 0, 0], fade: 1,
    });
  }

  // Live games draw extra marks here.
  decorate() {}

  manualView(player) {
    const { turn, tilt, far } = this.manual, target = add3(player.pos, [0, 1.2, 0]);
    return { eye: add3(target, [Math.sin(turn) * Math.cos(tilt), Math.sin(tilt), Math.cos(turn) * Math.cos(tilt)], far), target, fov: 0.85, shot: "manual", free: far > 24 };
  }

  // Hearts, food and the bag of one keeper.
  vitals(f, player) {
    this.hearts.forEach((row, r) => {
      const value = [player.health, player.food][r] ?? 0;
      if (row.value === value) return;
      row.value = value;
      row.forEach((icon, i) => { icon.className = value >= i * 2 + 2 ? "full" : value > i * 2 ? "half" : ""; });
    });
    this.showBag(this.film.inventories[f], player.held);
  }

  hud(f, player, day) {
    const { film, second, timeline } = this;
    $("clock").style.setProperty("--turn", `${(day - 0.25) * 360 - 90}deg`);
    this.vitals(f, player);
    // A live game has no known end, and of two keepers nobody could tell which one is meant.
    const words = timeline instanceof Timeline && !film.partner ? this.doing(second) : "";
    $("where").textContent = `Step ${film.frames[f].step}${words && !this.narrow.matches ? `. ${words}` : ""}`;
    if ($("deed").textContent !== words) $("deed").textContent = words;
    const done = (second / timeline.length) * 100;
    if (document.activeElement !== $("scrub") || this.playing) $("scrub").value = done * 10;
    $("scrub").style.setProperty("--done", `${done}%`);
    for (const li of $("marks").children) li.classList.toggle("done", li.dataset.frame <= f && !li.classList.contains("last"));
    const over = film.bloomFrame === Infinity && second > timeline.at[film.count] + 0.6;
    const card = over ? this.ending : film.milestones.findLast((m) => { const s = timeline.second(m.frame); return second >= s && second < (m.name === "bloom" ? Infinity : Math.min(s + 3.4, s < timeline.second(film.bloomFrame) ? timeline.second(film.bloomFrame) - 0.6 : Infinity)); });
    const late = card?.name === "bloom" && second > timeline.second(card.frame) + 4 && second < timeline.length - HOLD + 0.5;
    $("card").classList.toggle("on", Boolean(card) && !late);
    if (over && card !== this.card) {
      $("card").classList.remove("last");
      (film.json.ending ?? [`Seed ${film.json.seed}`, film.json.result?.status === "lost" ? (film.partner ? "One keeper falls" : "The keeper falls") : "The run stops here",
        `${film.reached} of 9 milestones in ${film.json.result?.steps ?? film.count} steps`]).forEach((text, i) => { $("card").children[i].textContent = text; });
      this.card = card;
    } else if (card && card !== this.card) {
      const [title, note] = titleOf(card.name), n = film.reached - film.milestones.length + film.milestones.indexOf(card) + 1;
      $("card").classList.toggle("last", card.name === "bloom");
      $("card").children[0].textContent = `Milestone ${n} of 9, step ${film.frames[card.frame].step}`;
      $("card").children[1].textContent = title; $("card").children[2].textContent = note;
      this.card = card;
    }
    if (!card) this.card = null;
  }

  // How much of the ground two blocks away is rock, from 0 to 1. A shaft that is open to the sky counts as deep, too.
  rockAround([x, y, z]) {
    const { world } = this, ring = [[2, 0], [-2, 0], [0, 2], [0, -2], [2, 2], [-2, -2], [2, -2], [-2, 2]];
    return ring.filter(([a, b]) => world.opaque[world.get(clamp(x + a, 0, world.X - 1), Math.min(y + 1, world.Y - 1), clamp(z + b, 0, world.Z - 1))]).length / ring.length;
  }

  doing(second = this.second) {
    if (this.saidFor !== this.timeline) { this.saidFor = this.timeline; this.said = wordsOf(this.film, this.timeline); }
    return wordsAt(this.said, second);
  }

  showBag(bag, held) {
    if (bag === this.bag && held === this.heldBefore) return;
    this.bag = bag; this.heldBefore = held; this.icons ??= new Map();
    this.place.bag.replaceChildren(...Object.entries(bag).filter(([, count]) => count > 0).map(([name, count]) => {
      const li = document.createElement("li"), icon = document.createElement("canvas"), label = document.createElement("b");
      if (!this.icons.has(name)) { const c = document.createElement("canvas"); drawIcon(c, name, this.renderer.tiles); this.icons.set(name, c); }
      icon.width = icon.height = 32; icon.getContext("2d").drawImage(this.icons.get(name), 0, 0);
      label.textContent = count > 1 ? count : ""; li.dataset.item = name; li.title = `${name.replaceAll("_", " ")}: ${count}`; li.classList.toggle("held", name === held);
      li.append(icon, label);
      return li;
    }));
  }

  // Jumps to a moment and lives through the second and a half before it, so that the air is not empty.
  seek(second, warm = 1.5) {
    const goal = clamp(second, 0, this.timeline.length);
    this.dust.clear();
    this.second = Math.max(0, goal - warm);
    this.applyFrame(Math.floor(this.timeline.frame(this.second)), true);
    this.renderer.refresh();
    const steps = Math.ceil((goal - this.second) * 30);
    for (let i = 0; i < steps; i++) { this.second = Math.min(goal, this.second + 1 / 30); this.advance(1 / 30); }
    this.second = goal; this.renderer.refresh();
    const p = this.film.playerAt(this.timeline.frame(goal)).pos.map(Math.floor);
    this.sky = this.world.sky[this.world.at(clamp(p[0], 0, this.world.X - 1), Math.min(p[1] + 1, this.world.Y - 1), clamp(p[2], 0, this.world.Z - 1))] / 15;
    this.rig.shot = null; this.enclosed = this.rockAround(p);
  }

  play(on = !this.playing) {
    if (on && this.second >= this.timeline.length) this.seek(0, 0);
    this.playing = on;
    $("play").textContent = on ? "Pause" : "Play";
    $("opening").hidden = true;
    this.stir();
  }

  // Controls fade while the film runs and nobody touches anything.
  stir() {
    document.body.classList.remove("idle");
    clearTimeout(this.idle);
    if (this.playing) this.idle = setTimeout(() => document.body.classList.add("idle"), 2800);
  }

  letGo() { this.manual = null; }

  // Dragging and pinching on a picture moves the camera of `whose` film.
  look(view, whose) {
    const fingers = new Map();
    let pinch = 0;
    const take = () => {
      if (whose.manual) return;
      const c = whose.director.camera(this.second), d = sub3(c.eye, add3(whose.film.playerAt(this.timeline.frame(this.second)).pos, [0, 1.2, 0]));
      const far = len3(d);
      whose.manual = { turn: Math.atan2(d[0], d[2]), tilt: Math.asin(clamp(d[1] / far, -0.9, 0.95)), far: clamp(far, 3, 90) };
      $("director").setAttribute("aria-pressed", "false");
    };
    view.addEventListener("pointerdown", (e) => { fingers.set(e.pointerId, [e.clientX, e.clientY]); view.setPointerCapture(e.pointerId); pinch = 0; this.stir(); });
    view.addEventListener("pointermove", (e) => {
      const before = fingers.get(e.pointerId);
      if (!before) return;
      const dx = e.clientX - before[0], dy = e.clientY - before[1];
      if (!whose.manual && fingers.size === 1 && Math.hypot(dx, dy) < 4) return;
      fingers.set(e.pointerId, [e.clientX, e.clientY]); take();
      if (fingers.size > 1) {
        const [a, b] = [...fingers.values()], now = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinch) whose.manual.far = clamp((whose.manual.far * pinch) / now, 2.5, 95);
        pinch = now; return;
      }
      whose.manual.turn -= dx * 0.006; whose.manual.tilt = clamp(whose.manual.tilt + dy * 0.005, -0.5, 1.45);
    });
    for (const kind of ["pointerup", "pointercancel"]) view.addEventListener(kind, (e) => { fingers.delete(e.pointerId); pinch = 0; });
    view.addEventListener("wheel", (e) => { e.preventDefault(); take(); whose.manual.far = clamp(whose.manual.far * Math.exp(e.deltaY * 0.001), 2.5, 95); }, { passive: false });
  }

  input() {
    this.look($("view"), this);
    addEventListener("pointermove", () => this.stir());
    const speeds = [0.5, 1, 2, 4];
    const actions = {
      play: () => this.play(), begin: () => this.play(true),
      director: () => { this.letGo(); $("director").setAttribute("aria-pressed", "true"); },
      length: () => {
        const f = this.timeline.frame(this.second); this.cut = !this.cut; this.direct(); this.seek(this.timeline.second(f), 0);
        $("length").textContent = this.cut ? "Short cut" : "Every step";
      },
      speed: () => { this.speed = speeds[(speeds.indexOf(this.speed) + 1) % speeds.length]; $("speed").textContent = `${this.speed}×`; },
    };
    for (const [id, run] of Object.entries(actions)) $(id).addEventListener("click", run);
    $("length").textContent = this.cut ? "Short cut" : "Every step";
    $("scrub").addEventListener("input", () => { $("opening").hidden = true; this.seek(($("scrub").value / 1000) * this.timeline.length, 0.5); });
    addEventListener("keydown", (e) => {
      if (e.target instanceof HTMLButtonElement || e.ctrlKey || e.metaKey || e.altKey) return;
      const keys = { " ": actions.play, k: actions.play, d: actions.director, l: actions.length, s: actions.speed,
        ArrowRight: () => this.seek(this.second + 3, 0.5), ArrowLeft: () => this.seek(this.second - 3, 0.5) };
      if (!keys[e.key] || (e.target === $("scrub") && e.key.startsWith("Arrow"))) return;
      e.preventDefault(); keys[e.key](); this.stir();
    });
  }

  // Runs the clock, and lowers the resolution when the machine cannot keep up.
  run() {
    let before = performance.now(), slow = 0, counted = 0;
    const tick = (now) => {
      const real = (now - before) / 1000, dt = Math.min(0.25, real);
      before = now;
      if (this.playing) {
        this.second = Math.min(this.timeline.length, this.second + dt * this.speed);
        if (this.second >= this.timeline.length) this.play(false);
      }
      if (this.playing || !this.calm) this.advance(dt);
      this.draw(dt);
      this.stats = { ...(this.stats ?? { frames: 0, seconds: 0 }) };
      this.stats.frames++; this.stats.seconds += real;
      slow += real; counted++;
      if (counted === 45 || slow > 1.2) {
        const { scale, shadow } = this.renderer.quality, each = slow / counted;
        if (each > 0.027 && !options.has("sharp") && !document.hidden) {
          if (shadow > 1024) this.renderer.setQuality({ scale, shadow: 1024, shadowEvery: each > 0.06 ? 4 : 2 });
          else if (scale > 0.4) this.renderer.setQuality({ ...this.renderer.quality, scale: Math.max(0.4, scale * (each > 0.06 ? 0.65 : 0.85)) });
        }
        slow = counted = 0;
      }
      this.ticking = requestAnimationFrame(tick);
    };
    this.ticking = requestAnimationFrame(tick);
  }
}

// The name, set in our own 5x7 letters: moss on top, roots below.
function drawLogo(canvas) {
  const letters = { D: "11110 10001 10001 10001 10001 10001 11110", E: "11111 10000 10000 11110 10000 10000 11111", P: "11110 10001 10001 11110 10000 10000 10000", R: "11110 10001 10001 11110 10100 10010 10001", O: "01110 10001 10001 10001 10001 10001 01110", T: "11111 00100 00100 00100 00100 00100 00100" };
  const word = "DEEPROOT", g = canvas.getContext("2d");
  canvas.width = word.length * 6 - 1; canvas.height = 13;
  [...word].forEach((letter, i) => letters[letter].split(" ").forEach((row, y) => [...row].forEach((bit, x) => {
    if (bit !== "1") return;
    const X = i * 6 + x;
    g.fillStyle = y === 0 ? (hash2(X, 2) < 0.4 ? "#b9ea7c" : "#83c65a") : y === 1 && hash2(X, 3) < 0.4 ? "#83c65a" : ["#fff7ec", "#ffeed3", "#ffe2b4", "#f7cf94", "#e6b478", "#cf9560", "#b0764c"][y];
    g.fillRect(X, y + 1, 1, 1);
    if (y === 6) for (let k = 0, at = X; k < hash2(X, 9) * 6; k++) { g.fillStyle = k < 2 ? "#8d5c43" : "#5f4256"; if (hash2(X, k, 4) < 0.3) at += hash2(X, k) < 0.5 ? 1 : -1; g.fillRect(at, 8 + k, 1, 1); }
  })));
  g.fillStyle = "#b9ea7c"; g.fillRect(43, 0, 1, 1); g.fillRect(45, 0, 1, 1);
}
