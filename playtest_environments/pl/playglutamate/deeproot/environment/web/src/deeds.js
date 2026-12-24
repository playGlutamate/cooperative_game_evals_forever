"use strict";
// What a keeper is doing, in a few words. The film is known to its end, so "Digs for iron ore" is said only of a keeper
// that digs, and has iron ore soon after. Nothing here guesses what a bot has in mind.

const SOON = 150, HEARD = 1.3; // steps to look ahead for what the digging leads to, and seconds that words stay at least
const FINDS = { iron_ore: "iron ore", coal_ore: "coal", log: "wood", pale_log: "wood", berry_bush: "berries", glowcap: "glowcaps", gall: "a gall" };
const FOES = { husk: "a husk", ember: "an ember", rootling: "a rootling", puffling: "a puffling" };
const thing = (name) => { const words = name.replaceAll("_", " "); return /^(torch|ingot|plank)$/.test(name) ? `${words}${name === "torch" ? "es" : "s"}` : /boots|meat/.test(name) ? words : `${/^[aeiou]/.test(words) ? "an" : "a"} ${words}`; };

// For each frame what the keeper does there.
function deedsOf(film) {
  const { frames, count, fight } = film, deeds = new Array(count), acts = frames.map((f) => f.player.act);
  const mine = (e) => e.player === undefined || e.player === film.who;
  let find = null, blow = null; // the next of its kind, going backwards
  for (let f = count - 1; f >= 0; f--) {
    let made = null;
    for (const e of frames[f].events ?? []) {
      if (!mine(e)) continue;
      const what = e.block ?? e.item ?? e.mob ?? e.name;
      if (e.kind === "break" && FINDS[what]) find = { f, what };
      if (e.kind === "kill" && FOES[what] && e.by !== "sun") blow = { f, what };
      if (e.kind === "craft") made = what;
    }
    const near = acts.slice(Math.max(0, f - 6), f + 7), often = (act) => near.filter((a) => a === act).length;
    if (f >= fight[0] && f <= fight[1]) deeds[f] = "Fights the worm";
    else if (f >= film.bloomFrame) deeds[f] = "The tree blooms";
    else if (made) deeds[f] = `Makes ${thing(made)}`;
    else if (often("attack") && blow && blow.f - f < 25) deeds[f] = `Fights ${FOES[blow.what]}`;
    else if (often("eat")) deeds[f] = "Eats";
    else if (often("idle") > 8) deeds[f] = "Waits";
    else if (find && find.f - f < SOON && !/^(berry_bush|glowcap)$/.test(find.what)) deeds[f] = /_ore$/.test(find.what) && often("mine") > 2 ? `Digs for ${FINDS[find.what]}` : !/_ore$/.test(find.what) && find.f - f < 25 ? `Cuts ${FINDS[find.what]}` : `On the way to ${FINDS[find.what]}`;
    else if (find && find.f - f < 30) deeds[f] = `Picks ${FINDS[find.what]}`;
    else deeds[f] = often("mine") > 2 ? "Digs" : often("place") > 2 ? "Builds" : "Walks";
  }
  return deeds;
}

// The same in seconds of a film page, where many steps can pass in one: [from, words]. No words come and go in a blink:
// of those that share a moment, the ones with most of it are said.
function wordsOf(film, timeline) {
  const deeds = deedsOf(film), said = [], end = timeline.second(film.count - 1);
  for (let s = 0; s < end; s += HEARD) {
    const votes = new Map();
    for (let t = s; t < s + HEARD; t += 0.05) { const deed = deeds[Math.min(film.count - 1, Math.floor(timeline.frame(t)))]; votes.set(deed, (votes.get(deed) ?? 0) + (deed.startsWith("Makes") ? 3 : 1)); }
    const [[words]] = [...votes].sort((a, b) => b[1] - a[1]);
    if (said.at(-1)?.[1] !== words) said.push([s, words]);
  }
  return said;
}
const wordsAt = (said, second) => said.findLast(([from]) => from <= second)?.[1] ?? "";
