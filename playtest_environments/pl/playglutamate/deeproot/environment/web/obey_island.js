"use strict";
// What somebody does with the hints of a strange island, added to `obey.js`. They do what the words say. Where the words
// leave something open, such as how much to put in, dice decide, since a stranger could do anything.

window.islandRules = ({ live, act, press, goal, bag, dice, digDown, toward, mine, wander, tunnel, look, pos, climb }) => {
  const plain = (name) => name.replaceAll("_", " "), has = (name) => bag()[name] ?? 0;
  const item = (words) => live.news.recipes.map((r) => r.item).sort((a, b) => b.length - a.length).find((name) => words.replace("wooden", "wood").includes(plain(name)));
  const materials = (words) => ["iron_ore", "ingot", "stone", "plank", "log", "coal", "dirt", "meat"].filter((name) => new RegExp(`\\b${plain(name)}\\b`).test(words));
  const put = (thing, use) => (Object.keys(use).length ? act("craft", { item: thing, use }) : false);
  let course = dice(4), run = 0;
  return [
    [/as it worked before|is enough for sure/, () => {
      const words = goal(), [, thing, much] = words.match(/make (.+?): (.+?), as it/) ?? words.match(/goes into (.+?)\. (.+?) is enough/);
      return put(item(thing), Object.fromEntries([...much.matchAll(/(\d+) ([a-z ]+?)(?=,| and|$)/g)].map(([, n, name]) => [name.replaceAll(" ", "_"), Number(n)])));
    }],
    [/nobody knows what it takes here/, () => {
      const [, thing, could] = goal().match(/You need (.+?), and nobody knows what it takes here\. (.+?)\. /), held = materials(could).filter(has);
      if (/one of each/.test(goal())) return put(item(thing), Object.fromEntries(held.map((name) => [name, 1])));
      return put(item(thing), Object.fromEntries(held.filter((_, k) => !k || dice(2)).map((name) => [name, 1 + dice(Math.min(8, has(name)))])));
    }],
    [/Something is still missing from/, () => {
      const [, thing, could] = goal().match(/missing from (.+?)\. .*it could be (.+?)\./), name = item(thing), held = materials(could).filter(has);
      // The workbench keeps what went in last time.
      const kept = Object.fromEntries(Object.entries(live.put[name] ?? {}).filter(([, n]) => n > 0)), more = /one of each/.test(goal()) ? held : held.length ? [held[dice(held.length)]] : [];
      return put(name, { ...kept, ...Object.fromEntries(more.map((m) => [m, 1])) });
    }],
    [/four blocks deep/, async () => { const from = pos()[1]; for (let k = 0; k < 50 && pos()[1] > from - 4 && live.news.status === "playing"; k++) await digDown(); return true; }],
    [/Eat: |Try it: /, () => press("e")],
    [/Look for something else/, wander],
    [/a tree\./, async () => { if (/limb out/.test(goal())) return climb(); const cell = live.aim ?? (await look()); if (!cell) return wander(); return (await toward(cell)) ? mine(cell) : true; }],
    [/earth at the mark/, async () => { const cell = live.aim; return cell ? (await toward(cell)) ? mine(cell) : true : digDown(); }],
    [/some earth/, () => (/limb out/.test(goal()) ? climb() : digDown())],
    [/specks|owards the mark|Dig sideways\.$/, async () => {
      const cell = live.aim ?? (/ideways/.test(goal()) ? await look(4) : null);
      if (cell) return (await toward(cell)) ? mine(cell) : true;
      if (/dig down/.test(goal())) return digDown();
      if (++run % 14 === 0) course = (course + 1 + dice(2)) % 4;
      return (await tunnel(SIDES_[course])) || ((course = (course + 1) % 4), true);
    }],
  ];
};
const SIDES_ = [[1, 0], [0, 1], [-1, 0], [0, -1]];
