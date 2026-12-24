"use strict";
// Plays the live page as somebody who knows nothing and does what the hint says, word for word. `obey.py` starts it.
//
// It reads the words at the top and those that the game says, and it looks where the page's mark points. It has what
// everybody has: it walks around things, remembers where it put something down, turns to look for what it does not see,
// and strikes back when it is told to. It knows no rule, no number and nothing about where things lie.

window.obey = async (most) => {
  const live = window.deeproot, { world } = live, log = [], home = {};
  cancelAnimationFrame(live.ticking);
  // The lens is still needed, to know what is in the picture. The picture itself is not.
  const { renderer } = live;
  renderer.refresh = () => {};
  renderer.draw = ({ eye, target, fov }) => {
    const aspect = innerWidth / innerHeight, view = M.mul(M.perspective(lensFor(fov, aspect), aspect, 0.08, 700), M.look(eye, target, [0, 1, 0]));
    renderer.lens = { eye, view, inverse: M.invert(view) };
  };
  live.help.hidden = true;

  let luck = live.film.json.seed + 1;
  const dice = (n) => { luck = (luck * 48271) % 2147483647; return luck % n; };
  const last = () => live.film.frames.at(-1), step = () => last().step, pos = () => last().player.pos.map(Math.floor), bag = () => live.film.inventories.at(-1);
  const name = (x, y, z) => (x < 0 || y < 0 || z < 0 || x >= world.X || y >= world.Y || z >= world.Z ? "stone" : world.names[world.get(x, y, z)]);
  const passes = (c) => ["none", "water", "cross"].includes(world.shape[world.get(...c)]) || /air|water|grass$|flower|glowcap|torch/.test(name(...c)), wet = (c) => /water|ember/.test(name(...c));
  const goal = () => live.goal.innerText.split("\n").slice(1).join(" "), said = () => live.say.textContent, over = () => live.news.status !== "playing";
  const SIDES = [[1, 0], [0, 1], [-1, 0], [0, -1]];

  const pump = async (seconds = 0.2) => { window.clock += seconds * 1000; live.second += seconds; live.advance(seconds); live.draw(seconds); while (live.busy) await new Promise((done) => setTimeout(done, 0)); };
  // One action, and the picture after it.
  const act = async (...action) => { const from = step(); live.say.textContent = ""; live.once = action; for (let k = 0; k < 12 && step() === from && !over(); k++) await pump(); await pump(); return step() > from && !live.news.message; };
  const press = async (key) => { const from = step(); live.say.textContent = ""; dispatchEvent(new KeyboardEvent("keydown", { key })); dispatchEvent(new KeyboardEvent("keyup", { key })); for (let k = 0; k < 6 && step() === from && !over(); k++) await pump(); await pump(); return step() > from && !live.news.message; };
  const look = async () => { for (let k = 0; k < 8 && !live.aim; k++) { live.manual.turn += Math.PI / 4; for (let i = 0; i < 4; i++) await pump(); } return live.aim; };

  // Holding the mouse on a block until it breaks.
  const mine = async (cell) => { for (let k = 0; k < 60 && !over() && !passes(cell); k++) if (!(await act("mine", { at: cell }))) return passes(cell); return true; };
  const near = ([x, y, z]) => { const p = last().player.pos; return (x + 0.5 - p[0]) ** 2 + (y - p[1] - 1) ** 2 + (z + 0.5 - p[2]) ** 2 <= live.rules.reach; };
  const open = ([x, y, z]) => [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]].some(([a, b, c]) => passes([x + a, y + b, z + c]));

  // Around things, up one block and down three, as people walk. `there` says whether a place will do.
  const way = (there, far = 1800) => {
    const from = pos(), seen = new Map([[String(from), null]]), queue = [from];
    for (let k = 0; k < queue.length && k < far; k++) {
      const [x, y, z] = queue[k];
      if (k && there(queue[k])) { const path = []; for (let c = queue[k]; c; c = seen.get(String(c))) path.unshift(c); return path.slice(1); }
      for (const [a, b] of SIDES) {
        let to = [x + a, y, z + b];
        if (!passes(to) || !passes([to[0], y + 1, to[2]])) { if (!passes([x, y + 2, z])) continue; to = [to[0], y + 1, to[2]]; if (!passes(to) || !passes([to[0], y + 2, to[2]])) continue; }
        while (to[1] > y - 4 && passes([to[0], to[1] - 1, to[2]]) && !wet([to[0], to[1], to[2]])) to = [to[0], to[1] - 1, to[2]];
        if (y - to[1] > 3 || name(...to) === "ember" || seen.has(String(to))) continue;
        seen.set(String(to), queue[k]); queue.push(to);
      }
    }
    return null;
  };
  const DIRECTIONS = { "1,0": "east", "-1,0": "west", "0,1": "south", "0,-1": "north" };
  const walk = async (path, most_ = 25) => { for (const c of path.slice(0, most_)) { const p = pos(), way_ = DIRECTIONS[`${Math.sign(c[0] - p[0])},${Math.sign(c[2] - p[2])}`]; if (!way_ || over()) return false; if (!(await act("move", { dir: way_ }))) return false; if (/strikes you/.test(said())) return false; } return true; };
  const reachable = (cell) => { const c = [cell[0] + 0.5, cell[1], cell[2] + 0.5]; return ([x, y, z]) => (x + 0.5 - c[0]) ** 2 + (c[1] - y - 1) ** 2 + (z + 0.5 - c[2]) ** 2 <= live.rules.reach; };
  const wander = async () => { const [a, b] = SIDES[dice(4)], p = pos(), path = way(([x, y, z]) => (x - p[0]) * a + (z - p[2]) * b >= 8 && !wet([x, y, z])); if (path) return walk(path, 12); return walk(way(() => dice(30) === 0) ?? [], 12); };

  // Through whatever is in the way, two blocks high, a step up or down where the goal is higher or lower.
  const tunnel = async ([a, b], rise = 0) => {
    const [x, y, z] = pos(), to = [x + a, y + rise, z + b];
    if (rise > 0) await mine([x, y + 2, z]);
    for (const h of rise < 0 ? [1, 0, -1] : [1, 0]) if (!(await mine([to[0], (rise < 0 ? y : to[1]) + h, to[2]]))) return false;
    return act("move", { dir: DIRECTIONS[`${a},${b}`] });
  };
  const climb = async () => {
    if (await press("b")) return true;
    const [x, y, z] = pos();
    if (/block above you/.test(said())) return mine([x, y + 2, z]);
    // Nothing to put under the feet, so the walls have to give it.
    for (const [a, b] of SIDES) for (const h of [0, 1]) if (!passes([x + a, y + h, z + b]) && (await mine([x + a, y + h, z + b]))) return true;
    return false;
  };
  const digDown = async () => { const [x, y, z] = pos(); if (await act("mine", { at: [x, y - 1, z] })) return true; const [a, b] = SIDES[dice(4)]; return tunnel([a, b]); };
  const toward = async (cell) => {
    if (near(cell) && open(cell)) return true;
    const path = way(reachable(cell));
    if (path) { await walk(path); return near(cell) && open(cell); }
    const [x, y, z] = pos(), dx = cell[0] - x, dz = cell[2] - z;
    if (!dx && !dz) await (cell[1] < y ? digDown() : climb());
    else await tunnel(Math.abs(dx) >= Math.abs(dz) ? [Math.sign(dx), 0] : [0, Math.sign(dz)], Math.sign(cell[1] - y));
    return near(cell) && open(cell);
  };

  let course = dice(4), run = 0;
  const RULES = [
    [/Eat the/, () => press("e")],
    [/berries|puffling/, async () => {
      if (/limb out/.test(goal()) && live.inHole) return climb();
      const [cell] = [live.aim ?? (await look())];
      if (!cell) return wander();
      const prey = (last().mobs ?? []).find((m) => m.kind === "puffling" && Math.hypot(m.pos[0] - cell[0], m.pos[2] - cell[2]) < 3);
      if (!(await toward(prey ? prey.pos.map(Math.floor) : cell))) return true;
      return prey ? act("attack", { id: prey.id }) : mine(cell);
    }],
    [/dig yourself in/, async () => { const from = pos()[1]; for (let k = 0; k < 40 && pos()[1] > from - 3 && !over(); k++) await digDown(); for (let k = 0; k < 8; k++) await pump(); return true; }],
    [/: (Wait|let time pass),/, async () => { live.waitButton.click(); for (let k = 0; k < 4000 && live.passing; k++) await pump(0.3); return true; }],
    [/tree trunk|log[:.]|another log/, async () => { const cell = live.aim ?? (await look()); if (!cell) return wander(); return (await toward(cell)) ? mine(cell) : true; }],
    [/limb out/, climb],
    [/ut the (workbench|furnace) down/, async () => {
      const what = goal().match(/ut the (workbench|furnace) down/)[1], [x, y, z] = pos();
      for (const h of [0, 1, -1]) for (const [a, b] of SIDES) { const c = [x + a, y + h, z + b]; if (passes(c) && !wet(c) && !passes([c[0], c[1] - 1, c[2]]) && (await act("place", { block: what, at: c }))) { home[what] = c; return true; } }
      return wander();
    }],
    // Up to it and close, not only within arm's reach: what can be crafted lights up when it is near enough.
    [/o back to the (workbench|furnace)/, async () => {
      const what = goal().match(/o back to the (workbench|furnace)/)[1], cell = live.aim ?? home[what];
      if (!cell) return live.inHole ? climb() : wander();
      const beside = ([x, y, z]) => Math.abs(x - cell[0]) + Math.abs(z - cell[2]) + Math.abs(y - cell[1]) <= 2, path = way(beside);
      if (path) return walk(path);
      return cell[1] > pos()[1] ? climb() : toward(cell);
    }],
    [/stone walls/, async () => { const [x, y, z] = pos(); for (const h of [0, 1, 2]) for (const [a, b] of SIDES) { const c = [x + a, y + h, z + b]; if (name(...c) === "stone" && open(c)) return mine(c); } return false; }],
    [/ind (coal|iron)/, async () => {
      const cell = live.aim;
      if (cell) return (await toward(cell)) ? mine(cell) : true;
      if (/Dig down/.test(goal()) && run < 1) { if (pos()[1] > 19) return digDown(); run = 1; }
      if (++run % 14 === 0) course = (course + 1 + dice(2)) % 4;
      return (await tunnel(SIDES[course])) || ((course = (course + 1) % 4), true);
    }],
    [/old (X|Dig) to dig/, digDown],
    [/raft (?:an? )?(\w+(?: \w+)?)/, async () => {
      const asked = goal().match(/raft (?:an? )?(\w+(?: \w+)?)/)[1], item = [asked, asked.split(" ")[0]].map((w) => w.replace(" ", "_").replace(/^planks$/, "plank").replace(/^wooden_pick$/, "wood_pick")).find((w) => live.news.recipes.some((r) => r.item === w));
      if (!item || !live.news.recipes.find((r) => r.item === item).ready) return false;
      return act("craft", { item });
    }],
  ];

  const told = () => live.film.milestones.map((m) => ({ name: m.name, step: live.film.frames[m.frame].step }));
  const counted = (text) => text.replace(/\d+/g, "#");
  let idle = 0, before = "", since = 0;
  for (let k = 0; k < 6; k++) await pump();
  while (!over() && step() < most) {
    const words = goal(), from = step(), at = String([pos(), JSON.stringify(bag())]);
    if (counted(words) !== before) { before = counted(words); since = from; log.push(`${from} (${pos()}) ${words}`); }
    if (/strikes back/.test(said())) { await act("attack"); if (/strikes you/.test(said())) continue; }
    const rule = RULES.find(([when]) => when.test(words));
    if (!rule) return { why: `no idea what to do: ${words}`, step: from, told: told(), log };
    const done = await rule[1]();
    // Nothing that changes, over and over: this is where a person gives up.
    idle = String([pos(), JSON.stringify(bag())]) === at && step() < from + 100 ? idle + 1 : 0;
    if (!done && idle > 3) await wander();
    if (idle > 40 || step() - since > 2400) return { why: `stuck at: ${words}`, step: step(), told: told(), log };
  }
  const death = live.film.events.findLast((e) => e.kind === "death");
  return { why: over() ? live.news.status + (death ? ` to ${death.by}, at: ${goal() || before}` : "") : "time", step: step(), told: told(), log };
};
