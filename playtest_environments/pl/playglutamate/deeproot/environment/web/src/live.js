"use strict";
// Live games: the same pictures as a film, one frame at a time, with keys, mouse and touch that send actions to
// `live.py`. The world stands still until somebody acts.

const PACE_LIVE = 0.15; // seconds that one step takes to show
const PACE_WAITING = 0.03, WAITED = 10; // the same while time passes, and how many steps are asked for at once
const EYES = 1; // the game measures reach from this height above the feet
const HINTS = {
  wood: "Press and hold on a tree trunk to cut it.", workbench: "Craft a workbench.",
  armour: "Craft an iron helm, plate and boots.",
  rootworld: "With an iron pick, dig through the dark rock at the bottom.", boss_down: "Cut the four glowing galls, then fight what wakes. Only an iron sword hurts it.",
  bloom: "Bring the heartseed back up to the sapling and plant it.",
};
const FINGERS = matchMedia("(pointer: coarse)").matches;
const DUSK = 360, DAWN = 760, DAY = 800; // steps from the start of a day; the game begins with one
const PUT_DOWN = ["workbench", "furnace", "torch"]; // made to be put down, so the next thing placed is that
const DEAR = [...PUT_DOWN, "log", "pale_log", "plank"];
const PRESS = 130; // milliseconds after which a press is no longer the start of looking around
// The help says what the device at hand can do: a phone has no keys and no right button.
const TOUCH = [
  ["Walk", "The arrows. Ahead is where you look"], ["Look", "Drag the picture, or pinch it"], ["Mine", "Press a block and hold. Dig goes down, Up lifts you by a block"], ["Place", "Tap a block in the bag, then tap where it goes"],
  ["Mine again", "Tap the button that says Place"], ["Attack", "Tap the creature, or Attack"], ["Craft, eat, wait", "The buttons below"],
];
const HOLE = { shuts: 0.35, opens: 0.55, steady: 0.35, far: 6 }; // room for a camera: below and above these shares, for so many seconds
// What somebody needs who has never played: what it is about, what is at stake, and enough keys to begin.
const FIRST = FINGERS ? [["Walk", "The arrows"], ["Look", "Drag the picture"], ["Cut, dig", "Press a block and hold"], ["Build", "The button Craft"]] : [["Walk", "W A S D or arrows"], ["Look", "Drag the picture"], ["Cut, dig", "Hold the mouse on a block"], ["Build", "C shows what you can craft"]];
const STORY = "You wake beside a sick sapling. Deep below, a worm is eating its roots. Gather, build, live through the nights, dig down to it, and bring back the seed that heals the tree. You have one life.";
const SLOW = { rate: 10, window: 3000, looks: 5 }; // pictures a second, milliseconds for one look, and how many looks
const HELP = [
  ["Walk", "W A S D or arrows"], ["Look", "Drag, scroll"], ["Mine", "Hold on a block, or Space for the one ahead"], ["Dig down", "X"],
  ["Place", "Right-click, or R ahead, B under your feet"], ["Choose a block", "1 to 9, or click it in the bag"], ["Attack", "F, or click a creature"],
  ["Craft", "C"], ["Eat", "E"], ["Plant the heartseed", "P"], ["Wait", "T, or the button Wait"], ["Cut the island open", "V"],
];

// Turns seconds into frames as they arrive.
class LiveTimeline {
  constructor(film) { this.film = film; this.at = Array.from({ length: film.count }, () => -PACE_LIVE); this.takes = this.at.map(() => PACE_LIVE); this.length = Infinity; }
  add(now, takes = PACE_LIVE) { this.at.push(Math.max(now, this.at.at(-1) + this.takes.at(-1))); this.takes.push(takes); }
  frame(second) {
    let f = this.at.length - 1;
    while (f > 0 && this.at[f] > second) f--;
    return f ? f - 1 + clamp((second - this.at[f]) / this.takes[f]) : 0;
  }
  second(frame) { return this.at[frame] === undefined ? Infinity : this.at[frame] + this.takes[frame]; }
  behind(now) { return this.at.at(-1) + this.takes.at(-1) - now; }
}

const LOGS = ["log", "pale_log"], POINT = { far: 22, up: 9, every: 0.4 }; // blocks to look at around the keeper, and seconds between two looks
const CLEAR = 2.2; // blocks around the keeper in which no leaf hides anything
const SECTION = { kind: "section" }; // lit as the films light a cut

class Live extends Player {
  constructor(state) {
    super(new Film(state.film));
    this.rules = state.rules; this.bot = state.bot; this.canPair = state.can_pair;
    this.keys = new Set(); this.tapped = new Set(); this.botSpeed = 1;
    this.#panel(); this.#start(state.news);
    this.playing = true;
    document.body.classList.add("live");
  }

  #start(news) {
    clearTimeout(this.ends); this.say.classList.remove("on");
    this.company?.start(); this.#offer();
    this.keys.clear(); this.tapped.clear(); this.once = this.hold = this.tap = this.hover = this.cutOpen = this.choice = null; this.inHole = false; this.turned = 0; this.seen = new Map(); this.aim = null; this.looked = 0; this.busy = false; this.pause = 0; this.#toggle(false);
    this.news = news; this.#showNews();
    // After a reload the game goes on where it was.
    this.applyFrame(this.film.count - 1, true);
    this.#behind();
  }

  direct() {
    this.timeline = new LiveTimeline(this.film);
    this.second = 0;
    this.director = { shotAt: () => null };
    this.manual = { turn: 0, tilt: 0.42, far: innerWidth < innerHeight ? 12 : 8 };
  }

  labels() {
    super.labels();
    $("badge").hidden = true;
    $("facts").textContent = `Seed ${this.film.json.seed}`;
    $("opening").hidden = true;
  }

// Start behind the keeper, or as near to that as there is room for the camera.
  #behind() {
    const trunks = this.#blocksNear(LOGS), ahead = (eye, target) => trunks.some((c) => { const to = add3(c, [0.5, 0.5, 0.5]); return dot3(unit3(sub3(to, eye)), unit3(sub3(target, eye))) > 0.94 && this.#inSight(eye, c); });
    const player = this.film.playerAt(this.film.count - 1), back = ((player.yaw + 180) * Math.PI) / 180;
    // From 0 to 1: how much of the scene around the keeper is seen past trunks and leaves, the keeper counting most.
    const open = (turn, tilt) => {
      Object.assign(this.manual, { turn, tilt });
      const { eye, target } = super.manualView(player), right = [Math.cos(turn), 0, -Math.sin(turn)];
      let seen = 0, all = 0;
      for (const w of [-3, -1.5, 0, 1.5, 3]) for (const h of [-0.6, 0.6, 2]) {
        const to = add3(add3(target, right, w), [0, h, 0]), weight = w ? 1 : 4;
        seen += weight * (this.world.reach(eye, to) / len3(sub3(to, eye))); all += weight;
      }
      // The first thing to do is to cut a tree, so one of them had better be in the picture.
      return this.world.blocksView(eye) ? 0 : seen / all + (this.film.milestones.length || !ahead(eye, target) ? 0 : 0.3);
    };
    const views = [];
    for (let off = -3; off <= 3.01; off += 0.3) for (const tilt of [0.42, 0.6, 0.8]) views.push({ turn: back + off, tilt, score: open(back + off, tilt) - Math.abs(off) * 0.03 - (tilt - 0.42) * 0.25 });
    const { turn, tilt } = views.sort((a, b) => b.score - a.score)[0];
    Object.assign(this.manual, { turn, tilt });
  }

  #panel() {
    const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
    this.make = make;
    const button = (label, run, title = "") => { const b = make("button", { type: "button", textContent: label, title }); b.addEventListener("click", () => { run(b); b.blur(); }); return b; };
    this.goal = make("p", { id: "goal" }); this.say = make("p", { id: "say", role: "status" });
    this.craft = make("section", { id: "craft", hidden: true });
    const card = (id, title, rows) => make("div", { id }, make("h2", { textContent: title }), make("dl", {}, ...rows.flatMap(([a, b]) => [make("dt", { textContent: a }), make("dd", { textContent: b })])));
    this.help = make("section", { id: "help", hidden: Boolean(this.bot) }, card("first", "Heal the tree", FIRST), card("keys", "Time stands still until you act", FINGERS ? TOUCH : HELP), card("duties", "You and the bot", DUTIES),
      make("div", { className: "actions" }, this.starting = button("Start", () => { this.help.hidden = true; }), this.pairing = button("", () => this.#restart(!this.film.partner)),
        this.turning = button("", () => this.#card($("first").hidden && !$("keys").hidden ? "duties" : "keys"))));
    this.pairing.id = "pairing"; this.starting.id = "starting"; this.pairing.title = "It gathers, digs and fights beside you. If one of you falls, the game is over for both";
    this.help.querySelector("#first h2").after(make("p", { textContent: STORY }), make("p", { className: "still", textContent: "Time stands still until you act." }));
    this.about = make("p", { id: "about", textContent: "Or not alone: the bot gathers, digs and fights beside you. If one of you falls, the game is over for both." }); this.help.querySelector("#first").append(this.about);
    this.end = make("section", { id: "end", hidden: true }, make("h2"), make("p"), make("div", {}, button("Watch it as a film", () => this.#openFilm()), this.again = button("This world again", () => this.#restart(undefined, this.film.json.seed)), button("Another world", () => this.#restart()), this.helped = button("Another, with the bot", () => this.#restart(true))));
    this.pointer = make("i", { id: "point", hidden: true, ariaHidden: "true" });
    document.body.append(this.pointer, this.goal, this.say, this.craft, this.help, this.end);
    const tools = make("div", { id: "tools" });
    if (this.bot) {
      this.playButton = button("Pause", () => { this.watching = !this.watching; this.playButton.textContent = this.watching ? "Pause" : "Play"; });
      this.watching = true;
      tools.append(this.playButton, button("1×", (b) => { this.botSpeed = { 1: 2, 2: 5, 5: 1 }[this.botSpeed]; b.textContent = `${this.botSpeed}×`; }, "Speed"));
    } else {
      this.placeButton = button("Mine", () => this.#toggle(), "What a tap on a block does"); this.placeButton.className = "touch";
      tools.append(button("Craft", () => this.#recipes()), button("Attack", () => { this.once = ["attack"]; }), button("Eat", () => { this.once = ["eat"]; }), this.placeButton, this.waitButton = button("Wait", () => this.#letPass(!this.passing), "Let time pass until something happens")); this.waitButton.className = "wait";
      const pad = make("div", { id: "pad" });
      for (const [label, key, name] of [["▲", "w", "Ahead"], ["◀", "a", "Left"], ["▼", "s", "Back"], ["▶", "d", "Right"], ["Dig", "x", "Dig down"]]) {
        const b = make("button", { type: "button", textContent: label, className: key }); b.setAttribute("aria-label", name);
        b.addEventListener("pointerdown", (e) => { e.preventDefault(); this.keys.add(key); this.tapped.add(key); });
        for (const kind of ["pointerup", "pointerleave", "pointercancel"]) b.addEventListener(kind, () => this.keys.delete(key));
        pad.append(b);
      }
      const up = make("button", { type: "button", textContent: "Up", className: "b" }); up.setAttribute("aria-label", "Put a block under your feet"); up.addEventListener("click", () => this.#lift()); pad.append(up);
      document.body.append(pad);
    }
    tools.append(this.cutButton = button("Cut open", () => this.#cut(), "Open the island in front of the keeper. In a hole it opens by itself"), button("Film", () => this.#openFilm(), "Watch this run so far as a film"),
      button("New world", () => this.#restart()));
    if (!this.bot) tools.append(button("Help", () => this.#helpAgain()));
    $("controls").append(tools);
    if (this.canPair) this.company = new Company(this);
  }

  // The card has two sides when you play together.
  // Before those comes a short one, for the first look.
  #card(side) {
    for (const one of ["first", "keys", "duties"]) $(one).hidden = one !== side;
    this.turning.hidden = side === "keys" && !this.film.partner; this.turning.textContent = side === "keys" ? "You and the bot" : side === "first" ? "All the controls" : "How to play";
  }
  #helpAgain() { if (this.help.hidden && !$("first").hidden) this.#card("keys"); this.help.hidden = !this.help.hidden; }

  // The help card also changes between playing alone and playing with the bot.
  #offer() {
    this.#card(this.film.partner ? "duties" : this.film.count > 1 ? "keys" : "first"); this.about.hidden = !this.canPair;
    this.pairing.hidden = !this.canPair;
    this.pairing.textContent = this.film.partner ? "Play alone instead" : "Play with the bot";
  }

  #toggle(on = !this.placing) { this.placing = on; if (this.placeButton) this.placeButton.textContent = on ? "Place" : "Mine"; }
  #recipes() { this.craft.hidden = !this.craft.hidden; this.help.hidden ||= !this.craft.hidden; }
  // In a hole the island is cut open by itself. Whoever asks for the other thing gets it, until they ask again.
  get isCut() { return this.cutOpen ?? this.inHole; }
  #cut() { const wish = !this.isCut; this.cutOpen = wish === this.inHole ? null : wish; this.#markCut(); }
  #markCut() { this.cutButton?.setAttribute("aria-pressed", String(this.isCut)); }

  // How much room there is around the keeper, from 0 to 1. The same for every way to look, so turning changes nothing.
  room(player) {
    const chest = add3(player.pos, [0, 1.2, 0]); let sum = 0;
    for (let k = 0; k < 8; k++) { const a = (k * Math.PI) / 4; sum += this.world.reach(chest, add3(chest, [Math.sin(a) * HOLE.far, HOLE.far * 0.4, Math.cos(a) * HOLE.far]), true); }
    return sum / 8 / (HOLE.far * Math.hypot(1, 0.4));
  }

  // Two in one hole: the camera turns once, so that neither stands behind the other. Turning away again is up to you.
  #showBoth({ pos }) {
    const other = this.inHole && this.film.partner?.playerAt(this.timeline.frame(this.second)).pos, d = other ? sub3(other, pos) : [9, 9, 9];
    if (!this.inHole) this.both = false;
    if (this.both || Math.abs(d[1]) > 1.5 || Math.max(Math.abs(d[0]), Math.abs(d[2])) > 2.5 || Math.hypot(d[0], d[2]) < 0.6) return;
    this.both = true;
    const { turn } = this.manual, alongX = Math.abs(d[0]) > Math.abs(d[2]);
    if (alongX === Math.abs(Math.sin(turn)) > Math.abs(Math.cos(turn))) this.manual.turn = alongX ? (Math.cos(turn) >= 0 ? 0 : Math.PI) : Math.sin(turn) >= 0 ? Math.PI / 2 : -Math.PI / 2;
  }

  // Only what lasts a moment counts, so a pit that is crossed or a step out and in again does not flicker.
  #feelHole(dt, player) {
    const room = this.room(player), now = room < (this.inHole ? HOLE.opens : HOLE.shuts);
    this.turned = now === this.inHole ? 0 : this.turned + dt;
    this.#showBoth(player);
    if (this.turned > HOLE.steady) { this.inHole = now; this.turned = 0; this.#markCut(); this.#showGoal(); }
  }

  // Everything the player does comes through here, one action at a time.
  input() {
    const view = $("view"), fingers = new Map();
    let pinch = 0, moved = false;
    const chart = { ArrowUp: "w", ArrowDown: "s", ArrowLeft: "a", ArrowRight: "d" };
    addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey || e.target instanceof HTMLButtonElement && (e.key === " " || e.key === "Enter")) return;
      const key = chart[e.key] ?? e.key.toLowerCase();
      if (this.bot) { if (key === "v") this.#cut(); return; }
      if (this.film.partner) {
        const word = Object.keys(ORDERS).find((w) => ORDERS[w][1] === key);
        if (word && !e.repeat) { this.company.tell(word); return; }
        if (key === "g") { this.keys.add(key); if (!e.repeat) this.tapped.add(key); this.help.hidden = true; return; }
      }
      const single = { f: ["attack"], e: ["eat"], p: ["plant"], t: ["wait"], r: ["place", { block: this.#block() }] };
      if ("wasd ".includes(key) || key === "x") { this.keys.add(key); if (!e.repeat) this.tapped.add(key); this.help.hidden = true; e.preventDefault(); }
      else if (key === "b") { if (!e.repeat) this.#lift(); }
      else if (key === "r" && !this.#block()) { if (!e.repeat) this.#tell("No blocks to place"); }
      else if (single[key]) { if (!e.repeat || key === "f" || key === "t") this.once = single[key]; e.preventDefault(); }
      else if (key === "c") this.#recipes();
      else if (key === "v") this.#cut();
      else if (key === "h" || key === "escape") { if (key === "h") this.#helpAgain(); else this.help.hidden = this.craft.hidden = true; }
      else if (/^[1-9]$/.test(key)) this.#choose(this.#blocksInBag()[key - 1]);
    });
    addEventListener("keyup", (e) => this.keys.delete(chart[e.key] ?? e.key.toLowerCase()));
    addEventListener("blur", () => { this.keys.clear(); this.tapped.clear(); this.hold = null; });
    $("bag").addEventListener("click", (e) => this.#choose(e.target.closest("li")?.dataset.item));
    view.addEventListener("contextmenu", (e) => { e.preventDefault(); this.#place(this.#pick(e)); });
    view.addEventListener("pointerdown", (e) => {
      fingers.set(e.pointerId, [e.clientX, e.clientY]); view.setPointerCapture(e.pointerId); pinch = 0; moved = false;
      if (e.button !== 0 || this.bot) return;
      this.help.hidden = true;
      const hit = this.#pick(e);
      if (hit?.mob) this.once = ["attack", { id: hit.mob }];
      else if (this.placing && hit && e.pointerType !== "mouse") this.tap = hit;
      // Looking around begins like a press, and must neither strike nor scold.
      else if (hit) { this.pressed = hit; this.pressing = setTimeout(() => { if (this.pressed?.near) { this.hold = this.pressed.cell; this.pressed = null; } }, PRESS); }
    });
    view.addEventListener("pointermove", (e) => {
      const before = fingers.get(e.pointerId);
      if (!before) { this.hover = this.bot ? null : this.#pick(e); return; }
      const dx = e.clientX - before[0], dy = e.clientY - before[1];
      if (!moved && Math.hypot(dx, dy) < 7) return;
      moved = true; this.hold = this.tap = this.pressed = null; clearTimeout(this.pressing);
      fingers.set(e.pointerId, [e.clientX, e.clientY]);
      if (fingers.size > 1) {
        const [a, b] = [...fingers.values()], now = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinch) this.manual.far = clamp((this.manual.far * pinch) / now, 2.5, 95);
        pinch = now; return;
      }
      this.manual.turn -= dx * 0.006; this.manual.tilt = clamp(this.manual.tilt + dy * 0.005, -0.5, 1.45);
    });
    for (const kind of ["pointerup", "pointercancel"]) view.addEventListener(kind, (e) => {
      fingers.delete(e.pointerId); pinch = 0; clearTimeout(this.pressing);
      // A short press is one blow.
      if (this.pressed && !this.pressed.near) this.#tell("Too far away. Walk closer");
      else if (this.pressed && kind === "pointerup") this.once = ["mine", { at: this.pressed.cell }];
      this.hold = this.pressed = null;
      if (this.tap && kind === "pointerup") this.#place(this.tap);
      this.tap = null;
    });
    view.addEventListener("wheel", (e) => { e.preventDefault(); this.manual.far = clamp(this.manual.far * Math.exp(e.deltaY * 0.001), 2.5, 95); }, { passive: false });
  }

  #blocksInBag() { return Object.keys(this.film.inventories.at(-1)).filter((name) => this.rules.placeable.includes(name)); }
  // What goes down next: the chosen block while there is one, or else earth and stone before what is needed for crafting.
  #block() { const have = this.#blocksInBag(); return have.includes(this.choice) ? this.choice : have.find((name) => !DEAR.includes(name)) ?? have[0]; }
  // A block under your own feet lifts you by one.
  #lift() {
    const [x, y, z] = this.film.frames.at(-1).player.pos.map(Math.floor);
    if (this.world.solid(x, y + 2, z)) { this.#tell("There is a block above you. Cut it first"); return; }
    const plain = this.#blocksInBag().find((name) => !DEAR.includes(name)), block = PUT_DOWN.includes(this.choice) && plain ? plain : this.#block(); if (block) this.once = ["place", { block, at: this.film.frames.at(-1).player.pos.map(Math.floor) }]; else this.#tell("No blocks to place"); }
  // Time passes until something happens or you do something.
  #letPass(on) { if (this.film.partner) { this.company.passing(on); return; } this.passing = on; this.waitButton?.setAttribute("aria-pressed", String(on)); this.help.hidden ||= on; }
  #choose(name) { if (name && this.rules.placeable.includes(name)) { this.choice = name; this.#toggle(true); this.#tell(`Placing ${name.replaceAll("_", " ")}`); } }
  #place(hit) {
    if (this.bot || !hit?.free) return;
    const block = this.#block();
    if (!block) { this.#tell("No blocks to place"); return; }
    this.once = ["place", { block, at: hit.free }];
  }

  // Leaves that the picture leaves out, so that a press goes to what is seen behind them.
  #clearedLeaf(q, eye) {
    if (!this.world.looks[this.world.get(...q.map(Math.floor))]?.leafy) return false;
    if (len3(sub3(q, eye)) < 3) return true;
    const d = sub3(add3(this.film.playerAt(this.timeline.frame(this.second)).pos, [0, 1, 0]), eye), v = sub3(q, eye), t = (v[0] * d[0] + v[1] * d[1] + v[2] * d[2]) / len3(d) ** 2;
    return t < 1.05 && len3(sub3(q, add3(eye, d, t))) < CLEAR * mix(0.35, 1, clamp(t));
  }

  // What the mouse is on: a creature, or a block and the free cell in front of it.
  #pick(e) {
    const lens = this.renderer.lens;
    if (!lens) return null;
    const box = $("view").getBoundingClientRect(), [px, py, pz] = this.film.frames.at(-1).player.pos;
    const far = M.point(lens.inverse, [((e.clientX - box.left) / box.width) * 2 - 1, 1 - ((e.clientY - box.top) / box.height) * 2, 1]);
    const ray = unit3(sub3(far, lens.eye)), mobs = this.film.frames.at(-1).mobs ?? [], world = this.world;
    let free = null;
    for (let s = 0; s < 70; s += 0.05) {
      const q = add3(lens.eye, ray, s), cell = q.map(Math.floor);
      const mob = mobs.find((m) => Math.abs(q[0] - m.pos[0]) < 0.5 && Math.abs(q[2] - m.pos[2]) < 0.5 && q[1] > m.pos[1] && q[1] < m.pos[1] + (m.kind === "husk" ? 2 : 1));
      if (mob) return { mob: mob.id };
      const [x, y, z] = cell;
      if (this.#clearedLeaf(q, lens.eye)) continue;
      if (x < 0 || z < 0 || y < 0 || x >= world.X || z >= world.Z || y >= world.Y) continue;
      const shape = world.shape[world.shown[world.at(x, y, z)]];
      if (shape === "none" || shape === "water") { free = cell; continue; }
      const gap = (x + 0.5 - px) ** 2 + (y - py - EYES) ** 2 + (z + 0.5 - pz) ** 2;
      return { cell, free, near: gap <= this.rules.reach };
    }
    return null;
  }

  // The next action, from what is pressed right now.
  #wish() {
    if (this.once) { const action = this.once; this.once = null; if (!action[1]?.say) this.#letPass(false); return action; }
    if (this.hold) {
      this.#letPass(false);
      if (this.world.shape[this.world.get(...this.hold)] !== "none") return ["mine", { at: this.hold }];
      this.hold = null;
    }
    // However short a press was, it counts for one step.
    const keys = new Set([...this.keys, ...this.tapped]), here = this.film.frames.at(-1).player.pos.map(Math.floor);
    this.tapped.clear();
    if (this.passing && keys.size) this.#letPass(false);
    if (keys.has("g") && this.film.partner) return this.company.grip();
    const under = this.world.names[this.world.get(here[0], here[1] - 1, here[2])];
    if (keys.has("x") && PUT_DOWN.includes(under)) { this.keys.delete("x"); this.#tell(`You stand on your ${under}. Step aside to dig`); return null; }
    if (keys.has("x")) return ["mine", { at: [here[0], here[1] - 1, here[2]] }];
    if (keys.has(" ")) return ["mine", {}];
    const ahead = (keys.has("w") ? 1 : 0) - (keys.has("s") ? 1 : 0), right = (keys.has("d") ? 1 : 0) - (keys.has("a") ? 1 : 0);
    if (!ahead && !right) return this.passing ? ["wait"] : null;
    // Keys follow the camera; the game knows four directions.
    const { turn } = this.manual, x = -Math.sin(turn) * ahead + Math.cos(turn) * right, z = -Math.cos(turn) * ahead - Math.sin(turn) * right;
    return ["move", { dir: Math.abs(x) > Math.abs(z) ? (x > 0 ? "east" : "west") : z > 0 ? "south" : "north" }];
  }

  async #ask(path, body) {
    const answer = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await answer.json();
    if (!answer.ok) throw new Error(data.error);
    return data;
  }

  async #act(path, body) {
    this.busy = true;
    try {
      const { frames, news } = await this.#ask(path, body);
      for (const { mining, done, ...frame } of frames) {
        if (this.film.partner) this.company.hear(frame, this.film.frames.at(-1).player);
        this.film.push(frame, mining); this.timeline.add(this.second, path === "/api/wait" ? PACE_WAITING : PACE_LIVE);
        if (!done) this.pause = 0.25;
        this.#after(frame);
      }
      this.news = news; this.#showNews();
      // What is refused once is refused again, and every blow would cost a step.
      if (news.message && body.name === "mine") { this.hold = null; this.keys.delete("x"); this.keys.delete(" "); }
    } catch (error) {
      this.#tell(error instanceof TypeError ? "The game has stopped answering. Is live.py still running?" : error.message);
      this.pause = 1;
    }
    this.busy = false;
  }

  // What a step changes for the next one.
  #after({ player, events = [], set = [] }) {
    const before = this.film.frames.at(-2)?.player, made = events.find((e) => e.kind === "craft" && !e.player && PUT_DOWN.includes(e.item));
    const blow = events.findLast((e) => e.kind === "hurt" && !e.player); if (blow) this.struck = this.#blow(blow.by, player.pos);
    if (this.hold && set.some(([x, y, z]) => String([x, y, z]) === String(this.hold))) this.hold = null; // it broke
    if (made) this.#choose(made.item);
    else if (PUT_DOWN.includes(this.choice) && !this.#blocksInBag().includes(this.choice)) { this.choice = null; this.#toggle(false); }
    if (this.passing && !this.film.partner && (player.health < before?.health || events.some((e) => ["milestone", "dusk", "dawn", "death"].includes(e.kind)))) this.#letPass(false);
  }

  // Who or what hurt you, from which side as you look, and what helps.
  #blow(by, [x, , z]) {
    const said = { hunger: "You are starving. Eat something", ember: "The ember burns you. Get out of it", fall: "You fell too far. More than three blocks hurt", blight: "The air down here wounds you without all three pieces of armour" }[by];
    if (said) return said;
    const who = (this.film.frames.at(-1).mobs ?? []).filter((m) => m.kind === by).map((m) => [m.pos[0] - x, m.pos[2] - z]).sort((a, b) => Math.hypot(...a) - Math.hypot(...b))[0];
    const { turn } = this.manual, [dx, dz] = who ?? [0, 0], ahead = -Math.sin(turn) * dx - Math.cos(turn) * dz, right = Math.cos(turn) * dx - Math.sin(turn) * dz;
    const side = !who || Math.hypot(dx, dz) < 0.6 ? "" : Math.abs(ahead) >= Math.abs(right) ? (ahead > 0 ? ", in front of you" : ", behind you") : right > 0 ? ", on your right" : ", on your left";
    return `${by === "gnaw" ? "The worm" : `A ${by.replaceAll("_", " ")}`} strikes you${side}. ${FINGERS ? "Tap it, or Attack" : "F strikes back"}`;
  }

  // With the bot or without it, as before if nothing else is said.
  async #restart(together = Boolean(this.film.partner), seed = null) {
    if (this.news.status === "playing" && this.film.count > 30 && !confirm("Leave this world? The run so far is lost.")) return;
    if (this.leaving) return;
    this.leaving = true;
    try {
      // A step that is still on its way belongs to the old world.
      while (this.busy) await new Promise((done) => setTimeout(done, 10));
      this.busy = true;
      const { film, news } = await this.#ask("/api/new", { ...(this.canPair ? { together } : {}), ...(seed === null ? {} : { seed }) });
      this.film = new Film(film);
      this.world.become(this.film); this.dust.clear(); this.rig.shot = null;
      this.frame = 0; this.sky = 1; this.craft.hidden = this.end.hidden = true;
      this.direct(); this.labels(); this.#start(news);
    } catch (error) { this.busy = false; this.#tell(error.message); }
    this.leaving = false;
  }

  // The window opens at the click, as browsers block one that comes later, and gets the film when it is there.
  async #openFilm() {
    const tab = open("", "_blank");
    if (!tab) { this.#tell("The browser did not allow a new window"); return; }
    try {
      const answer = await fetch("/api/film");
      if (!answer.ok) throw new Error("There is no film");
      tab.location = URL.createObjectURL(new Blob([await answer.text()], { type: "text/html" }));
    } catch (error) { tab.close(); this.#tell(error.message); }
  }

  #tell(text, bad = false) { this.say.textContent = text; this.say.classList.toggle("bad", bad); this.say.classList.add("on"); clearTimeout(this.quiet); this.quiet = setTimeout(() => this.say.classList.remove("on"), 2600); }

  // The blocks of these kinds around the keeper, the nearest first.
  #blocksNear(names, up = POINT.up) {
    const { world } = this, [px, py, pz] = this.film.frames.at(-1).player.pos, ids = new Set(names.map((n) => world.names.indexOf(n))), found = [];
    for (let y = Math.max(0, Math.floor(py) - up); y <= Math.min(world.Y - 1, py + up); y++)
      for (let z = Math.max(0, Math.floor(pz) - POINT.far); z <= Math.min(world.Z - 1, pz + POINT.far); z++)
        for (let x = Math.max(0, Math.floor(px) - POINT.far); x <= Math.min(world.X - 1, px + POINT.far); x++) if (ids.has(world.get(x, y, z))) found.push([x, y, z]);
    const far = ([x, y, z]) => Math.hypot(x + 0.5 - px, z + 0.5 - pz) + Math.abs(y - py) * 1.5;
    return found.sort((a, b) => far(a) - far(b));
  }
  // Nothing that the picture shows lies between: neither rock nor leaves. What is cut away does not count.
  #inSight(eye, [x, y, z]) {
    const { world } = this, to = [x + 0.5, y + 0.5, z + 0.5], d = sub3(to, eye), steps = Math.ceil(len3(d) / 0.2);
    for (let s = 1; s <= steps; s++) {
      const [a, b, c] = add3(eye, d, s / steps).map(Math.floor);
      if (a === x && b === y && c === z) return true;
      if (a >= 0 && b >= 0 && c >= 0 && a < world.X && b < world.Y && c < world.Z && world.shape[world.shown[world.at(a, b, c)]] === "cube") return false;
    }
    return true;
  }

  // Points to what the hint names, but only to what has been in the picture: the page tells nothing that nobody has seen.
  #look(dt) {
    this.looked -= dt;
    const { lens } = this.renderer;
    if (this.bot || !lens || this.looked > 0) return;
    this.looked = POINT.every;
    const near = this.wanted ? this.#blocksNear(this.wanted) : [];
    this.aim = null;
    const prey = (this.film.frames.at(-1).mobs ?? []).filter((m) => m.kind === this.hunting).map((m) => m.pos.map(Math.floor));
    for (const cell of [...near, ...prey]) {
      const key = String(cell), [x, y, z] = M.point(lens.view, add3(cell, [0.5, 0.5, 0.5]));
      if (!this.seen.has(key) && Math.abs(x) < 0.95 && Math.abs(y) < 0.95 && z < 1 && this.#inSight(lens.eye, cell)) this.seen.set(key, true);
      if (this.seen.has(key)) { this.aim = cell; break; }
    }
  }

  // A mark over the thing, or an arrow at the edge of the picture on the side where it is.
  #point() {
    const { aim, pointer } = this, shown = Boolean(aim) && this.news.status === "playing" && this.help.hidden && this.craft.hidden;
    pointer.hidden = !shown;
    if (!shown) return;
    const { x, y, box } = this.onScreen(add3(aim, [0.5, 1.35, 0.5])), out = x < box.left + 24 || x > box.right - 24 || y < box.top + 60 || y > box.bottom - 170;
    const middle = [box.left + box.width / 2, box.top + box.height * 0.45], turn = Math.atan2(y - middle[1], x - middle[0]);
    // On the edge of an oval, clear of the buttons.
    const at = out ? [middle[0] + Math.cos(turn) * (box.width / 2 - 34), middle[1] + Math.sin(turn) * box.height * 0.27] : [x, y];
    pointer.classList.toggle("out", out);
    pointer.style.translate = `${at[0]}px ${at[1]}px`; pointer.style.rotate = out ? `${turn - Math.PI / 2}rad` : "0rad";
  }

  // What to do for the first workbench, in the numbers of the server.
  #hint(next) {
    this.wanted = next === "wood" ? LOGS : null; this.hunting = "";
    const recipe = (item) => this.news.recipes.find((r) => r.item === item), [name, needed, have] = recipe("workbench").needs[0], { step, player } = this.film.frames.at(-1), now = step % DAY;
    // What threatens comes first: the night for whoever stands in the open, and hunger by day.
    const dusk = now >= DUSK - 60 && now < DAWN, open = !this.inHole && player.pos[1] > 20;
    if (next === "first_night" && (dusk || !this.#foodHint())) { this.wanted = null; this.hunting = ""; return this.#nightHint(next, recipe); }
    if (dusk && open) { this.wanted = null; return this.#nightHint(next, recipe); }
    const hungry = this.#foodHint(); if (hungry) return hungry;
    if (next === "stone_tools") return this.#stoneHint(recipe);
    if (next === "iron") return this.#ironHint(recipe);
    if (next !== "workbench" || have >= needed) return (this.film.partner && TOGETHER[next]) || HINTS[next];
    if (!recipe(name).ready) this.wanted = LOGS;
    return recipe(name).ready ? `Craft planks: ${have} of ${needed}.` : `Cut one more log: ${have} of ${needed} planks.`;
  }

  // What is still missing of so many stones. The way back up to the workbench takes blocks, too, and a shaft yields no more
  // than it costs, so the rest has to come out of its walls.
  #stoneLeft(needed, what) {
    const bag = this.film.inventories.at(-1), y = Math.floor(this.film.frames.at(-1).player.pos[1]), [bench] = this.#blocksNear(["workbench"], 30), climb = bench ? Math.max(0, bench[1] - y) : 0;
    const spare = Object.entries(bag).reduce((sum, [name, n]) => sum + (this.rules.placeable.includes(name) && !DEAR.includes(name) && name !== "stone" ? n : 0), 0), { stone = 0 } = bag, all = needed + Math.max(0, climb - spare);
    if (stone >= all) return "";
    const [x, , z] = this.film.frames.at(-1).player.pos.map(Math.floor), walls = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => [0, 1].some((up) => this.world.names[this.world.get(x + a, y + up, z + b)] === "stone"));
    return walls && climb > 1 ? `Stone: ${stone} of ${all}, for ${what} and the way up. ${FINGERS ? "Press" : "Hold the mouse on"} the stone walls beside you.` : `Stone: ${stone} of ${all}. ${climb > 1 ? "" : "It lies under the soil. "}Hold ${FINGERS ? "Dig" : "X"} to dig down.`;
  }

  // One thing at a time on the way to the stone pick.
  #stoneHint(recipe) {
    const bag = this.film.inventories.at(-1), { near } = recipe("wood_pick"), { plank = 0 } = bag, stones = this.#stoneLeft(4, "the pick"), wood = (n, what) => (this.wanted = bag.log ? null : LOGS, bag.log ? `Craft planks. ${what} takes ${n}.` : `Cut another log: ${what.toLowerCase()} takes ${n} planks, and you have ${plank}.`);
    this.wanted = near ? null : ["workbench"];
    if (!near && bag.workbench) return this.#putDown("workbench");
    if (!bag.wood_pick) return plank < 4 ? wood(4, "A wood pick") : near ? "Craft a wood pick." : "Go back to the workbench and craft a wood pick.";
    if (stones) { this.wanted = null; return stones; }
    if (plank < 2) return wood(2, "A stone pick");
    return near ? "Craft a stone pick." : `Go back to the workbench and craft a stone pick. ${FINGERS ? "Up" : "B"} puts a block under your feet, and lifts you out of a hole.`;
  }

  // In a shaft there is no room beside you, and under your feet it would be in the way.
  #putDown(what) { this.choice ??= what; return `Put the ${what} down: ${this.inHole ? `climb out with ${FINGERS ? "Up" : "B"} first` : `${FINGERS ? "tap" : "right-click"} the ground beside you`}.`; }

  // On the way to the first ingot.
  #ironHint(recipe) {
    const bag = this.film.inventories.at(-1), { coal = 0, iron_ore: iron = 0 } = bag, dig = FINGERS ? "Dig" : "X";
    const home = recipe("wood_pick").near, fire = recipe("ingot").near, built = this.film.events.some((e) => e.kind === "craft" && e.name === "furnace" && !e.player);
    if (!built) {
      const stones = this.#stoneLeft(10, "a furnace");
      if (stones) return stones;
      if (home) return "Craft a furnace.";
      this.wanted = ["workbench"];
      return `Go back to the workbench and craft a furnace. ${FINGERS ? "Up" : "B"} lifts you out of a hole.`;
    }
    if (bag.furnace) return this.#putDown("furnace");
    if (!coal || !iron) {
      this.wanted = [...(coal ? [] : ["coal_ore"]), ...(iron ? [] : ["iron_ore"])];
      const what = coal ? "iron: orange specks in the stone, deeper than coal" : iron ? "coal: black specks in the stone" : "coal and iron: black and orange specks in the stone, the orange ones deeper";
      const [x, y, z] = this.film.frames.at(-1).player.pos.map(Math.floor), bottom = this.world.names[this.world.get(x, y - 1, z)] === "deeprock";
      return `Find ${what}. ${bottom ? "Only an iron pick gets deeper than this, so dig sideways" : `Dig down with ${dig}, then sideways`}.`;
    }
    if (fire) return "Craft an ingot.";
    this.wanted = ["furnace"];
    return "You have coal and iron. Go back to the furnace and craft an ingot.";
  }

  // Below 12 no wound heals, and at 0 you starve. Who is deep down has time until it gets low.
  #foodHint() {
    const { food, pos } = this.film.frames.at(-1).player, deep = pos[1] <= 20, bag = this.film.inventories.at(-1);
    if (food >= 12) return "";
    const has = this.rules.food.find((name) => bag[name]);
    if (has) return `You are hungry, and wounds do not heal. Eat the ${has.replaceAll("_", " ")}: ${FINGERS ? "the button Eat" : "E"}.`;
    if (deep && food > 6) return "";
    this.wanted = ["berry_bush"]; this.hunting = "puffling";
    return `You are hungry, and wounds do not heal. ${this.inHole ? `Climb out with ${FINGERS ? "Up" : "B"}, then pick` : "Pick"} a bush with red berries, or strike a puffling${FINGERS ? "" : " with F"} for its meat.`;
  }

  // Husks reach nobody who stands three blocks down, even without a lid: 37 of 40 worlds, against 3 of 20 in the open.
  #nightHint(next, recipe) {
    const now = this.film.frames.at(-1).step % DAY, left = (DUSK - now + DAY) % DAY, dig = `dig yourself in with ${FINGERS ? "Dig" : "X"}, three blocks deep`;
    if (now >= DUSK && now < DAWN) return this.inHole ? `Dawn comes in ${DAWN - now} steps. Down here husks do not reach you: ${this.film.partner ? "let time pass" : "Wait"}, or go on digging for coal and iron.` : `It is night. Husks hunt you in the open: ${dig}. Dawn comes in ${DAWN - now} steps.`;
    if (!this.inHole && (left <= 60 || next !== "first_night")) return `Night falls in ${left} steps. By then, ${dig}. Husks cannot reach you there.`;
    const early = this.#ironHint(recipe);
    return `Night falls in ${left} steps. Until then, ${early[0].toLowerCase()}${early.slice(1)}`;
  }

  #showGoal() {
    const { make } = this, next = Object.keys(TITLES)[this.film.milestones.length];
    this.goal.replaceChildren(...(next ? [make("strong", { textContent: `Next: ${titleOf(next)[0]}` }), document.createTextNode(this.bot ? `Played by ${this.bot}` : this.#hint(next))] : []));
  }

  #showNews() {
    const { message, status, recipes } = this.news, { make } = this, next = Object.keys(TITLES)[this.film.milestones.length];
    if (message && !this.bot) this.#tell(message[0].toUpperCase() + message.slice(1).replace(/ of tier ([123])/, (_, tier) => ` of ${["wood", "stone", "iron"][tier - 1]}${tier < 3 ? " or better" : ""}`));
    if (this.struck) { this.#tell(this.struck, true); this.struck = null; }
    this.#showGoal();
    this.company?.news(this.news);
    if (status !== "playing" && this.end.hidden) {
      this.help.hidden = true; this.helped.hidden = !this.canPair || Boolean(this.film.partner); this.again.hidden = status === "won";
      const death = this.film.events.findLast((e) => e.kind === "death"), by = death?.name;
      const [title, meaning] = this.film.partner ? this.company.ending(status, death) : [status === "won" ? "The tree blooms" : "The keeper falls", ""];
      this.end.children[0].textContent = title;
      this.end.children[1].textContent = `${meaning ? `${meaning} ` : ""}${this.film.milestones.length} of 9 milestones in ${this.film.frames.at(-1).step} steps${by ? `. The end came from: ${by.replaceAll("_", " ")}` : ""}.${by === "husk" ? " Husks hunt at night, and cannot reach you three blocks down." : ""}`;
      this.ends = setTimeout(() => { this.end.hidden = false; }, status === "won" ? 6000 : 1200);
    }
    if (this.bot) return;
    const focus = document.activeElement?.dataset.recipe;
    this.craft.replaceChildren(make("h2", { textContent: "Craft" }), ...recipes.filter((r) => !r.worn).map((r) => {
      const icon = make("canvas"), row = make("button", { type: "button", disabled: !r.ready });
      drawIcon(icon, r.item, this.renderer.tiles);
      row.dataset.recipe = r.item;
      const needs = r.needs.map(([name, n, have]) => `${Math.min(have, n)}/${n} ${name.replaceAll("_", " ")}`).join(", ");
      row.append(icon, make("strong", { textContent: r.item.replaceAll("_", " ") }), make("small", { textContent: needs + (r.station ? `, ${r.near ? "at" : "needs"} a ${r.station}` : "") }));
      row.addEventListener("click", () => { this.once = ["craft", { item: r.item }]; });
      return row;
    }));
    if (focus) this.craft.querySelector(`[data-recipe="${focus}"]`)?.focus();
  }

  draw(dt) { super.draw(dt); this.company?.draw(); this.#look(dt); this.#point(); this.#pace(); }

  // The picture gets coarser by itself when a machine is slow. If that was not enough after some seconds, say why.
  #pace() {
    if (this.looks === undefined) { this.looks = 0; document.addEventListener("visibilitychange", () => { this.since = 0; }); }
    if (this.looks >= SLOW.looks) return;
    const now = performance.now();
    if (!this.since || document.hidden) { this.since = now; this.drawn = 0; return; }
    this.drawn++;
    if (now - this.since < SLOW.window) return;
    const rate = (this.drawn * 1000) / (now - this.since);
    this.since = 0;
    // The help card would cover the note, so it waits.
    if (++this.looks < 2 || rate >= SLOW.rate) return;
    if (!this.help.hidden) { this.looks--; return; }
    this.looks = SLOW.looks;
    const { make } = this, close = make("button", { type: "button", textContent: "Close" }), note = make("p", { id: "slow", role: "status" }, FINGERS ? "This device draws the world slowly. Closing other tabs and apps may help. "
      : "This browser draws the world slowly, perhaps without the graphics card. A smaller window helps. So does turning on hardware acceleration in the browser's settings. ", close);
    close.addEventListener("click", () => note.remove());
    document.body.append(note);
  }

  advance(dt) {
    super.advance(dt);
    this.#feelHole(dt, this.film.playerAt(this.timeline.frame(this.second)));
    this.pause = Math.max(0, this.pause - dt);
    if (this.busy || this.news.status !== "playing") return;
    const behind = this.timeline.behind(this.second);
    if (this.bot) {
      if (this.watching && behind < 0.3) this.#act("/api/bot", { steps: 4 * this.botSpeed });
    } else if (behind < 0.03 && (this.pause <= 0 || this.once)) {
      const wish = this.#wish();
      if (wish?.[0] === "wait" && !wish[1] && this.passing) this.#act("/api/wait", { steps: WAITED });
      else if (wish) this.#act("/api/step", { name: wish[0], args: wish[1] ?? {} });
    }
  }

  // Something right behind the keeper would fill the picture, so the camera looks over it.
  #over(view) {
    if (this.isCut) { this.raise = 0; return view; }
    const { turn, tilt, far } = this.manual, from = (up) => { const t = Math.min(1.4, tilt + up); return add3(view.target, [Math.sin(turn) * Math.cos(t), Math.sin(t), Math.cos(turn) * Math.cos(t)], far); };
    const want = [0, 0.25, 0.5, 0.75, 1].find((up) => this.world.reach(view.target, from(up), true) > Math.min(far, 5)) ?? 0;
    this.raise = this.calm ? want : mix(this.raise ?? 0, want, 0.12);
    return this.raise > 0.01 ? { ...view, eye: from(this.raise) } : view;
  }

  manualView(player) {
    // Whoever is far away when the tree blooms sees it all the same.
    const { heart } = this.film, far = this.film.partner && this.news.status === "won" && len3(sub3(player.pos, heart)) > 18;
    if (far) player = { ...player, pos: add3(heart, [0, 5, 0]) };
    const view = this.#over(super.manualView(player));
    if (far) return { ...view, eye: add3(view.target, sub3(view.eye, view.target), 34 / len3(sub3(view.eye, view.target))), shot: "bloom", free: true };
    if (!this.isCut) return { ...view, shot: this.manual, throughLeaves: true, clear: CLEAR };
    // Cut on the side that the camera looks from, right in front of the keeper. The other way only once the camera has
    // clearly turned, and seen nearly from the front, or the walls of a shaft would hide who stands in it.
    const { turn, tilt, far: back } = this.manual, sin = Math.sin(turn), cos = Math.cos(turn);
    this.across = Math.abs(sin) > Math.abs(cos) * (this.across ? 0.8 : 1.25);
    const { across } = this, axis = across ? 0 : 2, side = Math.sign(across ? sin : cos) || 1, front = across ? (side * Math.PI) / 2 : side > 0 ? 0 : Math.PI;
    const aside = Math.atan2(Math.sin(turn - front), Math.cos(turn - front)) * 0.35, a = front + aside;
    const eye = add3(view.target, [Math.sin(a) * Math.cos(tilt), Math.sin(tilt), Math.cos(a) * Math.cos(tilt)], back);
    return { ...view, eye, shot: SECTION, free: true, clear: CLEAR, slice: { axis, side, at: Math.floor(player.pos[axis]) } };
  }

  hud(f, player, day) {
    super.hud(f, player, day);
    for (const li of $("bag").children) li.classList.toggle("chosen", !this.bot && li.dataset.item === this.choice);
    // A thin frame around the block under the mouse, if it is in reach.
    const aimed = this.hold ?? (this.hover?.near ? this.hover.cell : null), cell = aimed && this.world.shape[this.world.get(...aimed)] !== "none" ? aimed : null;
    $("view").style.cursor = this.bot ? "" : this.hover?.mob ? "crosshair" : cell ? "pointer" : "";
    this.framed = cell;
  }

  decorate(boxes) {
    if (!this.framed) return;
    const [x, y, z] = this.framed, white = layerOf("plain"), thin = 0.025;
    for (let axis = 0; axis < 3; axis++) for (const a of [0, 1]) for (const b of [0, 1]) {
      const at = [0.5, 0.5, 0.5], size = [thin, thin, thin], [i, j] = [0, 1, 2].filter((k) => k !== axis);
      at[i] = a; at[j] = b; size[axis] = 1.02;
      boxes.add(M.chain(M.move(x + at[0], y + at[1], z + at[2]), M.scale(...size)), white, white, [1, 0.95, 0.8], 0.9);
    }
  }
}
