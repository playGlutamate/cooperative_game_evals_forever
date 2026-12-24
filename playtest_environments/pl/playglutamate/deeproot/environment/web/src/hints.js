"use strict";
// What to do next, in one sentence. It is worked out from what the keeper carries, wears and stands beside, one thing at a
// time, and what threatens comes first. `obey.py` measures how far these sentences lead somebody who only follows them.

const WORK = { logs: 12, larder: 12, level: 18, packing: 30 }; // planks to begin with, food to take along, how deep to dig, and how far a workbench may be to fetch it
const FEEDS = { cooked_meat: 8, meat: 8, glowcap: 3, berry: 2 }; // meat counts as what it is once cooked
const SMITH = [["iron_sword", 4], ["iron_plate", 7], ["iron_helm", 5], ["iron_boots", 4], ["iron_pick", 4]]; // the sword first, for the husks
const HOSTILE = ["husk", "rootling"], IN_ARMOUR = SMITH.map(([item]) => item).slice(1, 4);
const SEAL = 14, QUARTERS = [[16, 16], [48, 16], [16, 48], [48, 48]]; // the dark rock above the Rootworld, and the middles of its quarters
const FIGHT = { // the worm goes round you, charges, lies stunned, and begins again
  circle: "The worm circles you, and its body wounds. Stay near it, but three blocks away. Its charge comes next.",
  charge: "It charges at where you stood. Go four blocks to the side, and stop there.",
  stunned: `It lies stunned. Run to its head and ${FINGERS ? "tap it" : "strike it with F"}: now every blow counts double.`,
};
const KEY = FINGERS ? { dig: "Dig", up: "Up", hold: "Press", put: "tap", hit: "Tap it" } : { dig: "X", up: "B", hold: "Hold the mouse on", put: "right-click", hit: "Strike it with F" };
const words = (item) => item.replaceAll("_", " ");
const lower = (text) => text[0].toLowerCase() + text.slice(1);

class Guide {
  constructor(live) { this.live = live; }

  get bag() { return this.live.film.inventories.at(-1); }
  get frame() { return this.live.film.frames.at(-1); }
  get here() { return this.frame.player.pos.map(Math.floor); }
  // Under the ground, though there may be room for a whole herd.
  get under() { return this.live.inHole || this.here[1] <= 20; }
  get alone() { return !this.live.film.partner; }
  has(item) { return this.bag[item] ?? 0; }
  #made(item) { return this.live.film.events.some((e) => e.kind === "craft" && e.name === item && !e.player); }
  recipe(item) { return this.live.news.recipes.find((r) => r.item === item); }
  name(x, y, z) { const { world } = this.live; return world.names[world.get(x, y, z)]; }
  // Something of this kind has been in the picture and is still there.
  known(...names) { return this.live.blocksNear(names).some((cell) => this.live.seen.has(String(cell))); }
  mark(names, prey = "", toward = null) { this.live.wanted = names; this.live.hunting = prey; this.live.toward = toward; }
  get armoured() { return IN_ARMOUR.every((item) => this.recipe(item).worn); }

  read(next) {
    this.mark(null);
    // Three pieces of iron leave so little of a husk's blow that the night is no danger any more.
    const now = this.frame.step % DAY, night = now >= DUSK && now < DAWN && !this.armoured, open = !this.under;
    if (this.name(...this.here) === "ember") return "You stand in ember, and it burns you. Get out of it at once.";
    const worm = (this.frame.mobs ?? []).find((m) => m.kind === "gnaw")?.act, meal = worm === "circle" && this.#food(true, true); // while it circles there is time for others, and for a bite
    const upon = meal || (worm === "charge" || worm === "stunned" ? this.#fight() : this.#upon() || this.#fight()); if (upon) return upon;
    const hungry = this.#food(night); if (hungry) return hungry;
    const led = this.#led(); if (led) return led;
    if (open && now >= DUSK - 60 && now < DAWN && !this.armoured) return this.#shelter(now);
    const rest = this.#rest(); if (rest) return rest;
    this.surface = false;
    const work = this.#work(next);
    if (night) {
      if (this.surface) { this.mark(null); return `Dawn comes in ${DAWN - now} steps. Down here husks do not reach you: ${this.alone ? "Wait" : "let time pass"}.`; }
      return `It is night above, so stay below. ${work}`;
    }
    return next === "first_night" && now < DUSK ? `Night falls in ${DUSK - now} steps. Until then, ${lower(work)}` : work;
  }

  #fight() {
    const head = (this.frame.mobs ?? []).find((m) => m.kind === "gnaw");
    if (!head || !FIGHT[head.act] || !this.alone) return "";
    this.mark(null, "gnaw");
    return FIGHT[head.act];
  }

  // Whoever hunts you is close enough to strike.
  #upon() {
    const [x, y, z] = this.here, foe = (this.frame.mobs ?? []).find((m) => HOSTILE.includes(m.kind) && (m.pos[0] - x - 0.5) ** 2 + (m.pos[2] - z - 0.5) ** 2 + Math.min(...(m.kind === "husk" ? [0, 1] : [0]).map((up) => (m.pos[1] + up - y - 1) ** 2)) <= this.live.rules.strike && this.live.inSight([x + 0.5, y + 1.5, z + 0.5], m.pos.map(Math.floor)));
    if (!foe) return "";
    this.mark(null, foe.kind);
    return `A ${foe.kind} is upon you. ${KEY.hit} until it falls.`;
  }

  // Below 12 no wound heals, and at 0 you starve. Who is deep down has time until it gets low, and nobody is sent out at night.
  #food(night, busy = false) {
    const { food, health, pos } = this.frame.player;
    if (food >= 12) return "";
    const has = this.live.rules.food.find((name) => this.bag[name]);
    if (has) return `You are hungry, and wounds do not heal. Eat the ${words(has)}: ${FINGERS ? "the button Eat" : "E"}.`;
    if (busy || night || (pos[1] <= 20 && pos[1] > SEAL && food > 6 && health > 8)) return "";
    if (pos[1] < SEAL) { this.mark(["glowcap"]); return "You are hungry, and wounds do not heal. Pick a glowcap, a mushroom that shines: it can be eaten."; }
    this.mark(["berry_bush"], "puffling");
    return `You are hungry, and wounds do not heal. ${this.under ? `Climb out with ${KEY.up}, then pick` : "Pick"} a bush with red berries, or strike a puffling${FINGERS ? "" : " with F"} for its meat.`;
  }

  // With the bot beside you, its plan for the night is the plan. Alone again only if it is far away.
  #led() {
    const { shelter: { phase, way } = {} } = this.live.news.partner ?? {};
    if (!phase || phase === "over") return "";
    const here = this.here, bot = this.live.film.partner.frames.at(-1).player.pos, inside = way.findLastIndex((c) => String(c) === String(here)), rest = "let time pass";
    if (phase === "come") return "The bot comes to take you in for the night. Stay where you are.";
    if (phase === "guard") return Math.hypot(...sub3(bot, here)) < 10 ? `The bot guards you here through the night. Stay beside it, and ${rest}.` : "";
    if (phase === "shut") return `You are safe in here with the bot. L${rest.slice(1)} until the morning.`;
    this.mark(null, "", inside < 0 ? way[0] : way.at(-2));
    if (inside >= way.length - 2) return `This is the shelter. L${rest.slice(1)}: the bot closes it behind you.`;
    return `Night comes, and the bot ${phase === "dig" ? "digs a shelter for you both" : "waits for you in the shelter"}. ${inside < 0 ? "Go in after it: the mark shows the way in" : "Go on down the stair, to the bot"}.`;
  }

  // Husks reach nobody who stands three blocks down, even without a lid: 37 of 40 worlds, against 3 of 20 in the open.
  #shelter(now) {
    const dig = `dig yourself in with ${KEY.dig}, three blocks deep`;
    return now < DUSK ? `Night falls in ${DUSK - now} steps. By then, ${dig}. Husks cannot reach you there.` : `It is night. Husks hunt you in the open: ${dig}. Dawn comes in ${DAWN - now} steps.`;
  }

  #rest() {
    const { health, food } = this.frame.player;
    this.resting = food >= 12 && health < (this.resting ? 16 : 8);
    return this.resting && this.alone ? "You are badly hurt. Your wounds heal while you are not hungry: Wait, until you are better." : "";
  }

  #work(next) {
    if (["wood", "workbench"].includes(next) && !this.has("workbench")) return this.#firstBench(next);
    const worn = SMITH.filter(([item]) => this.recipe(item).worn || this.has(item));
    if (worn.length === SMITH.length || this.here[1] < SEAL || this.has("heartseed")) return this.#below(next);
    if (!this.has("stone_pick")) return this.#stonePick();
    return this.#stoneAge() || this.#iron(SMITH.filter(([item]) => !worn.some(([had]) => had === item)));
  }

  // What to do for the first workbench, in the numbers of the server.
  #firstBench(next) {
    const [name, needed, have] = this.recipe("workbench").needs[0];
    if (next === "wood") { this.#logs(); return "Press and hold on a tree trunk to cut it."; }
    if (have >= needed) return (!this.alone && TOGETHER.workbench) || "Craft a workbench.";
    if (this.recipe(name).ready) return `Craft planks: ${have} of ${needed}.`;
    this.#logs();
    return `Cut one more log: ${have} of ${needed} planks.`;
  }

  #logs() { this.surface = true; this.mark(LOGS); }
  #wood(n, what) {
    if (this.has("plank") >= n) return "";
    if (this.has("log")) return `Craft planks: ${this.has("plank")} of ${n}, for ${what}.`;
    this.#logs();
    return `Cut another log: ${this.has("plank")} of ${n} planks, for ${what}.`;
  }

  // Stands beside it, or says how to get there. A furnace and a workbench can be carried and put down anywhere.
  #at(station, what) {
    const { near } = this.recipe(station === "furnace" ? "ingot" : "wood_pick");
    if (near) return "";
    if (this.has(station)) return this.#putDown(station);
    const [cell] = this.live.blocksNear([station], WORK.packing);
    if (cell || !this.alone) { this.surface = cell?.[1] > 24; this.mark([station]); return `Go back to the ${station} and ${what}.${this.live.inHole ? ` ${KEY.up} puts a block under your feet, and lifts you out of a hole.` : ""}`; }
    if (station === "workbench") return this.#wood(6, "a new workbench") || "Craft a workbench.";
    return this.#stones(10, "a new furnace") || this.#at("workbench", "craft a furnace") || "Craft a furnace.";
  }
  #craft(item) { const { station } = this.recipe(item), what = `craft ${item === "iron_boots" ? "" : /^[aeiou]/.test(item) ? "an " : "a "}${words(item)}`; return this.#at(station, what) || `C${what.slice(1)}.`; }

  #putDown(what) {
    this.live.choice ??= what;
    const [x, y, z] = this.here, room = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => [0, 1].some((up) => ["none", "cross"].includes(this.live.world.shape[this.live.world.get(x + a, y + up, z + b)])));
    return `Put the ${what} down: ${room ? `${KEY.put} the ground beside you` : `dig out a block beside you, then ${KEY.put} into the gap`}.`;
  }

  // Both come along: down there it is far back to the first workbench.
  #pack(...others) {
    if (!this.alone) return this.has("furnace") ? this.#putDown("furnace") : "";
    for (const what of ["workbench", ...others]) {
      const [cell] = this.has(what) ? [] : this.live.blocksNear([what], WORK.packing);
      if (cell && Math.hypot(...sub3(cell, this.here)) < 9) { this.mark([what]); return `Take the ${what} with you, you need it below. ${KEY.hold} it until it comes off.`; }
    }
    return "";
  }

  // What is still missing of so many stones. The way back up to the workbench takes blocks, too, and a shaft yields no more
  // than it costs, so the rest has to come out of its walls.
  #stones(needed, what) {
    const [x, y, z] = this.here, [bench] = this.has("workbench") ? [] : this.live.blocksNear(["workbench"], 30), climb = bench ? Math.max(0, bench[1] - y) : 0;
    const spare = Object.entries(this.bag).reduce((sum, [name, n]) => sum + (this.live.rules.placeable.includes(name) && !DEAR.includes(name) && name !== "stone" ? n : 0), 0), stone = this.has("stone"), all = needed + Math.max(0, climb - spare);
    if (stone >= all) return "";
    const walls = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => [0, 1].some((up) => this.name(x + a, y + up, z + b) === "stone"));
    return walls && climb > 1 ? `Stone: ${stone} of ${all}, for ${what} and the way up. ${KEY.hold} the stone walls beside you.` : `Stone: ${stone} of ${all}. ${climb > 1 ? "" : "It lies under the soil. "}Hold ${KEY.dig} to dig down.`;
  }

  // One thing at a time on the way to the stone pick.
  #stonePick() {
    if (this.has("workbench")) return this.#putDown("workbench");
    if (!this.has("wood_pick")) return this.#wood(4, "a wood pick") || this.#craft("wood_pick");
    // More wood while the trees are near: for the handles, for cooking, and for a bench down there.
    if (this.alone && !this.under && !this.has("stone") && this.has("plank") < WORK.logs) { const more = this.#wood(WORK.logs, "all the tools to come"); if (more) return more; }
    return this.#stones(4, "the pick") || this.#wood(2, "a stone pick") || this.#craft("stone_pick");
  }

  // Bare hands need fourteen blows for a husk, and a sword of stone four.
  #stoneAge() {
    const sword = this.has("stone_sword") || this.has("iron_sword"), built = this.has("furnace") || this.#made("furnace");
    if (sword && built) return "";
    const stones = this.#stones((sword ? 0 : 3) + (built ? 0 : 10), sword ? "a furnace" : built ? "a sword" : "a sword, a furnace");
    return stones || (sword ? "" : this.#wood(1, "a sword") || this.#craft("stone_sword")) || this.#craft("furnace");
  }

  get #larderNow() { return Object.entries(FEEDS).reduce((sum, [name, n]) => sum + n * this.has(name), 0); }

  // Food for the way, if the picture has shown any. Only by day, and only until the digging begins.
  #larder() {
    const [, y] = this.here, food = this.#larderNow, now = this.frame.step % DAY;
    const prey = (this.frame.mobs ?? []).some((m) => m.kind === "puffling" && Math.hypot(m.pos[0] - this.here[0], m.pos[2] - this.here[2]) < 16);
    if (food >= WORK.larder || y < 24 || (now > DUSK - 90 && now < DAWN) || !(prey || this.known("berry_bush"))) return "";
    this.surface = true; this.mark(["berry_bush"], "puffling");
    return `Take food with you: ${food} of ${WORK.larder}. ${this.under ? `Climb out with ${KEY.up}, then strike` : "Strike"} a puffling${FINGERS ? "" : " with F"} for its meat, or pick a bush with red berries.`;
  }

  // Ore and coal for one thing after the other, the first ingot before all.
  #iron(left) {
    const [item, needed] = this.#made("ingot") ? left[0] : ["ingot", 1], ingots = this.has("ingot"), ore = this.has("iron_ore"), coal = this.has("coal");
    if (item !== "ingot" && ingots >= needed) return this.#wood(this.recipe(item).needs.find(([name]) => name === "plank")?.[1] ?? 0, `an ${words(item)}`) || this.#craft(item).replace(" a iron", " an iron");
    const short = needed - ingots;
    if (ore >= short && coal >= short) {
      const there = this.#at("furnace", "craft an ingot"); if (there) return there;
      if (this.has("meat") && this.has("plank") > 3) return "Craft cooked meat. It feeds you far better.";
      return item === "ingot" ? "Craft an ingot." : `Craft an ingot: ${ingots} of ${needed} for the ${words(item)}.`;
    }
    const before = this.#pack("furnace") || this.#larder(); if (before) return before;
    const [x, y, z] = this.here, noCoal = coal < short, noOre = ore < short;
    this.mark([...(noOre ? ["iron_ore"] : []), ...(noCoal ? ["coal_ore"] : [])]);
    const what = item === "ingot" ? `Find ${[...(noCoal ? ["coal, black specks"] : []), ...(noOre ? ["iron, orange specks"] : [])].join(", and ")} in the stone.` : `For the ${words(item)}: iron ${ore + ingots} of ${needed}, coal ${coal + ingots} of ${needed}.`;
    if (this.live.aim) return `${what} Dig towards the mark.`;
    return `${what} ${y > WORK.level ? `Dig down with ${KEY.dig}.` : `Dig sideways${this.name(x, y - 1, z) === "deeprock" ? ", only an iron pick gets deeper" : ""}. ${FINGERS ? "Pinch" : "Scroll"} and drag to see more of the rock.`}`;
  }

  // From the dark rock to the tree in bloom.
  #below(next) {
    if (!this.alone) return TOGETHER[next] ?? "";
    const [x, y, z] = this.here, { health, food } = this.frame.player, { world, film } = this.live;
    if (this.has("heartseed")) {
      const [a, , b] = film.heart, there = Math.hypot(a - x - 0.5, b - z - 0.5);
      this.mark(["sapling"], "", film.heart.map(Math.floor));
      if (there < 3 && Math.abs(film.heart[1] - y) < 3) return `Plant the heartseed at the sapling: ${FINGERS ? "tap Plant" : "P"}.`;
      return `You have the heartseed. ${this.live.inHole || y < 24 ? `Climb up with ${KEY.up}, and cut what is above you. A root cannot be cut: go round it` : "Bring it to the sapling, where the mark points"}.`;
    }
    const gall = world.names.indexOf("gall"), left = y < SEAL ? QUARTERS.filter(([a, b]) => this.#still(gall, a, b)) : QUARTERS;
    const heal = food >= 12 && health < (left.length === 1 ? 19 : 16) ? " Your wounds heal while you are not hungry: Wait, until you are better." : "";
    if (y > SEAL - 1 && this.#larderNow + food - 12 < WORK.larder) {
      this.surface = true; this.mark(["berry_bush"], "puffling");
      return `Below there is little to eat. ${this.under ? `Climb out with ${KEY.up}, then take` : "Take"} food with you first, ${this.#larderNow} of ${WORK.larder - food + 12}: strike a puffling${FINGERS ? "" : " with F"} for its meat, or pick a bush with red berries.`;
    }
    if (y > SEAL - 1) return heal ? `Below the dark rock you will fall some blocks.${heal}` : `Dig down with ${KEY.dig}, through the dark rock: your iron pick cuts it. The worm lives below.`;
    if (this.live.inHole && y > 8) return `Dig on down with ${KEY.dig}, until you drop into the great cave.`;
    if (!left.length) return "All galls are cut. The worm wakes.";
    if (left.length === 1 && food < 12) { const meal = this.#food(false); if (meal) return meal; }
    if (left.length === 1 && heal) return `When the last gall is cut, the worm comes.${heal}`;
    const [[a, b]] = left.sort((p, q) => Math.hypot(p[0] - x, p[1] - z) - Math.hypot(q[0] - x, q[1] - z));
    const been = `quarter ${a} ${b}`, { seen } = this.live;
    if (Math.hypot(a - x, b - z) < 6) seen.set(been, true);
    this.mark(["gall"], "", seen.has(been) ? null : [a, 5, b]);
    return `Cut the galls that feed the worm: ${4 - left.length} of 4. ${this.live.aim && this.live.blocksNear(["gall"]).some((c) => String(c) === String(this.live.aim)) ? `The mark shows one. ${KEY.hold} it` : seen.has(been) ? "One is hidden in this quarter. Walk around, and look for its glow" : "Each quarter down here hides one, and it glows. The mark points to the next quarter"}. Walk around the ember, the glowing pools.`;
  }

  // Whether the gall of this quarter is still there. That there is one in each stands in the rules.
  #still(gall, a, b) {
    const { world } = this.live;
    for (let y = 0; y < SEAL; y++) for (let z = b - 16; z < b + 16; z++) for (let x = a - 16; x < a + 16; x++) if (world.get(x, y, z) === gall) return true;
    return false;
  }
}
