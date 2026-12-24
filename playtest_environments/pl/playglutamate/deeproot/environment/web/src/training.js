"use strict";
// Follows a training while it runs. All numbers come from the trainer's lines; only sums and averages are worked out here. What a bot wins in training, on fixed worlds and in the last test stay three things.
// Text from the data only ever reaches the page through textContent.

const NEAR_END = 0.85; // the part of a film after which it is played out
const ASK = 1000, QUIET = 300; // milliseconds between two questions; seconds without news before the page says so
const BUDGET = 0.2, SCENE = 0.8, FREE = 2; // how many processor cores drawing the films may take, during the training, in the few short scenes of a first time, and after it
const several = (n, word) => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;

// What the lines say, put in order. `reference_bot/TRAINING.md` describes them.
class Story {
  constructor() { this.start = null; this.rounds = []; this.members = []; this.firsts = []; this.lives = 0; this.by = new Map(); this.test = null; this.stopped = false; }
  take(line) {
    if (line.kind === "start") Object.assign(this, new Story(), { start: line });
    if (line.kind === "member") { if (this.members[0]?.round !== line.round) { this.before = this.members; this.members = []; } const known = this.members.find((m) => m.member === line.member); this.members = [...this.members.filter((m) => m !== known), known?.life ? { ...line, life: known.life } : line]; this.lives += line.stage === "fight" ? 0 : line.games; this.by.set(`${line.round} ${line.member} ${line.life ? "first" : "more"}`, { lives: this.lives, had: line.life?.had }); }
    if (line.kind === "first") this.firsts.push(line);
    if (line.kind === "round") { this.rounds.push(line); this.test = null; }
    if (line.kind === "test") this.test = line;
    // Somebody trains further: the test is not the last word any more.
    if (this.test && (this.test.round < this.start.rounds || this.members[0]?.round > this.test.round)) this.test = null;
    this.stopped = line.kind === "stop"; this.further = line.further;
  }
  // How many lives there had been when this one was over. The film of a first time comes a little later.
  livesBy({ round, member, name }) { const first = this.by.get(`${round} ${member} first`); return (first?.had.includes(NINE.indexOf(name)) ? first : this.by.get(`${round} ${member} more`) ?? first ?? this).lives; }
  get last() { return this.rounds.at(-1); }
  // The round that is being played, or the last one if none is.
  get now() { return this.members[0]?.round > (this.last?.round ?? -1) ? this.members[0].round : this.last?.round; }
}

const isFight = (member) => member.stage === "fight";
// In which column a member stands, and what the columns mean.
const reachedBy = (member) => member.reached.reduce((a, b) => a + b, 0) / member.games;
const columnsOf = (member) => (isFight(member) ? Array.from({ length: member.games + 1 }, (_, n) => several(n, "win")) : ["None", ...NINE.map((name) => titleOf(name)[0])]);
const columnOf = (member) => (isFight(member) ? member.wins : Math.round(reachedBy(member)));
const average = (list) => list.reduce((a, b) => a + b, 0) / list.length;

// What most worlds see of the nine milestones, and what they do not.
const ENOUGH = 30; // rounds of the whole game after which each of three bots won most worlds
function progress({ last, test }) {
  const { reached, games, of } = test.reached ? { ...test, of: "new" } : { ...last.check, of: "check" };
  const names = (often) => NINE.filter((_, i) => reached[i] > games / 2 === often).map((name) => titleOf(name)[0]);
  return { games, of, can: names(true), not: names(false), rounds: last.round < ENOUGH ? ENOUGH : last.round + 10 };
}

// One film on the page: its picture, what the bot does and has reached, and its name.
class FilmView {
  constructor(film, { name, clock, bot, small = false }) {
    const canvas = make("canvas", { role: "img", ariaLabel: `The bot's run: ${name}` }), { status, steps } = film.json.result;
    const pips = make("ol", { className: "pips", ariaLabel: "Milestones" }, ...NINE.map((m) => make("li", { title: titleOf(m)[0] }))), end = make("p", { className: "end", hidden: true }), deed = make("p", { className: "deed" }), now = make("small");
    end.append(make("strong", { textContent: status === "won" ? "The tree blooms" : film.events.some((e) => e.kind === "death" && e.by === "time") ? "The time is up" : status === "lost" ? "The keeper falls" : "The run stops here" }), `${film.reached} of 9 milestones in ${steps.toLocaleString("en")} steps`);
    const player = new Runner(film, { canvas, clock }), { gl } = player.renderer, card = gl.getExtension("WEBGL_debug_renderer_info");
    FilmView.soft ??= options.has("soft") || /swiftshader|llvmpipe|softpipe|software|basic render/i.test(card ? gl.getParameter(card.UNMASKED_RENDERER_WEBGL) : "");
    player.renderer.setQuality(FilmView.soft ? { scale: small ? 0.75 : 0.6, shadow: 512, shadowEvery: 6 } : { scale: 1, shadow: 1024, shadowEvery: 2 });
    Object.assign(this, { name, film, player, canvas, bot, pips, deed, end, now, nodes: [make("div", { className: "picture" }, canvas, pips, deed, end), make("h2", {}, name, now)] });
  }

  // The words for a moment of the clock.
  tell(second) {
    const { film, player, pips, deed, end, now } = this, frame = Math.floor(player.clock.frame(second)), reached = film.milestones.filter((m) => m.frame <= frame), last = reached.at(-1);
    [...pips.children].forEach((li, i) => li.classList.toggle("on", i < reached.length));
    const text = last ? `${titleOf(last.name)[0]}, ${reached.length} of 9` : "";
    if (now.textContent !== text) now.textContent = text;
    end.hidden = frame < film.count - 1;
    const words = end.hidden && second > player.clock.at[0] / 2 ? player.doing(second) : ""; // not over the flight to the island
    if (deed.textContent !== words) deed.textContent = words;
  }
}

class Films {
  constructor(get, changed) {
    this.get = get; this.changed = changed; this.films = new Map(); this.playing = true; this.second = 0; this.turn = 0; this.views = [];
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches && !options.has("motion");
    if (this.calm) this.playing = false;
  }

  // `rounds`: every round with a film. All show the same world, so the newest bot takes over at the step where the
  // films are. Close to their end they are played out first.
  offer(rounds) {
    this.rounds = rounds;
    const [view] = this.views;
    if (!view || (this.picked === undefined && this.next !== view.number && this.frame < view.film.count * NEAR_END)) this.show(this.frame);
  }

  get frame() { return this.clock ? Math.floor(this.clock.frame(this.second)) : 0; }

  get next() { return this.picked ?? this.rounds?.at(-1)?.round; }

  pick(round) { this.picked = round; this.show(); }

  async show(from = 0) {
    if (this.loading) return;
    const next = this.next, first = this.rounds[0].round;
    this.loading = true;
    try {
      const wanted = this.alone ? [next] : [...new Set([next, first])], films = [];
      for (const n of wanted) { if (!this.films.has(n)) this.films.set(n, await this.get(n)); films.push(this.films.get(n)); }
      for (const n of this.films.keys()) if (!wanted.includes(n)) this.films.delete(n);
      this.#stage(wanted, films, from);
    } catch (error) { console.error(error); this.trouble = next; if ($("film-wait")) $("film-wait").textContent = `The film of round ${next} cannot be shown: ${error.message}`; } finally { this.loading = false; }
    if (this.next !== next && this.picked !== undefined) this.show();
  }

  #stage(numbers, films, from) {
    const events = films.flatMap((f) => [...f.events, ...(f.json.result?.status === "lost" ? [{ kind: "kill", name: "", frame: f.count - 1 }] : [])]);
    this.clock = new Timeline({ count: Math.max(...films.map((f) => f.count)), events, frames: films.length === 1 ? films[0].frames : undefined, bloomFrame: Math.min(...films.map((f) => f.bloomFrame)), fight: [Infinity, Infinity] }, true);
    const before = this.views;
    this.views = numbers.map((n, i) => {
      const old = before.find((v) => v.number === n && v.film === films[i]);
      if (!old) return Object.assign(new FilmView(films[i], { name: n === this.rounds[0].round ? "Before training" : `After round ${n}`, clock: this.clock }), { number: n });
      old.player.clock = this.clock; old.player.direct();
      return old;
    });
    for (const v of before) if (!this.views.includes(v)) v.player.renderer.gl.getExtension("WEBGL_lose_context")?.loseContext();
    // The newest run in the large place, and the one before training beside it.
    this.views.forEach((v, i) => { const place = $(i ? "first" : "now"); place.replaceChildren(...v.nodes); place.dataset.bot = v.number === this.rounds[0].round ? "zero" : "trained"; place.hidden = false; });
    if (numbers.length === 1) $("first").hidden = true;
    this.seek(this.calm ? this.clock.length : from ? this.clock.second(from) : 0);
    this.changed();
  }

  seek(second) {
    this.second = clamp(second, 0, this.clock.length);
    for (const { player } of this.views) { player.seek(this.second, 0.3); player.draw(); }
    this.words();
  }

  words() { for (const view of this.views) view.tell(this.second); }

  // One picture is drawn at a time. The newest run gets two of three.
  tick(dt) {
    if (!this.views.length || !this.playing || this.loading) return 0;
    this.second += dt;
    if (this.second >= this.clock.length) {
      if (this.views[0].number !== this.next && this.trouble !== this.next) { this.show(); return 0; }
      this.seek(0);
    }
    const began = performance.now(), view = this.views[this.views.length > 1 && this.turn++ % 3 === 2 ? 1 : 0];
    for (const { player } of this.views) { player.second = this.second; player.advance(Math.min(0.25, dt)); }
    view.since = Math.min(0.5, (view.since ?? 0) + dt); view.player.draw(view.since * (this.views.length > 1 ? 1.5 : 1)); view.since = 0;
    // Without a graphics card the drawing itself is the cost, and only waiting for it tells how much.
    if (FilmView.soft) { const { gl } = view.player.renderer; gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); }
    this.words();
    return (performance.now() - began) * (FilmView.soft ? navigator.hardwareConcurrency || 4 : 1);
  }
}

class Page {
  constructor(get) {
    this.story = new Story(); this.crowd = new Crowd($("crowd"), matchMedia("(prefers-reduced-motion: reduce)").matches && !options.has("motion"));
    this.films = new Films(get, () => this.curve());
    this.ending = new Ending(get, this.films.calm);
    this.calm = this.crowd.calm; this.swarm = new Swarm($("swarm"), this.crowd.tiles, this.calm); this.firsts = new Firsts(get, this.crowd.tiles, this.calm);
    $("tally").replaceChildren(...NINE.map((name) => { const icon = make("canvas"); drawIcon(icon, SIGNS[name], this.crowd.tiles); return make("li", { title: titleOf(name)[0] }, icon, make("i"), make("b")); }));
    drawLogo($("logo"));
    $("play").addEventListener("click", () => { if (this.ending.shown) { this.ending.playing = !this.ending.playing; if (this.ending.playing && this.ending.second >= this.ending.clock.length) this.ending.seek(0); this.button(); return; } this.films.playing = !this.films.playing; if (this.films.playing && this.films.clock && this.films.second >= this.films.clock.length) this.films.seek(0); this.button(); });
    $("newest").addEventListener("click", () => { this.films.picked = undefined; if (this.ending.away) this.ending.back(); else this.films.show(); this.curve(); this.button(); });
    new ResizeObserver(() => this.curve()).observe($("chart"));
    this.button();
  }

  button() { const words = (this.ending.shown ? this.ending : this.films).playing ? "Pause films" : "Play films"; if ($("play").textContent !== words) $("play").textContent = words; }

  // `at_once`: the page was opened in the middle, so what is long past does not run in again.
  take(lines, at_once = false) {
    if (!lines.length) return;
    const { story, crowd } = this;
    for (const line of lines) {
      story.take(line);
      if (line.kind === "member") {
        if (crowd.round !== line.round) { crowd.begin(line.stage, columnsOf(line)); crowd.round = line.round; }
        crowd.add(line.member, columnOf(line), at_once);
        if (line.life) this.live(line, at_once);
        else if (this.swarm.round === line.round) this.swarm.best(line.member); // measured once more, so it is among the best
      }
      if (line.kind === "first") this.firsts.take(line, story.livesBy(line), at_once, !this.given);
      if (line.kind === "round" && line.kept?.length) { crowd.keep(line.kept, at_once); this.swarm.keep(line.kept); }
      this.swarm.rest = Boolean(story.test || story.stopped);
    }
    this.arrange(); this.firsts.next();
    if (!story.test) this.ending.hide(true); else if (story.rounds.some((r) => r.plan)) this.ending.show(story.rounds, story.firsts); // a bot that learns the whole game
    if (story.rounds.length) this.films.offer(story.rounds);
    this.plan(); this.words(); this.curve(); crowd.draw(); this.swarm.draw(); this.count(); // when nothing moves, nobody else counts
  }

  // The first life of a new plan, on the map of the world in which all new plans of the round live.
  live({ round, member, life }, at_once) {
    const { swarm } = this;
    if (swarm.round !== round) {
      this.tallied = swarm.round === undefined ? null : this.tally(); swarm.begin(round); swarm.seed = life.seed;
      if (!this.given) fetch(`/world/${life.seed}`).then((answer) => answer.json()).then((world) => { if (swarm.round === round) swarm.enter(world); }).catch(() => {});
    }
    swarm.add(member, life, at_once);
  }

  // How many lives of the round reached each milestone.
  tally(lives = this.swarm.lives) { return NINE.map((_, i) => lives.filter((l) => l.had.includes(i)).length); }

  // A bot that learns the whole game has a page of its own: every life on a map, and a shelf of first times.
  arrange() {
    const { story } = this, whole = this.swarm.round !== undefined && !this.given;
    if (whole && !this.films.alone) {
      this.films.alone = true; $("main").classList.add("whole"); $("map").hidden = $("shelf").hidden = false;
      $("map").querySelector(".picture").append($("crowd")); $("first").hidden = true; this.films.views = this.films.views.slice(0, 1);
    }
    if (!whole || !story.members.length) return;
    // In a round of fights the crowd stands before the worm, where the map was.
    const fight = isFight(story.members[0]); $("swarm").hidden = $("tally").hidden = fight; $("crowd").hidden = !fight;
  }

  // Counts only lives that are over on the map, so that it tells nothing in advance.
  count() {
    const { swarm, story } = this;
    if (!this.films.alone || $("swarm").hidden) return;
    const done = swarm.lives.filter((l) => swarm.over(l)), now = this.tally(done), before = this.tallied, most = Math.max(20, swarm.lives.length);
    const key = `${swarm.round} ${done.length} ${now} ${swarm.kept.size > 0} ${story.last?.round} ${Boolean(story.test)}`; if (this.counted === key) return; this.counted = key;
    [...$("tally").children].forEach((li, i) => { li.classList.toggle("none", !now[i]); li.children[1].style.width = `${(now[i] / most) * 100}%`; li.children[1].style.setProperty("--before", before ? `${(before[i] / most) * 100}%` : "0"); li.children[2].textContent = now[i] || ""; });
    const ends = Map.groupBy(done, (l) => ENDS[endOf(l)]?.[0] ?? endOf(l)), top = [...ends].sort((a, b) => b[1].length - a[1].length).slice(0, 4);
    $("map-title").textContent = `Round ${swarm.round}: ${several(swarm.lives.length, "life").replace("lifes", "lives")} in world ${swarm.seed}`;
    const words = top.map(([name, list]) => { const colour = ENDS[endOf(list[0])]?.[1] ?? "#ff7a5c"; return make("span", {}, make("i", { style: `background:${colour}` }), `${name} ${list.length}`); });
    const closed = story.last?.round === swarm.round;
    $("map-note").replaceChildren(swarm.kept.size ? (story.test && closed ? "The golden ones were the best. " : closed ? "The golden ones go on into the next round. " : "The golden ones now play in more worlds. ") : "Each light is a new plan. ", ...(words.length ? ["Ended by: ", ...words] : []));
    $("swarm").ariaLabel = `${$("map-title").textContent}. Reached: ${NINE.map((name, i) => `${titleOf(name)[0]} ${now[i]}`).join(", ")}`;
  }

  get over() { return Boolean(this.story.test || this.story.stopped || this.given || this.gone); }

  words() {
    const { start, last, test, members, before, now, stopped } = this.story;
    if (!start) return;
    const done = last?.round >= start.rounds, next = Math.min(start.rounds, Math.max(now ?? 0, (last?.round ?? 0) + 1));
    $("title").textContent = test ? `Trained for ${several(last.round, "round")}` : !last ? "Playing before any training" : done ? (stopped ? "Stopped before the end of the last test" : "The last test, on new worlds") : stopped ? `Stopped after round ${last.round} of ${start.rounds}` : `Round ${next} of ${start.rounds}`;
    document.title = `${$("title").textContent}: Deeproot`;
    this.when();
    const learns = start.learns ?? `The bot's plan is written by hand. ${last?.round > start.fight_rounds ? "It learned how to fight the worm, and now it also tunes the plan." : "What it learns is how to fight the worm, starting from nothing."}`;
    $("learns").textContent = `${[learns].flat().join(" ")}${last ? ` ${this.films.alone ? "The film shows" : "Both films show"} world ${last.film.seed}, chosen before any bot had played it.` : ""}`;
    $("climb").hidden = !members.length || Boolean(this.films.alone);
    if (!members.length) return;
    if (this.films.alone && isFight(members[0])) this.fighters();
    const [one] = members, fight = isFight(one), sum = (of) => members.reduce((n, m) => n + m[of], 0), closed = last?.round === one.round;
    const each = (list) => (fight ? `${average(list.map((m) => m.wins)).toFixed(1)} of ${one.games}` : `${average(list.map(reachedBy)).toFixed(1)} of 9 milestones`);
    const known = before?.length && before[0].stage === one.stage && (!fight || before[0].games === one.games) ? `, after ${each(before)} in the round before` : "";
    $("crowd-title").textContent = `Round ${one.round}: ${start.settings.crowd} versions of the bot ${fight ? `each fight the worm ${several(one.games, "time")}` : `each play ${several(Math.min(...members.map((m) => m.games)), "whole game")}${members.some((m) => m.games !== one.games) ? ", and the best play more" : ""}`}`;
    $("crowd-note").textContent = closed ? `In training they won ${sum("wins").toLocaleString("en")} of ${several(sum("games"), fight ? "fight" : "game")}, on average ${each(members)}${known}. ${last.round >= start.rounds ? `The ${last.kept.length} with a golden leaf shaped the bot` : `The next round builds on the ${last.kept.length} with a golden leaf`}.` : `So far ${members.length} of them have played, and won ${sum("wins").toLocaleString("en")} of ${several(sum("games"), fight ? "fight" : "game")} in training.`;
    $("crowd").ariaLabel = `How many versions stand where: ${columnsOf(one).map((label, i) => [label, members.filter((m) => columnOf(m) === i).length]).filter(([, n]) => n).map(([label, n]) => `${label}: ${n}`).join(", ")}`;
  }

  // The panel beside the film, while the crowd trains only the fight.
  fighters() {
    const { members, last } = this.story, [one] = members, wins = members.reduce((n, m) => n + m.wins, 0);
    $("map-title").textContent = `Round ${one.round}: only the fight, ${several(one.games, "time")} each`; this.counted = "";
    $("map-note").textContent = `${members.length} ways to move won ${wins} of ${members.length * one.games} fights with the worm.${last?.round === one.round ? " The golden ones shape how the bot fights from now on." : ""}`;
  }

  // What the bot wants, in the order in which it wants it. A wish that changed its place glides there.
  plan() {
    const { last } = this.story, box = $("wishes"), wishes = last?.plan;
    $("plan").hidden = !wishes?.length;
    if (!wishes?.length || this.planned === last) return;
    this.planned = last;
    $("plan-title").textContent = last.round ? `The best bot's plan after round ${last.round}` : "The plan before training";
    // The same wish may stand in the list twice.
    const nth = {}, old = new Map([...box.children].map((e) => [e.dataset.key, e])), was = new Map([...old].map(([key, e], place) => [key, { x: e.offsetLeft - box.offsetLeft, y: e.offsetTop - box.offsetTop, place }]));
    box.replaceChildren(...wishes.map((wish) => {
      const key = `${wish} ${(nth[wish] = (nth[wish] ?? 0) + 1)}`;
      return old.get(key) ?? this.#wish(wish, key);
    }));
    if (this.crowd.calm || !was.size) return;
    for (const [place, e] of [...box.children].entries()) {
      const from = was.get(e.dataset.key), x = e.offsetLeft - box.offsetLeft, y = e.offsetTop - box.offsetTop, colour = from?.place === place ? {} : { background: "#5a4d86" };
      if (!from) e.animate([{ opacity: 0, scale: 0.4, background: "#b98a2c" }, { opacity: 1, scale: 1.12, background: "#b98a2c", offset: 0.2 }, { scale: 1, background: "#b98a2c", offset: 0.75 }, {}], 5000);
      else if (from.x !== x || from.y !== y) e.animate([{ translate: `${from.x - x}px ${from.y - y}px`, ...colour }, { translate: "0 0", ...colour, offset: 0.7 }, {}], { duration: 1800, easing: "ease-in-out" });
    }
  }

  // With the game's own picture, if the wish is for a thing that has one.
  #wish(wish, key) {
    const li = make("li", { data: { key } });
    if (ITEMS[wish] || BLOCKS[wish]) { const icon = make("canvas"); drawIcon(icon, wish, this.crowd.tiles); li.append(icon); }
    li.append(wish.replaceAll("_", " "));
    return li;
  }

  // The line at the top right: is anything still happening?
  when(age = this.age ?? 0, gone = this.gone) {
    Object.assign(this, { age, gone });
    $("slow").hidden = !FilmView.soft || this.over;
    const { start, last, test, stopped } = this.story, state = $("state"), minutes = Math.floor((test ?? last)?.seconds / 60), spent = last ? `${minutes ? `${minutes} min ` : ""}${Math.round((test ?? last).seconds % 60)} s of training` : "";
    const says = test ? "Finished" : stopped ? "Stopped" : this.given ? "Recorded" : gone ? "The trainer has stopped. This is the last it told" : age > QUIET ? `No news for ${several(Math.round(age / 60), "minute")}` : start ? "Training now" : "";
    state.textContent = [says, spent].filter(Boolean).join(", "); state.classList.toggle("live", says === "Training now");
  }

  curve() {
    const { rounds, start, test, last } = this.story, box = $("chart");
    if (!rounds.length || !box.clientWidth) return;
    const { games, seeds: [from, to] } = rounds[0].check, most = Math.max(start.rounds, last.round), wide = box.clientWidth, high = box.clientHeight, left = 26, right = 16, top = 34, bottom = 22;
    // A bot that learns the whole way wins late. Until then, how far it gets is what shows that it learns.
    const way = rounds.some((r) => r.plan), full = way ? NINE.length : games, value = (r) => (way ? r.check.mean_milestones : r.check.wins);
    $("curve-title").textContent = way ? "Milestones reached" : "Worlds won";
    $("curve-note").textContent = `After each round the bot plays the same ${games} worlds, ${from} to ${to}. Training never does. ${way ? `Shown is the average. The newest bot won ${last.check.wins} of these worlds.` : "With so few worlds, a few wins more or less are chance."}`;
    $("curve-note").hidden = Boolean(test);
    const x = (n) => left + (n / most) * (wide - left - right), y = (w) => high - bottom - (w / full) * (high - top - bottom);
    const svg = shape("svg", { width: wide, height: high, role: "group", "aria-label": way ? "Milestones reached after each round" : "Worlds won after each round" });
    for (const w of (way ? [0, 3, 6, 9] : [0, games / 2, games])) svg.append(shape("line", { class: "grid", x1: left, x2: wide - right, y1: y(w), y2: y(w) }), shape("text", { class: "tick", x: left - 6, y: y(w) + 4, "text-anchor": "end" }, String(Math.round(w))));
    svg.append(shape("text", { class: "tick", x: left, y: high - 4 }, "Before training"), shape("text", { class: "tick", x: wide - right, y: high - 4, "text-anchor": "end" }, `Round ${most}`));
    svg.append(shape("polyline", { class: "line", points: rounds.map((r) => `${x(r.round)},${y(value(r))}`).join(" ") }));
    const shown = this.films.views[0]?.number, gap = x(1) - x(0);
    for (const r of rounds) {
      const words = `${r.round ? `Round ${r.round}` : "Before training"}: ${r.check.wins} of ${games} worlds won, ${r.check.mean_milestones} milestones on average`;
      svg.append(shape("circle", { class: `dot${r.round ? "" : " zero"}${r.round === shown ? " shown" : ""}`, cx: x(r.round), cy: y(value(r)), r: r.round === shown ? 7 : 5 }));
      if (this.given && !this.given[r.round]) continue;
      const hit = shape("rect", { class: "hit", x: x(r.round) - Math.max(6, gap / 2), y: 0, width: Math.max(12, gap), height: high - bottom, tabindex: 0, role: "button", "aria-label": `${words}. Show its film` }, shape("title", {}, `${words}. Click for its film`));
      const pick = () => { if (this.ending.shown) this.ending.hide(); this.films.pick(r.round); this.curve(); this.button(); };
      hit.addEventListener("click", pick); hit.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
      svg.append(hit);
    }
    const at = x(last.round), end = at > wide - 90, under = y(value(last)) + 28;
    // Below the point after a fall, if no earlier point is in the way there.
    const falls = rounds.length > 1 && value(rounds.at(-2)) > value(last) && under < high - bottom - 6 && !rounds.some((r) => r !== last && x(r.round) > at - 96 && y(value(r)) > under - 24 && y(value(r)) < under + 8);
    // Beside the point, or above the top line if it would sit on it.
    const beside = y(value(last)) - 11, above = beside < top + 20 ? top - 8 : beside;
    svg.append(shape("text", { class: "big", x: end ? at - 2 : at + 4, y: falls ? under : above, "text-anchor": end ? "end" : "start" }, way ? `${value(last).toFixed(1)} of 9` : `${last.check.wins} of ${games}`));
    const focus = [...box.querySelectorAll(".hit")].indexOf(document.activeElement);
    box.replaceChildren(svg);
    if (focus >= 0) box.querySelectorAll(".hit")[focus]?.focus();
    $("newest").hidden = this.films.picked === undefined; $("newest").textContent = this.ending.away ? "Back to the best life" : "Back to the newest round";
    const goOn = this.story.stopped && this.story.further;
    $("test").hidden = !test && !goOn;
    if (goOn) $("test").replaceChildren(make("div", { className: "lesson" }, make("p", { textContent: "To go on from the last finished round:" }), make("code", { textContent: goOn })));
    if (test) {
      const { untrained, by_hand, shipped } = test.others, [a, b] = [test.low, test.high].map((v) => Math.round(v * 100));
      // The three known bots all have a plan written by hand. Beside a bot that learns its plan, that has to be said.
      const known = untrained === undefined ? "" : way ? ` On the same worlds, bots with a plan written by hand won ${untrained} with an untrained fight, ${by_hand} with a fight written by hand, and ${shipped} after training.`
        : ` On the same worlds: ${untrained} before training, ${by_hand} with a fight written by hand, ${shipped} for our bot that trained for longer.`;
      const title = way ? `Last test: ${test.mean_milestones.toFixed(1)} of 9 milestones, ${test.wins} of ${test.games} new worlds won` : `Last test: ${test.wins} of ${test.games} new worlds won`;
      const { games: many, of, can, not, rounds: more } = way ? progress(this.story) : { not: [] };
      const lesson = not.length && make("div", { className: "lesson" }, make("p", {}, make("b", { textContent: "It has learned: " }), can.join(", ") || "nothing that lasts"), make("p", {}, make("b", { textContent: "Not yet: " }), not.join(", ")),
        make("p", { textContent: `Learned means reached in more than half of ${many} ${of} worlds. ${this.given ? "To train one yourself:" : "To train it further, press Ctrl+C in the terminal and run:"}` }), make("code", { textContent: test.further ?? `uv run python -m core.cli train deeproot --rounds ${more}` }));
      $("test").replaceChildren(make("strong", { textContent: title }), ...(lesson ? [lesson] : []), make("p", { textContent: `Over many more worlds it would win ${a} to ${b} in 100.${known}${test.times_tested > 1 ? ` This is test number ${test.times_tested} on these worlds, and picking the best of several flatters.` : ""}` }));
    }
  }

  run() {
    let before = performance.now(), wait = 0, crowdAt = 0, mapAt = 0;
    const tick = (now) => {
      requestAnimationFrame(tick);
      const past = now - before;
      if (this.crowd.busy && now - crowdAt > 48) { this.crowd.advance(Math.min(0.2, (now - (crowdAt || now)) / 1000)); this.crowd.draw(); crowdAt = now; }
      if (!this.crowd.busy) crowdAt = now;
      // The map takes 20 pictures a second at most, and none when nothing moves on it.
      const gone = (now - (mapAt || now)) / 1000;
      if (!mapAt || gone > 0.048) { mapAt = now; if (this.swarm.busy && !$("swarm").hidden && this.films.alone) { const began = performance.now(); this.swarm.advance(Math.min(0.2, gone)); this.swarm.draw(); this.count(); this.cost = (this.cost ?? 0) + (performance.now() - began) * 0.1; } }
      if (past < wait) return;
      before = now;
      const scene = Boolean(this.firsts.scene), spent = scene ? this.firsts.tick(Math.min(2, past / 1000)) : this.ending.shown ? this.ending.tick(Math.min(2, past / 1000), FilmView.soft) : this.films.tick(Math.min(2, past / 1000)); this.firsts.soft = FilmView.soft;
      // At most 30 pictures a second, and never more than its share of the processor.
      this.cost = this.cost === undefined ? spent : this.cost * 0.9 + spent * 0.1;
      wait = Math.max(32, this.cost / (this.over ? FREE : scene ? SCENE : BUDGET)) - 4;
    };
    requestAnimationFrame(tick);
  }
}

async function follow(page) {
  let run = "", next = 0;
  for (;;) {
    try {
      const answer = await fetch(`/news?after=${next}&run=${run}`), news = await answer.json();
      if (!answer.ok) throw new Error(news.error);
      // Another training has begun, or this one goes on from an earlier line.
      if (run && (news.run !== run || news.from !== next)) { location.reload(); return; }
      const at_once = next === 0;
      ({ run, next } = news);
      page.take(news.lines, at_once); page.when(news.age, false);
    } catch (error) { if (!(error instanceof TypeError)) throw error; page.when(page.age, true); }
    await new Promise((done) => setTimeout(done, ASK));
  }
}

async function beginTraining() {
  const given = $("training-data") && JSON.parse($("training-data").textContent);
  const page = new Page(async (n) => {
    if (given) return unpackFilm(given.films[n]);
    const answer = await fetch(`/film/${n}`);
    if (!answer.ok) throw new Error((await answer.json()).error);
    return readFilmBytes(new Uint8Array(await answer.arrayBuffer()));
  });
  window.training = page;
  // One file holds the films of the first and the last round only.
  if (given) { page.given = given.films; page.take(given.lines, true); }
  if (!options.has("still")) page.run();
  document.documentElement.dataset.ready = "yes";
  if (!given) await follow(page);
}
beginTraining().catch((error) => { $("state").textContent = error.message; console.error(error); });
