"use strict";
// What to do next, in one sentence. It is worked out from what the keeper carries, wears and stands beside, one thing at a
// time, and what threatens comes first. `obey.py` measures how far these sentences lead somebody who only follows them.

const WORK = { logs: 12, larder: 12, level: 18, packing: 30 }; // planks to begin with, food to take along, how deep to dig, and how far a workbench may be to fetch it
const FEEDS = { cooked_meat: 8, meat: 8, glowcap: 3, berry: 2 }; // meat counts as what it is once cooked
const SMITH = [["iron_sword", 4], ["iron_plate", 7], ["iron_helm", 5], ["iron_boots", 4], ["iron_pick", 4]]; // the sword first, for the husks
const HOSTILE = ["husk", "rootling"], IN_ARMOUR = SMITH.map(([item]) => item).slice(1, 4);
const SEAL = 14, QUARTERS = [[16, 16], [48, 16], [16, 48], [48, 48]]; // the dark rock above the Rootworld, and the middles of its quarters
const FIGHT = { // the worm goes round you, charges, lies stunned, and begins again
  circle: "The worm circles you, and its body wounds. Keep five blocks away from all of it: its charge comes next.",
  charge: "It charges at where you stood, and the ground glows on its way. Go four blocks to the side, and stop there.",
  stunned: `It lies stunned. Run to its head and ${FINGERS ? "tap it" : "strike it with F"}: now every blow counts double.`,
};
const KEY = FINGERS ? { dig: "Dig", up: "Up", hold: "Press", put: "tap", hit: "Tap it" } : { dig: "X", up: "B", hold: "Hold the mouse on", put: "right-click", hit: "Strike it with F" };
const words = (item) => item.replaceAll("_", " ");
const lower = (text) => text[0].toLowerCase() + text.slice(1);

// Methods without a # are also used by the hints for strange islands, in `island.js`.
class Guide {
  constructor(live) { this.live = live; }

  get bag() { return this.live.film.inventories.at(-1); }
  get frame() { return this.live.film.frames.at(-1); }
  get here() { return this.frame.player.pos.map(Math.floor); }
  // Under the ground, though there may be room for a whole herd.
  get under() {
    const [x, y, z] = this.here;
    if (this.live.inHole || y <= 20) return true;
    for (let up = y + 2; y < 26 && up < y + 9; up++) if (["stone", "dirt", "grass"].includes(this.name(x, up, z))) return true;
    return false;
  }
  get alone() { return !this.live.film.partner; }
  get wait() { return this.alone ? "Wait" : "let time pass"; } // the name of the button
  has(item) { return this.bag[item] ?? 0; }
  #made(item) { return this.live.film.events.some((e) => e.kind === "craft" && e.name === item && !e.player); }
  // The workbenches and furnaces that you put down yourself and that still stand, the nearest first. Those of the bot are its own.
  own(what, within) {
    const { film, world } = this.live, { frames, inventories } = film;
    if (this.film !== film) Object.assign(this, { film, upTo: 1, put: [] });
    for (; this.upTo < frames.length; this.upTo++) for (const [x, y, z, id] of frames[this.upTo].set ?? []) {
      const name = world.names[id];
      if (PUT_DOWN.includes(name) && (inventories[this.upTo][name] ?? 0) < (inventories[this.upTo - 1][name] ?? 0)) this.put.push([name, x, y, z]);
    }
    const far = (c) => Math.hypot(...sub3(c, this.here));
    return this.put.filter(([name, ...c]) => name === what && this.name(...c) === what && far(c) <= within).map(([, ...c]) => c).sort((a, b) => far(a) - far(b));
  }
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
    const worm = (this.frame.mobs ?? []).find((m) => m.kind === "gnaw")?.act, meal = worm === "circle" && this.food(true, true); // while it circles there is time for others, and for a bite
    const { phase } = this.live.news.partner ?? {};
    if (phase === "fight") return this.#fightTogether(meal);
    const upon = meal || (worm === "charge" || worm === "stunned" ? this.fight() : this.upon() || this.fight()); if (upon) return upon;
    const hungry = this.food(night); if (hungry) return hungry;
    const help = this.#help(); if (help) return help;
    const led = this.#led(); if (led) return led;
    if (open && now >= DUSK - 60 && now < DAWN && !this.armoured) return this.#shelter(now);
    const rest = this.rest(); if (rest) return rest;
    this.surface = false;
    const work = this.#work(next);
    if (night) {
      if (this.surface) { this.mark(null); return `Dawn comes in ${DAWN - now} steps. Down here husks do not reach you: ${this.wait}.`; }
      return `It is night above, so stay below. ${work}`;
    }
    return next === "first_night" && now < DUSK ? `Night falls in ${DUSK - now} steps. Until then, ${lower(work)}` : work;
  }

  fight() {
    const head = (this.frame.mobs ?? []).find((m) => m.kind === "gnaw");
    if (!head || !FIGHT[head.act] || !this.alone) return "";
    this.mark(null, "gnaw");
    // It wakes with a blow for whoever still stands beside it.
    const left = this.live.fight.at(this.live.film.count - 1)?.left ?? 9;
    return head.act === "stunned" && left <= 2 ? "It wakes. Get away from it, five blocks." : FIGHT[head.act];
  }

  // Where the heartroot is, once you have seen it or the bot has said so.
  get #root() {
    const { live } = this, own = live.blocksNear(["heartroot"]).find((cell) => live.seen.has(String(cell)));
    if (own) live.heartroot = own;
    if (live.heartroot) return live.heartroot;
    const said = this.live.film.partner?.says.findLast((e) => e.text?.startsWith("root "))?.text.split(" ")[1];
    return said ? [said & 63, said >> 12, (said >> 6) & 63] : null;
  }
  #far(cell) { return Math.max(...sub3(cell, this.here).map((d, k) => Math.abs(k === 1 ? d - 1 : d))); }

  // You hold, the bot strikes: that is how it begins, and the bot calls when it stands at the worm.
  #fightTogether(meal) {
    const { calls, slipped } = this.live.news.partner, head = (this.frame.mobs ?? []).find((m) => m.kind === "gnaw"), root = this.#root, away = root && this.#far(root) > 2;
    if (root) this.mark(null, "", root);
    if (calls && !slipped) return away ? "The bot calls for you. Go back to the glowing root, and hold it." : `The bot strikes: hold the root now. ${FINGERS ? "Keep the yellow button pressed" : "Keep G pressed"}.`;
    // It goes for whoever is nearer. The other one may stay where they are.
    const gap = (p) => (head ? Math.abs(head.pos[0] - p[0]) + Math.abs(head.pos[2] - p[2]) : Infinity), mine = gap(this.frame.player.pos) <= gap(this.live.film.partner.frames.at(-1).player.pos) + 3;
    if (head?.act === "charge" && mine) return FIGHT.charge;
    const upon = meal || this.upon(); if (upon) return upon;
    if (root) this.mark(null, "", root);
    if (slipped) return "Your hands have slipped and need rest. Stay near the root, three blocks away from the worm.";
    return away ? "Go back to the glowing root, but keep three blocks away from the worm." : "Stay at the root, three blocks away from the worm, until the bot calls.";
  }

  // Whoever hunts you is close enough to strike.
  upon() {
    const [x, y, z] = this.here, foe = (this.frame.mobs ?? []).find((m) => HOSTILE.includes(m.kind) && (m.pos[0] - x - 0.5) ** 2 + (m.pos[2] - z - 0.5) ** 2 + Math.min(...(m.kind === "husk" ? [0, 1] : [0]).map((up) => (m.pos[1] + up - y - 1) ** 2)) <= this.live.rules.strike && this.live.inSight([x + 0.5, y + 1.5, z + 0.5], m.pos.map(Math.floor)));
    if (!foe) return "";
    this.mark(null, foe.kind);
    return `A ${foe.kind} is upon you. ${KEY.hit} until it falls.`;
  }

  // Below 12 no wound heals, and at 0 you starve. Who is deep down has time until it gets low, and nobody is sent out at night.
  food(night, busy = false) {
    const { food, health, pos } = this.frame.player;
    if (food >= 12) return "";
    const has = this.live.rules.food.find((name) => this.bag[name]);
    if (has) return `You are hungry, and wounds do not heal. Eat the ${words(has)}: ${FINGERS ? "the button Eat" : "E"}.`;
    if (busy || night || (pos[1] <= 20 && pos[1] > SEAL && food > 6 && health > 8)) return "";
    if (pos[1] < SEAL) { this.mark(["glowcap"]); return "You are hungry, and wounds do not heal. Pick a glowcap, a mushroom that shines: it can be eaten."; }
    this.mark(["berry_bush"], "puffling");
    return `You are hungry, and wounds do not heal. ${this.under ? `Climb out with ${KEY.up}, then pick` : "Pick"} a bush with red berries, or strike a puffling${FINGERS ? "" : " with F"} for its meat.`;
  }

  // One fall ends the game for both. Whoever is well and wears iron can help the other out.
  #help() {
    const { partner } = this.live.film, bot = partner?.frames.at(-1).player;
    if (!bot || bot.health > 9 || this.frame.player.health < 12 || !this.armoured) return "";
    const near = (m) => Math.hypot(...sub3(m.pos, bot.pos)) < 6;
    if (!(this.frame.mobs ?? []).some((m) => HOSTILE.includes(m.kind) && near(m)) || Math.hypot(...sub3(bot.pos, this.here)) < 4) return "";
    this.mark(null, "", bot.pos.map(Math.floor));
    return "The bot is badly hurt and under attack. Go to it, where the mark points, and strike what is there.";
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

  rest() {
    const { health, food } = this.frame.player;
    this.resting = food >= 12 && health < (this.resting ? 16 : 8);
    return this.resting ? `You are badly hurt. Your wounds heal while you are not hungry: ${this.wait}, until you are better.` : "";
  }

  #work(next) {
    if (["wood", "workbench"].includes(next) && !this.has("workbench") && !this.#made("workbench")) return this.#firstBench(next);
    const worn = SMITH.filter(([item]) => this.recipe(item).worn || this.has(item));
    if (worn.length === SMITH.length || this.here[1] < SEAL || this.has("heartseed")) return this.below(next);
    if (!this.has("stone_pick")) return this.#stonePick();
    return this.#stoneAge() || this.#iron(SMITH.filter(([item]) => !worn.some(([had]) => had === item)));
  }

  // What to do for the first workbench, in the numbers of the server.
  #firstBench(next) {
    const [name, needed, have] = this.recipe("workbench").needs[0];
    if (next === "wood") { this.logs(); return "Press and hold on a tree trunk to cut it."; }
    if (have >= needed) return "Craft a workbench.";
    if (this.recipe(name).ready) return `Craft planks: ${have} of ${needed}.`;
    this.logs();
    return `Cut one more log: ${have} of ${needed} planks.`;
  }

  logs() { this.surface = true; this.mark(LOGS); }
  #wood(n, what) {
    if (this.has("plank") >= n) return "";
    if (this.has("log")) return `Craft planks: ${this.has("plank")} of ${n}, for ${what}.`;
    this.logs();
    return `${this.under ? `Climb out with ${KEY.up}, and cut` : "Cut"} another log: ${this.has("plank")} of ${n} planks, for ${what}.`;
  }

  // Stands beside it, or says how to get there. A furnace and a workbench can be carried and put down anywhere.
  #at(station, what) {
    const { near } = this.recipe(station === "furnace" ? "ingot" : "wood_pick");
    if (near) return "";
    if (this.has(station)) return this.putDown(station);
    const [cell] = this.own(station, WORK.packing);
    if (cell) { this.surface = cell[1] > 24; this.mark(null, "", cell); return `Go back to the ${station} and ${what}.${this.live.inHole ? ` ${KEY.up} puts a block under your feet, and lifts you out of a hole.` : ""}`; }
    if (station === "workbench") return this.#wood(6, "a new workbench") || "Craft a workbench.";
    return this.#stones(10, "a new furnace") || this.#at("workbench", "craft a furnace") || "Craft a furnace.";
  }
  #craft(item) { const { station } = this.recipe(item), what = `craft ${item === "iron_boots" ? "" : /^[aeiou]/.test(item) ? "an " : "a "}${words(item)}`; return this.#at(station, what) || `C${what.slice(1)}.`; }

  putDown(what) {
    this.live.choice ??= what;
    const [x, y, z] = this.here, room = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => [0, 1].some((up) => ["none", "cross"].includes(this.live.world.shape[this.live.world.get(x + a, y + up, z + b)])));
    return `Put the ${what} down: ${room ? `${KEY.put} the ground beside you` : `dig out a block beside you, then ${KEY.put} into the gap`}.`;
  }

  // Both come along: down there it is far back to the first workbench.
  pack(...others) {
    for (const what of ["workbench", ...others]) {
      const [cell] = this.has(what) ? [] : this.own(what, WORK.packing);
      if (cell && Math.hypot(...sub3(cell, this.here)) < 9) { this.mark(null, "", cell); return `Take the ${what} with you, you need it below. ${KEY.hold} it until it comes off.`; }
    }
    return "";
  }

  // What is still missing of so many stones. The way back up to the workbench takes blocks, too, and a shaft yields no more
  // than it costs, so the rest has to come out of its walls.
  #stones(needed, what) {
    const [x, y, z] = this.here, [bench] = this.has("workbench") ? [] : this.own("workbench", 40), climb = bench ? Math.max(0, bench[1] - y) : 0;
    const spare = Object.entries(this.bag).reduce((sum, [name, n]) => sum + (this.live.rules.placeable.includes(name) && !DEAR.includes(name) && name !== "stone" ? n : 0), 0), stone = this.has("stone"), all = needed + Math.max(0, climb - spare);
    if (stone >= all) return "";
    const walls = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => [0, 1].some((up) => this.name(x + a, y + up, z + b) === "stone"));
    return walls && climb > 1 ? `Stone: ${stone} of ${all}, for ${what} and the way up. ${KEY.hold} the stone walls beside you.` : `Stone: ${stone} of ${all}. ${climb > 1 ? "" : "It lies under the soil. "}Hold ${KEY.dig} to dig down.`;
  }

  // One thing at a time on the way to the stone pick.
  #stonePick() {
    if (this.has("workbench")) return this.putDown("workbench");
    if (!this.has("wood_pick")) return this.#wood(4, "a wood pick") || this.#craft("wood_pick");
    // More wood while the trees are near: for the handles, for cooking, and for a bench down there.
    if (!this.under && !this.has("stone") && this.has("plank") < WORK.logs) { const more = this.#wood(WORK.logs, "all the tools to come"); if (more) return more; }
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
    const before = this.pack("furnace") || this.#larder(); if (before) return before;
    const [x, y, z] = this.here, noCoal = coal < short, noOre = ore < short;
    this.mark([...(noOre ? ["iron_ore"] : []), ...(noCoal ? ["coal_ore"] : [])]);
    const what = item === "ingot" ? `Find ${[...(noCoal ? ["coal, black specks"] : []), ...(noOre ? ["iron, orange specks"] : [])].join(", and ")} in the stone.` : `For the ${words(item)}: iron ${ore + ingots} of ${needed}, coal ${coal + ingots} of ${needed}.`;
    if (this.live.aim) return `${what} Dig towards the mark.`;
    return `${what} ${y > WORK.level ? `Dig down with ${KEY.dig}.` : `Dig sideways${this.name(x, y - 1, z) === "deeprock" ? ", only an iron pick gets deeper" : ""}. ${FINGERS ? "Pinch" : "Scroll"} and drag to see more of the rock.`}`;
  }

  // From the dark rock to the tree in bloom.
  below(next) {
    const { partner } = this.live.news, [x, y, z] = this.here, { health, food } = this.frame.player, { world, film } = this.live;
    if (this.has("heartseed")) {
      const [a, , b] = film.heart, there = Math.hypot(a - x - 0.5, b - z - 0.5);
      this.mark(["sapling"], "", film.heart.map(Math.floor));
      if (there < 3 && Math.abs(film.heart[1] - y) < 3) return `Plant the heartseed at the sapling: ${FINGERS ? "tap Plant" : "P"}.`;
      return `You have the heartseed. ${this.live.inHole || y < 24 ? `Climb up with ${KEY.up}, and cut what is above you. A root cannot be cut: go round it` : "Bring it to the sapling, where the mark points"}.`;
    }
    if (partner && !partner.ready && y > SEAL - 1) return this.#botsIron(x, z);
    if (partner && next === "bloom" && !this.has("heartseed")) {
      this.mark(["sapling"], "", film.heart.map(Math.floor));
      return Math.hypot(film.heart[0] - x, film.heart[2] - z) < 6 && y > 24 ? "The bot plants the heartseed here. Let time pass." : `The bot brings the heartseed home. Come along: ${this.live.inHole || y < 24 ? `climb up with ${KEY.up}, and cut what is above you. A root cannot be cut: go round it` : "go to the sapling, where the mark points"}.`;
    }
    const gall = world.names.indexOf("gall"), left = y < SEAL ? QUARTERS.filter(([a, b]) => this.#still(gall, a, b)) : QUARTERS;
    const heal = food >= 12 && health < (left.length === 1 ? 19 : 16) ? ` Your wounds heal while you are not hungry: ${this.wait}, until you are better.` : "";
    if (y > SEAL - 1 && this.#larderNow + food - 12 < WORK.larder) {
      this.surface = true; this.mark(["berry_bush"], "puffling");
      return `Below there is little to eat. ${this.under ? `Climb out with ${KEY.up}, then take` : "Take"} food with you first, ${this.#larderNow} of ${WORK.larder - food + 12}: strike a puffling${FINGERS ? "" : " with F"} for its meat, or pick a bush with red berries.`;
    }
    if (y > SEAL - 1) return heal ? `Below the dark rock you will fall some blocks.${heal}` : `Dig down with ${KEY.dig}, through the dark rock: your iron pick cuts it. The worm lives below.`;
    if (this.live.inHole && y > 8) return `Dig on down with ${KEY.dig}, until you drop into the great cave.`;
    if (!left.length) return "All galls are cut. The worm wakes.";
    if (left.length === 1 && partner) { const first = this.#lastGall(food); if (first) return first; }
    if (left.length === 1 && food < 12) { const meal = this.food(false); if (meal) return meal; }
    if (left.length === 1 && !partner && heal) return `When the last gall is cut, the worm comes.${heal}`;
    const [[a, b]] = left.sort((p, q) => Math.hypot(p[0] - x, p[1] - z) - Math.hypot(q[0] - x, q[1] - z));
    const been = `quarter ${a} ${b}`, { seen } = this.live;
    if (Math.hypot(a - x, b - z) < 6) seen.set(been, true);
    this.mark(["gall"], "", seen.has(been) ? null : [a, 5, b]);
    return `${left.length === 1 && partner ? "Cut the last gall, and hurry back to the glowing root" : `Cut the galls that feed the worm: ${4 - left.length} of 4`}. ${this.live.aim && this.live.blocksNear(["gall"]).some((c) => String(c) === String(this.live.aim)) ? `The mark shows one. ${KEY.hold} it` : seen.has(been) ? "One is hidden in this quarter. Walk around, and look for its glow" : "Each quarter down here hides one, and it glows. The mark points to the next quarter"}. Walk around the ember, the glowing pools.`;
  }

  // The bot cannot be given anything, and it digs only near you. So stay while it finds iron, and then move on.
  #botsIron(x, z) {
    const { live } = this, { step } = this.frame, bag = live.film.partner.inventories.at(-1), found = Object.entries(bag).reduce((sum, [name, n]) => sum + (/iron|ingot/.test(name) ? n : 0), 0);
    if (live.botIron?.found !== found) live.botIron = { found, step, at: [x, z] };
    const { step: since, at } = live.botIron, far = Math.hypot(at[0] - x, at[1] - z);
    if (step - since > 240) {
      if (far < 18) return `The bot finds no more iron here. Go on, eighteen blocks to the side: it comes after you.${this.under ? " Dig sideways." : ""}`;
      live.botIron = { found, step, at: [x, z] };
    }
    if (!this.under) return `You have all your iron, the bot not yet. Dig yourself in with ${KEY.dig}, three blocks deep, and let time pass there.`;
    return "You have all your iron, the bot not yet. Stay down here and let time pass.";
  }

  // For two, the fight is at the heartroot. So first find it, leave the last gall until both are well, and come back.
  #lastGall(food) {
    const [x, y, z] = this.here, root = this.#root, bot = this.live.film.partner.frames.at(-1).player, { seen } = this.live;
    if (food < 12) { const meal = this.food(false); if (meal) return meal; }
    if (!root) {
      const left = QUARTERS.concat([[32, 32]]).filter((q) => !seen.has(`root ${q}`)).sort((p, q) => Math.hypot(p[0] - x, p[1] - z) - Math.hypot(q[0] - x, q[1] - z));
      for (const q of left) if (Math.hypot(q[0] - x, q[1] - z) < 6) seen.set(`root ${q}`, true);
      this.mark(["heartroot"], "", left.length ? [left[0][0], 5, left[0][1]] : null);
      return "One gall is left. Leave it for now, and look for the heartroot, where the great root ends and glows: there you two will fight.";
    }
    if (this.live.metAtRoot || (this.#far(root) <= 4 && Math.min(this.frame.player.health, bot.health) >= 17)) { this.live.metAtRoot = true; return ""; }
    this.mark(null, "", root);
    return this.#far(root) > 4 ? "One gall is left. First go to the glowing root, where the mark points: there you two will fight." : "This is the glowing root, where you two will fight. Let time pass until you are both well.";
  }

  // Whether the gall of this quarter is still there. That there is one in each stands in the rules.
  #still(gall, a, b) {
    const { world } = this.live;
    for (let y = 0; y < SEAL; y++) for (let z = b - 16; z < b + 16; z++) for (let x = a - 16; x < a + 16; x++) if (world.get(x, y, z) === gall) return true;
    return false;
  }
}
