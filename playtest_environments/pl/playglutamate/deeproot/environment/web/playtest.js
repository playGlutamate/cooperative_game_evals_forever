"use strict";
// Deeproot for an AI player of `playtester`, see `playtest.py`. It plays this very page: the same picture, hints, bag and recipes as a
// person. Its actions are coarser than keys, and the server makes them of the game's own steps.

{
  const SIDES = ["ahead", "left", "right", "back"];
  const TURNS = { ahead: 0, right: 1, back: 2, left: 3 }, COMPASS = ["north", "east", "south", "west"];
  const plain = (text) => String(text).replaceAll("_", " ");
  const count = (most, usual, what) => ({ type: "integer", minimum: 1, maximum: most, default: usual, description: what });
  const place = (what) => ({ type: "integer", description: what });
  const page = () => window.deeproot;
  const frame = () => page().film.frames.at(-1);
  // Without a graphics card each picture takes long, and a player sees them one by one. So the page draws only what is new, and
  // leaves out what sways or drifts. `due` is the number of pictures still to draw; the first lets time pass for the camera and the mark.
  const NEW = 3, SETTLED = 0.5;
  const draw = Live.prototype.draw;
  Live.prototype.draw = function (dt) {
    if (this.due === undefined) {
      this.due = NEW;
      this.calm = true;
      this.looks = SLOW.looks; // no advice about slow browsers: that is for a person
      this.renderer.setQuality({ ...this.renderer.quality, scale: 0.8, shadow: 1024 });
    }
    if (this.due > 0) draw.call(this, this.due-- === NEW ? SETTLED : dt);
  };
  const redraw = () => { page().due = NEW; return new Promise((next) => { const wait = () => (page().due > 0 ? requestAnimationFrame(wait) : next()); wait(); }); };
  let done = { from: 0, actions: [] }, said = "", over = false;

  // The compass direction that the camera looks in, as the keys W, A, S and D use it.
  function facing() {
    const { turn } = page().manual, x = -Math.sin(turn), z = -Math.cos(turn);
    return Math.abs(x) > Math.abs(z) ? (x > 0 ? 1 : 3) : z > 0 ? 2 : 0;
  }
  const compass = (side) => COMPASS[(facing() + TURNS[side]) % 4];

  // Asks the server, and shows every step that it made.
  async function order(name, args = {}) {
    const live = page();
    while (live.busy) await new Promise((next) => requestAnimationFrame(next));
    // What was announced after the last order has been read. Only what is new stands over the picture.
    live.second += 4;
    live.say.classList.remove("on");
    const answer = await fetchOrder(live, { name, args });
    while (live.timeline.behind(live.second) > 0) await new Promise((next) => requestAnimationFrame(next));
    await redraw();
    const { status } = live.news;
    if (status !== "playing" && !over) {
      over = true;
      window.playtester[status === "won" ? "won" : "lost"](status === "won" ? "The tree blooms." : "The keeper falls. That was your one life.");
    }
    return answer;
  }
  async function fetchOrder(live, body) {
    await live.ask("/api/order", body);
    done = live.news.order ?? done;
    said = live.news.said ?? "";
    return said || "Done.";
  }

  function mark() {
    const { aim } = page();
    if (!aim || page().news.status !== "playing") return "";
    const { pos } = frame().player, x = aim[0] + 0.5 - pos[0], y = aim[1] - Math.floor(pos[1]), z = aim[2] + 0.5 - pos[2];
    const { turn } = page().manual, ahead = -Math.sin(turn) * x - Math.cos(turn) * z, right = Math.cos(turn) * x - Math.sin(turn) * z;
    const sides = [Math.abs(ahead) > 1 && (ahead > 0 ? "ahead" : "behind you"), Math.abs(right) > 1 && (right > 0 ? "to the right" : "to the left"), y > 1 && `${y} higher`, y < 0 && `${-y} lower`].filter(Boolean);
    return `The mark is ${Math.round(Math.hypot(x, z))} blocks away${sides.length ? `: ${sides.join(", ")}` : ""}.`;
  }

  // What the page shows in words and small pictures around the world.
  function observe() {
    const live = page();
    if (!live) return "The world is loading.";
    const { player, step } = frame(), bag = Object.entries(live.film.inventories.at(-1)), ready = live.news.recipes.filter((r) => r.ready);
    const now = step % DAY, light = now < DUSK ? `day, night falls in ${DUSK - now} steps` : now < DAWN ? `night, dawn comes in ${DAWN - now} steps` : "morning";
    return [
      live.goal.innerText.replace(/\s+/g, " "),
      mark(),
      `Health ${player.health} of 20, food ${player.food} of 20. Step ${step}: ${light}.`,
      `Bag: ${bag.map(([name, n]) => `${n} ${plain(name)}`).join(", ") || "empty"}.`,
      ready.length ? `You can craft now: ${ready.map((r) => plain(r.item)).join(", ")}.` : "",
    ].filter(Boolean).join("\n");
  }

  const about = `${STORY} You see the world from behind the keeper, the small figure in the middle. The page shows what to do next, and a mark points to it. Its hints speak of keys and the mouse: X is the action \`dig\` down, B is \`climb\`, C is \`craft\`, F is \`attack\`, E is \`eat\`, and right-click is \`place\`.`;

  const actions = {
    walk: ["Walk in a direction, as you look at the picture. Climbs single blocks. Stops when something is in the way or happens", { direction: SIDES, blocks: count(12, 4, "How far") }, ({ direction, blocks = 4 }) => order("walk", { way: compass(direction), blocks })],
    go_to_mark: ["Walk to the mark in the picture, around what is in the way, until you can reach it", {}, () => (page().aim ? order("go", { at: page().aim }) : window.playtester.refuse("There is no mark now. Look around, or walk on."))],
    dig: ["Cut or dig until the block breaks. mark: the marked thing, and more of the same kind beside it. ahead, left, right, back: a passage two blocks high, and you walk into it. down: under your feet, and you fall in. up: over your head", { where: ["mark", "ahead", "left", "right", "back", "down", "up"], blocks: count(8, 1, "How many blocks, one after the other") }, ({ where, blocks = 1 }) => {
      if (where === "mark" && !page().aim) return window.playtester.refuse("There is no mark now.");
      return order("dig", { where: where in TURNS ? compass(where) : where, blocks, ...(where === "mark" ? { at: page().aim } : {}) });
    }],
    dig_at: ["Cut or dig the block that you see at a place in the picture, if it is in reach, about 4 blocks. Then more of the same kind beside it", { x: place("Pixels from the left"), y: place("Pixels from the top"), blocks: count(8, 1, "How many blocks") }, ({ x, y, blocks = 1 }) => {
      const hit = page().at(x, y);
      if (!hit?.cell) return window.playtester.refuse("There is no block at that place in the picture.");
      if (!hit.near) return window.playtester.refuse("That block is too far away. Walk closer.");
      return order("dig", { where: "mark", at: hit.cell, blocks });
    }],
    place: ["Put a block from your bag down beside you", { block: ["workbench", "furnace", "torch", "dirt", "stone", "sand", "log", "plank", "glowcap"], where: { type: "string", enum: SIDES, default: "ahead" } }, ({ block, where = "ahead" }) => order("place", { block, way: compass(where) })],
    climb: ["Put blocks from your bag under your own feet, to get out of a hole. Cuts what is over your head", { blocks: count(10, 3, "How high") }, ({ blocks = 3 }) => order("climb", { blocks })],
    craft: ["Make something. `recipes` shows what it takes", { item: ["plank", "workbench", "wood_pick", "wood_axe", "stone_pick", "stone_axe", "stone_sword", "furnace", "torch", "cooked_meat", "ingot", "iron_pick", "iron_sword", "iron_helm", "iron_plate", "iron_boots"], times: count(8, 1, "How often") }, ({ item, times = 1 }) => order("craft", { item, times })],
    recipes: ["Read the list of recipes. Takes no time in the game", {}, () => page().news.recipes.filter((r) => !r.worn).map((r) => `${plain(r.item)}: ${r.needs.map(([name, n, have]) => `${n} ${plain(name)} (you have ${have})`).join(", ")}${r.station ? `, at a ${r.station}` : ""}`).join("; ")],
    attack: ["Go for the nearest creature and strike until it falls or gets away", {}, () => order("attack")],
    eat: ["Eat something from your bag", {}, () => order("eat")],
    wait: ["Let time pass until something happens", { steps: count(200, 40, "The most steps") }, ({ steps = 40 }) => order("wait", { steps })],
    look: ["Turn the camera around the keeper, or tilt it. Takes no time in the game", { to: ["left", "right", "behind", "higher", "lower", "closer", "further"] }, ({ to }) => {
      const view = page().manual, by = { left: Math.PI / 2, right: -Math.PI / 2, behind: Math.PI }[to] ?? 0;
      page().help.hidden = true;
      view.turn += by;
      view.tilt = clamp(view.tilt + ({ higher: 0.35, lower: -0.35 }[to] ?? 0), -0.5, 1.45);
      view.far = clamp(view.far * ({ closer: 0.6, further: 1.7 }[to] ?? 1), 2.5, 95);
      return redraw().then(() => "You look around.");
    }],
    plant: ["Give the heartseed to the sapling, from close by", {}, () => order("plant")],
  };

  window.playtester?.connect({ name: "Deeproot", about, observe, state: () => ({ ...done, milestones: page()?.film.milestones.map((m) => m.name) ?? [] }) });
  for (const [name, [words, args, run]] of Object.entries(actions)) window.playtester?.action(name, words, run, args);
}
