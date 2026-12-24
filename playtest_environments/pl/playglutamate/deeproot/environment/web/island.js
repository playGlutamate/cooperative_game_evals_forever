"use strict";
// A strange island that somebody plays: the live game of `live.js`, where you choose what goes into everything, with the
// notebook beside it and hints that never quote the book. `derived_tasks/strange_island/watch/play.py` serves it.

const WIDE = matchMedia("(min-width: 861px)"); // room for the notebook beside the game. Else it is under the workbench
const EARLIEST = 256, LATEST = 440; // the steps of a day between which dusk comes, on every island
const IRON_THINGS = ["iron_sword", "iron_plate", "iron_helm", "iron_boots", "iron_pick"];
const WOOD = 10; // logs to take along before the digging begins
const LARDER = 4; // pieces of food to carry
const NEWS_LASTS = 14; // steps for which something new stays marked
const REPEAT = { after: 380, every: 90 }; // milliseconds, for a finger that stays on + or −

// The hints name the aim and what the notebook knows. They never say more than somebody could have found out.
class IslandGuide extends Guide {
  get k() { return this.live.known; }
  get day() { return this.k.dusk === null ? null : Math.round((this.k.dusk - 0.3) * DAY); }
  get night() { const last = this.live.film.events.findLast((e) => ["dusk", "dawn"].includes(e.kind)); return last?.kind === "dusk"; }
  get open() { return FINGERS ? "Tap Craft" : "Press C"; }

  read(next) {
    this.mark(null); this.surface = false;
    if (this.name(...this.here) === "ember") return "You stand in ember, and it burns you. Get out of it at once.";
    const now = this.frame.step % DAY, open = !this.under && !this.armoured;
    // As in the normal game: while the worm circles, there is time for others and for a bite.
    const worm = (this.frame.mobs ?? []).find((m) => m.kind === "gnaw")?.act, busy = worm === "charge" || worm === "stunned" ? this.fight() : (worm && this.food(true, true)) || this.upon() || this.fight();
    const first = busy || this.dawn(now) || this.food(this.night) || (open && this.shelter(now)) || this.rest() || this.taste();
    if (first) return first;
    const work = this.work(next);
    if (this.armoured || !(this.night || this.evening(now))) return work;
    // Nobody is sent up for wood now, only to dig in again.
    const below = this.surface && this.meanwhile(); if (below) return below;
    if (this.surface) { this.mark(null); return `${this.night ? "It is night" : "Night can come any time now"}, and what you need is above. The morning is ${(DAWN - now + DAY) % DAY} steps away. Down here husks do not reach you: ${this.wait}.`; }
    return this.night ? `It is night above, so stay below. ${work}` : work;
  }

  // Husks burn in the sun, but not at once.
  dawn(now) {
    if (now < DAWN || !this.under || this.armoured || this.frame.player.food === 0) return "";
    return `The sun is up and burns the husks. Give it ${DAY - now} more steps before you climb out: ${this.wait}.`;
  }

  // What is above has to wait for the morning. Stone and ore are needed anyway.
  meanwhile() {
    this.surface = false; this.mark(null);
    const stone = this.has("wood_pick") || this.has("stone_pick") ? this.quarry(22) : "";
    if (stone) return `What you need next is above, and it is no time to go there. Meanwhile, ${lower(stone)}`;
    const ore = this.has("stone_pick") && ["iron_ore", "coal"].find((name) => this.has(name) < 12);
    if (ore) { this.mark([ore === "coal" ? "coal_ore" : ore]); return `What you need next is above, and it is no time to go there. Meanwhile, ${plain(ore)}: ${this.has(ore)} of 12. ${this.live.aim ? "Dig towards the mark." : this.dig(ore)}`; }
    this.surface = true;
    return "";
  }

  // Where to look for ore that nothing shows yet.
  dig(name) { const color = name === "coal" ? "black" : "orange"; return this.here[1] > WORK.level ? `Look for ${color} specks in the stone, and dig down with ${KEY.dig}.` : `Dig sideways, and look for ${color} specks in the stone.`; }

  evening(now) { return now < DAWN && now >= (this.day === null ? EARLIEST : this.day) - 25; }

  shelter(now) {
    const dig = `dig yourself in with ${KEY.dig}, four blocks deep`; // on a slope, husks strike into a pit of three
    if (this.night) return `It is night. Husks hunt you in the open: ${dig}. Dawn comes in ${(DAWN - now + DAY) % DAY} steps.`;
    if (now >= DAWN) return "";
    if (this.evening(now)) { const take = this.pack(); if (take) return take; }
    if (this.day !== null) return this.evening(now) ? `Night falls in about ${Math.max(1, this.day - now)} steps. By then, ${dig}. Husks cannot reach you there.` : "";
    return this.evening(now) ? `Night can fall any time from step ${EARLIEST} on, and nobody knows when it does here. So ${dig}. Husks cannot reach you there.` : "";
  }

  food(night, busy = false) {
    const { food, health, pos } = this.frame.player, { foods } = this.k;
    if (food >= 12) return "";
    const carried = this.live.rules.food.filter((name) => this.has(name)), good = carried.find((name) => foods[name] && !foods[name].ill), unknown = carried.find((name) => !foods[name]);
    const eat = FINGERS ? "the button Eat" : "E", hungry = "You are hungry, and wounds do not heal.";
    if (good) return `${hungry} Eat: ${eat}.`;
    if (unknown) return `${hungry} Nobody knows whether ${words(unknown)} is good to eat here. ${health > 4 ? `The wrong food costs 4 health. Try it: ${eat}.` : "The wrong food costs 4 health, and that is all you have. Look for something else."}`;
    if (busy || night || (pos[1] <= 20 && pos[1] > SEAL && food > 6 && health > 8)) return "";
    if (pos[1] < SEAL) { if (foods.glowcap?.ill) return ""; this.mark(["glowcap"]); return `${hungry} Pick a glowcap, a mushroom that shines.${foods.glowcap ? "" : " Nobody knows whether it is good to eat here."}`; }
    const berries = !foods.berry?.ill, meat = !foods.meat?.ill, ways = [berries && "pick a bush with red berries", meat && `strike a puffling${FINGERS ? "" : " with F"} for its meat`].filter(Boolean);
    this.mark(berries ? ["berry_bush"] : null, meat ? "puffling" : "");
    return `${hungry} ${this.under ? `Climb out with ${KEY.up}, then ${listed(ways, "or")}` : listed(ways, "or").replace(/^./, (c) => c.toUpperCase())}.`;
  }

  // A taste of what nobody knows, while a wound can still heal.
  taste() {
    const { food, health } = this.frame.player, unknown = this.live.rules.food.find((name) => this.has(name) && !this.k.foods[name]);
    return unknown && food <= 17 && health > 12 ? `Find out whether ${words(unknown)} is good to eat here, while you are well. The wrong food costs 4 health. Try it: ${FINGERS ? "the button Eat" : "E"}.` : "";
  }

  // Before the long search for ore, by day: whatever there is to eat nearby.
  larder() {
    const { foods } = this.k, pieces = this.live.rules.food.reduce((sum, name) => sum + (foods[name]?.ill ? 0 : this.has(name)), 0);
    if (pieces >= LARDER || this.here[1] < 24) return "";
    const berries = !foods.berry?.ill && this.known("berry_bush"), prey = !foods.meat?.ill && (this.frame.mobs ?? []).some((m) => m.kind === "puffling" && Math.hypot(m.pos[0] - this.here[0], m.pos[2] - this.here[2]) < 12);
    if (!berries && !prey) return "";
    this.surface = true; this.mark(berries ? ["berry_bush"] : null, prey ? "puffling" : "");
    return `Take food with you: ${pieces} of ${LARDER} pieces. ${listed([berries && "pick a bush with red berries", prey && `strike a puffling${FINGERS ? "" : " with F"} for its meat`].filter(Boolean), "or").replace(/^./, (c) => c.toUpperCase())}.`;
  }

  work(next) {
    if (this.has("heartseed") || this.here[1] < SEAL) return this.below(next);
    if (next === "wood") { this.logs(); return "Press and hold on a tree trunk to cut it."; }
    const more = this.fetching(); if (more) return more;
    if (!this.has("wood_pick") && !this.has("stone_pick")) return this.make("wood_pick");
    // Below there are no trees, and almost everything can take wood.
    if (!this.under && !this.has("stone") && !this.has("stone_pick") && this.has("log") < WOOD) { this.logs(); return `Take wood with you, as almost anything can need it: log, ${this.has("log")} of ${WOOD}. Cut a tree.`; }
    if (!this.under && !this.has("stone_pick") && this.frame.step % DAY < EARLIEST - 70) { const food = this.larder(); if (food) return food; }
    // The workbench comes along, so that nobody has to climb for every try.
    if (!this.under && !this.has("stone_pick")) { const take = this.pack(); if (take) return take; }
    const left = ["stone_pick", "stone_sword", "furnace", ...IRON_THINGS].filter((item) => !this.has(item) && !(item === "furnace" && this.k.items.furnace.made) && !this.recipe(item).worn && !(item === "stone_sword" && this.has("iron_sword")));
    if (left.length) return this.make(left[0]);
    return `Dig down with ${KEY.dig}, through the dark rock: your iron pick cuts it. The worm lives below.`;
  }

  // What to have before a try: what worked, or what is enough for sure, or one of something that could go in.
  wanted(item) {
    const { made, parts, tries } = this.k.items[item], all = Object.entries(parts), yes = all.filter(([, p]) => p.is === "yes"), open = all.filter(([, p]) => p.is === "open");
    if (made) return { need: made.use, sure: true };
    if (tries && !open.length) return { need: Object.fromEntries(yes.map(([name, p]) => [name, p.high])), sure: true };
    const mains = TOLD.mains[item].filter((name) => parts[name].is !== "no"), need = new Set([mains.find((name) => this.has(name)) ?? mains[0], ...yes.map(([name]) => name)]);
    // After a try that lacked something, one more kind at least.
    if (tries && !open.some(([name]) => this.has(name) && !need.has(name))) for (const [name] of open.filter(([name]) => !need.has(name)).slice(0, 1)) need.add(name);
    return { need: Object.fromEntries([...need].map((name) => [name, 1])), sure: false };
  }

  // Fetches enough for the try and for what comes after it, and not one piece at a time.
  plenty(name, n, item) {
    if (name === "stone") return this.has("stone_pick") && !this.has("furnace") && !this.k.items.furnace.made ? 22 : Math.max(n, 8);
    // Smelting for several things at once saves the way, above all if the fuel grows on trees.
    const things = Math.min(3, IRON_THINGS.filter((one) => !this.has(one) && !this.recipe(one).worn).length);
    if (item === "ingot" && this.k.items.ingot.made) return name === "iron_ore" ? 7 * things : n * Math.max(4, Math.min(7 * things, this.has("iron_ore") + 2));
    if (item === "ingot") return name === "iron_ore" ? 8 : n * 8;
    // Climbing takes earth, too.
    return name === "iron_ore" ? Math.max(n, 7 * things) : name === "dirt" ? n + 4 : n;
  }
  fetching() {
    const { fetch } = this;
    if (!fetch || fetch.film !== this.live.film) return "";
    const { name, n, item, deep } = fetch, text = name === "stone" ? this.quarry(n) : this.has(name) < n ? this.gather(name, n, item, deep) : "";
    if (!text) this.fetch = null;
    return text;
  }

  // Not down to where the dark rock begins: below it nobody lives without armour.
  quarry(n) {
    const [x, y, z] = this.here, have = this.has("stone");
    if (have >= n) return "";
    const wall = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => [0, 1].some((up) => this.name(x + a, y + up, z + b) === "stone"));
    if (wall) return `Stone: ${have} of ${n}. ${KEY.hold} the stone walls beside you.`;
    return `Stone: ${have} of ${n}. ${y > WORK.level ? `${this.under ? "" : "It lies under the soil. "}Hold ${KEY.dig} to dig down.` : "Dig sideways."}`;
  }

  make(item, deep = 0) {
    const { need, sure } = this.wanted(item), { station, near } = this.recipe(item), { made, tries, parts } = this.k.items[item], thing = article(item);
    const lacks = Object.entries(need).find(([name, n]) => this.has(name) < n);
    if (lacks && deep < 7) {
      const [name, n] = lacks;
      if (["stone", "log", "plank", "dirt", "coal", "iron_ore"].includes(name)) { this.fetch = { film: this.live.film, name, n: this.plenty(name, n, item), item, deep }; const text = this.fetching(); if (text) return text; }
      return this.gather(name, n, item, deep);
    }
    if (station && !near) {
      if (this.has(station)) return this.putDown(station);
      const [cell] = this.own(station, WORK.packing);
      if (!cell) return deep < 7 ? this.make(station, deep + 1) : `You need a ${station}.`;
      this.surface = cell[1] > 24; this.mark(null, "", cell);
      return `Go back to the ${station}: ${thing} can only be made there.${this.live.inHole ? ` ${KEY.up} lifts you out of a hole.` : ""}`;
    }
    if (made) return `${this.open} and make ${thing}: ${amounts(need)}, as it worked before.`;
    if (sure) return `Now it is known what goes into ${thing}. ${amounts(need).replace(/^./, (c) => c.toUpperCase())} is enough for sure. ${this.open}.`;
    const mains = TOLD.mains[item], open = Object.entries(parts).filter(([, p]) => p.is === "open").map(([name]) => name), rest = open.filter((name) => !mains.includes(name)).map(plain);
    if (tries) return `Something is still missing from ${thing}. ${this.open} and try again: it could be ${listed(open.map(plain), "or")}. Leave in what fits, and add one of each that you have.`;
    const could = `${mains.length > 1 ? "Either" : "It takes"} ${listed(mains.map(plain), "or")}${mains.length > 1 ? " goes in" : ""}${rest.length ? `, and perhaps ${listed(rest, "or")}` : ""}.`;
    return `You need ${thing}, and nobody knows what it takes here. ${could} ${this.open} and try one of each that you have: it is lost if it is wrong, but the answer tells you more.`;
  }

  gather(name, n, item, deep) {
    const have = this.has(name), goal = `For ${article(item)}: ${plain(name)}, ${have} of ${n}.`, [, y] = this.here;
    if (name === "log") { this.logs(); return `${goal} ${this.under ? `Climb out with ${KEY.up}, and cut` : "Cut"} a tree.`; }
    if (name === "plank") return this.make("plank", deep + 1);
    if (name === "dirt") {
      this.mark(["dirt", "grass"]);
      if (this.live.aim) return `${goal} Dig up the earth at the mark.`;
      this.surface = true; return `${goal} ${this.under && y < 24 ? `Climb out with ${KEY.up}, and dig` : "Dig"} up some earth.`;
    }
    if (name === "stone") return `${goal} It lies under the soil. Hold ${KEY.dig} to dig down.`;
    if (name === "ingot") { const ore = this.has("iron_ore"); if (have + ore >= n) return this.make("ingot", deep + 1); this.fetch = { film: this.live.film, name: "iron_ore", n: this.plenty("iron_ore", n - have, item), item, deep: deep + 1 }; return this.gather("iron_ore", this.fetch.n, item, deep + 1); }
    if (name === "meat") { this.mark(null, "puffling"); return `${goal} Strike a puffling.`; }
    const first = this.larder() || this.pack("furnace"); if (first) return first;
    this.mark([name === "coal" ? "coal_ore" : name]);
    return `${goal} ${this.live.aim ? "Dig towards the mark." : this.dig(name)}`;
  }
}

class Island extends Live {
  constructor(state) {
    TOLD = { ...state.island, notes: state.news.notes };
    super(state);
    document.body.classList.add("strange");
    this.book = new Book(this.renderer.tiles); this.put = {}; this.item = "plank"; this.shown = "";
    this.bench = el("div", { id: "bench" }); this.reply = el("p", { id: "reply", role: "status" });
    this.head = el("p");
    this.notebook = el("section", { id: "notebook", ariaLabel: "What you know by now" }, el("h2", { textContent: "What you know by now" }), this.book.sum, this.book.rows, this.book.others);
    this.side = el("aside", { id: "beside" }, el("header", {}, el("h1", { textContent: "A strange island" }), this.head));
    document.documentElement.append(this.side);
    this.craft.replaceChildren(this.bench);
    $("first").querySelector("p").after(el("p", { className: "strange-rule", textContent: "And here the book is wrong. Nobody knows what goes into anything, which food makes ill, or when night falls. Choose what you put in, and read the answer: a wrong try loses everything that went in." }));
    this.layout(); WIDE.addEventListener("change", () => this.layout());
    this.showRecipes(this.news.recipes);
  }

  hints() { return new IslandGuide(this); }
  get notes() { return this.news.notes; }
  get known() { if (this.counted !== this.notes.length || this.of !== this.film) { this.counted = this.notes.length; this.of = this.film; this.k = knowledge(this.notes); } return this.k; }

  // Beside the game if there is room, and under the workbench on a phone.
  layout() {
    this.side.hidden = !WIDE.matches; document.body.classList.toggle("beside", WIDE.matches);
    (WIDE.matches ? this.side : this.craft).append(this.notebook);
  }

  // Comes after every step.
  showRecipes(recipes) {
    if (!this.book) return; // still being built
    const { film, notes } = this, over = this.news.status !== "playing";
    if (this.world0 !== film) { this.world0 = film; this.put = {}; this.item = "plank"; this.reply.textContent = ""; this.heard = notes.length; }
    this.head.textContent = over ? "The game is over, and the true rules stand beside what you found out." : "Here the book is wrong. Choose a thing, put something in, and read the answer.";
    this.#hear(notes);
    const last = notes.at(-1), now = last && film.frames.at(-1).step - last.step < NEWS_LASTS ? last : null, bag = film.inventories.at(-1);
    const state = JSON.stringify([notes.length, now?.step, bag, over, this.item, recipes.map((r) => [r.near, r.worn])]);
    if (state === this.shown) return;
    this.shown = state;
    this.book.fill(this.known, { now, truth: this.news.truth, press: (name) => [() => this.choose(name), `Make ${article(name)}`] });
    this.fillBench();
  }

  // Tells what is new. A craft is answered at the workbench, and everything else over the game.
  #hear(notes) {
    for (; this.heard < notes.length; this.heard++) {
      const note = notes[this.heard], told = news(note, knowledge(notes.slice(0, this.heard)));
      if (note.craft) { this.reply.textContent = told?.[1] ?? `${amounts(note.use)} made ${article(note.craft)}.`; this.reply.className = note.lost ? "bad" : "good"; }
      else if (told && !note.weak && !note.ill) { this.say.textContent = told[1].replace(/^./, (c) => c.toUpperCase()); this.say.classList.remove("bad"); this.say.classList.add("on"); clearTimeout(this.quiet); this.quiet = setTimeout(() => this.say.classList.remove("on"), 3500); }
    }
  }

  choose(name) {
    this.item = name; this.reply.textContent = ""; this.craft.hidden = false; this.help.hidden = true;
    const { made } = this.known.items[name], bag = this.film.inventories.at(-1);
    if (made && !Object.values(this.put[name] ?? {}).some(Boolean)) this.put[name] = Object.fromEntries(Object.entries(made.use).map(([part, n]) => [part, Math.min(n, bag[part] ?? 0)]));
    this.showRecipes(this.news.recipes); this.craft.scrollTop = 0;
  }

  // The things to make, and what to put into the chosen one.
  fillBench() {
    const { item, known, book, film } = this, recipe = this.news.recipes.find((r) => r.item === item), it = known.items[item], bag = film.inventories.at(-1), put = (this.put[item] ??= {});
    const focus = document.activeElement?.closest("#bench") && document.activeElement.dataset.key;
    const things = el("div", { className: "things" }, ...Object.entries(known.items).map(([name, one]) => {
      const button = el("button", { type: "button", title: plain(name), className: one.made ? "made" : one.tries ? "tried" : "" }, book.icon(name));
      button.dataset.key = name; button.ariaLabel = plain(name); button.setAttribute("aria-pressed", String(name === item));
      button.addEventListener("click", () => this.choose(name));
      return button;
    }));
    const parts = Object.entries(it.parts).map(([part, p]) => {
      const have = bag[part] ?? 0, never = p.is === "no"; put[part] = never ? 0 : Math.min(put[part] ?? 0, have);
      const count = el("output", { textContent: put[part] }), row = el("li", { className: `${p.is}${put[part] ? " in" : ""}` });
      const change = (by) => { put[part] = clamp(put[part] + by, 0, have); count.textContent = put[part]; row.classList.toggle("in", put[part] > 0); less.disabled = !put[part]; more.disabled = put[part] >= have; go.disabled = !this.#ready(recipe, put); };
      const step = (sign, by) => { const b = el("button", { type: "button", textContent: sign, ariaLabel: `${by > 0 ? "One more" : "One less"} ${plain(part)}` }); b.dataset.key = `${part} ${by}`; this.#held(b, () => change(by)); return b; };
      const less = step("−", -1), more = step("+", 1); less.disabled = !put[part]; more.disabled = never || put[part] >= have;
      const belief = never ? "has no place in it" : p.is === "yes" ? `goes in, ${span(p, it.made)}` : "perhaps";
      row.append(book.icon(part), el("div", {}, el("b", { textContent: plain(part) }), el("small", { textContent: `${belief}. You have ${have}` })), less, count, more);
      return row;
    });
    const go = el("button", { type: "button", className: "go", textContent: "Put it in" }); go.dataset.key = "go"; go.disabled = !this.#ready(recipe, put);
    go.addEventListener("click", () => { this.once = ["craft", { item, use: Object.fromEntries(Object.entries(put).filter(([, n]) => n > 0)) }]; });
    const where = recipe.worn ? "You wear it already." : recipe.station ? (recipe.near ? `At the ${recipe.station}.` : `You must stand at a ${recipe.station}.`) : "You can make it anywhere.";
    this.bench.replaceChildren(el("h2", { textContent: "Craft" }), things, el("h3", {}, plain(item), el("small", { textContent: where })), el("ul", { className: "put" }, ...parts), el("div", { className: "try" }, go, el("small", { textContent: it.made ? "It is known what works." : "If it is wrong, all of it is lost." })), this.reply);
    if (focus) this.bench.querySelector(`[data-key="${focus}"]`)?.focus();
  }

  #ready(recipe, put) { return this.news.status === "playing" && !recipe.worn && (!recipe.station || recipe.near) && Object.values(put).some((n) => n > 0); }

  // One press is one. A finger that stays goes on.
  #held(button, run) {
    let wait = 0, going = 0, ran = false;
    const stop = () => { clearTimeout(wait); clearInterval(going); };
    button.addEventListener("pointerdown", () => { ran = false; stop(); wait = setTimeout(() => { ran = true; going = setInterval(() => (button.disabled ? stop() : run()), REPEAT.every); }, REPEAT.after); });
    for (const kind of ["pointerup", "pointerleave", "pointercancel"]) button.addEventListener(kind, stop);
    button.addEventListener("click", () => { if (!ran) run(); ran = false; });
    button.addEventListener("contextmenu", (e) => e.preventDefault());
  }
}
globalThis.Island = Island;
