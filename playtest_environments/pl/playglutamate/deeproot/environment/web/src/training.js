"use strict";
// Follows a training while it runs. All numbers come from the trainer's lines; only sums and averages are worked out here. What a bot wins in training, on fixed worlds and in the last test stay three things.
// Text from the data only ever reaches the page through textContent.

const ASK = 1000, QUIET = 300; // milliseconds between two questions; seconds without news before the page says so
const BUDGET = 0.2, FREE = 2; // how many processor cores drawing the films may take, during the training and after it
const several = (n, word) => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;

// What the lines say, put in order. `reference_bot/TRAINING.md` describes them.
class Story {
  constructor() { this.start = null; this.rounds = []; this.members = []; this.test = null; this.stopped = false; }
  take(line) {
    if (line.kind === "start") Object.assign(this, new Story(), { start: line });
    if (line.kind === "member") { if (this.members[0]?.round !== line.round) { this.before = this.members; this.members = []; } this.members.push(line); }
    if (line.kind === "round") { this.rounds.push(line); this.test = null; }
    if (line.kind === "test") this.test = line;
    this.stopped = line.kind === "stop";
  }
  get last() { return this.rounds.at(-1); }
  // The round that is being played, or the last one if none is.
  get now() { return this.members[0]?.round > (this.last?.round ?? -1) ? this.members[0].round : this.last?.round; }
}

// The first trainer told of all members at once, inside the line of their round.
function inPieces(line, keep) {
  if (line.kind === "start") return [{ rounds: line.fight_rounds, ...line }];
  if (line.kind !== "round" || !line.members) return [line];
  const { round, stage, members, seeds } = line, best = members.map((_, i) => i).sort((a, b) => members[b].score - members[a].score);
  return [...members.map((m, i) => ({ kind: "member", round, stage, member: i, games: seeds.length, wins: m.wins, reached: [m.milestones * seeds.length] })), { ...line, kept: best.slice(0, keep) }];
}

const isFight = (member) => member.stage === "fight";
// In which column a member stands, and what the columns mean.
const reachedBy = (member) => Object.values(member.reached).reduce((a, b) => a + b, 0) / member.games;
const columnsOf = (member) => (isFight(member) ? Array.from({ length: member.games + 1 }, (_, n) => several(n, "win")) : ["None", ...NINE.map((name) => titleOf(name)[0])]);
const columnOf = (member) => (isFight(member) ? member.wins : Math.round(reachedBy(member)));
const average = (list) => list.reduce((a, b) => a + b, 0) / list.length;

class Films {
  constructor(get, changed) {
    this.get = get; this.changed = changed; this.films = new Map(); this.playing = true; this.second = 0; this.turn = 0; this.views = [];
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches && !options.has("motion");
    if (this.calm) this.playing = false;
  }

  // `rounds`: every round with a film. The newest one waits until the films on the screen have ended.
  offer(rounds) {
    this.rounds = rounds;
    const soon = !this.views.length || (this.views.length === 1 && rounds.length > 1);
    if (soon) this.show();
  }

  get next() { return this.picked ?? this.rounds?.at(-1)?.round; }

  pick(round) { this.picked = round; this.show(); }

  async show() {
    if (this.loading) return;
    const next = this.next, first = this.rounds[0].round;
    this.loading = true;
    try {
      const wanted = [...new Set([next, first])], films = [];
      for (const n of wanted) { if (!this.films.has(n)) this.films.set(n, await this.get(n)); films.push(this.films.get(n)); }
      for (const n of this.films.keys()) if (!wanted.includes(n)) this.films.delete(n);
      this.#stage(wanted, films);
    } catch (error) { console.error(error); this.trouble = next; if ($("film-wait")) $("film-wait").textContent = `The film of round ${next} cannot be shown: ${error.message}`; } finally { this.loading = false; }
    if (this.next !== next && this.picked !== undefined) this.show();
  }

  #stage(numbers, films) {
    const events = films.flatMap((f) => [...f.events, ...(f.json.result?.status === "lost" ? [{ kind: "kill", name: "", frame: f.count - 1 }] : [])]);
    this.clock = new Timeline({ count: Math.max(...films.map((f) => f.count)), events, bloomFrame: Math.min(...films.map((f) => f.bloomFrame)), fight: [Infinity, Infinity] }, true);
    const before = this.views;
    this.views = numbers.map((n, i) => {
      const old = before.find((v) => v.number === n && v.film === films[i]);
      if (!old) return this.#view(n, films[i]);
      old.player.clock = this.clock; old.player.direct();
      return old;
    });
    for (const v of before) if (!this.views.includes(v)) v.player.renderer.gl.getExtension("WEBGL_lose_context")?.loseContext();
    // The newest run in the large place, and the one before training beside it.
    this.views.forEach((v, i) => { const place = $(i ? "first" : "now"); place.replaceChildren(...v.nodes); place.dataset.bot = v.number === this.rounds[0].round ? "zero" : "trained"; place.hidden = false; });
    if (numbers.length === 1) $("first").hidden = true;
    this.seek(this.calm ? this.clock.length : 0);
    this.changed();
  }

  #view(number, film) {
    const name = number === this.rounds[0].round ? "Before training" : `After round ${number}`, canvas = make("canvas", { role: "img", ariaLabel: `The bot's run: ${name.toLowerCase()}` });
    const pips = make("ol", { className: "pips", ariaLabel: "Milestones" }, ...NINE.map((m) => make("li", { title: titleOf(m)[0] }))), end = make("p", { className: "end", hidden: true }), now = make("small");
    const nodes = [make("div", { className: "picture" }, canvas, pips, end), make("h2", {}, name, now)];
    const { status, steps } = film.json.result;
    end.append(make("strong", { textContent: status === "won" ? "The tree blooms" : status === "lost" ? "The keeper falls" : "The run stops here" }), `${film.reached} of 9 milestones in ${steps.toLocaleString("en")} steps`);
    const player = new Runner(film, { canvas, clock: this.clock }), { gl } = player.renderer, card = gl.getExtension("WEBGL_debug_renderer_info");
    this.soft ??= options.has("soft") || /swiftshader|llvmpipe|softpipe|software|basic render/i.test(card ? gl.getParameter(card.UNMASKED_RENDERER_WEBGL) : "");
    player.renderer.setQuality(this.soft ? { scale: 0.6, shadow: 512, shadowEvery: 6 } : { scale: 1, shadow: 1024, shadowEvery: 2 });
    return { number, film, player, nodes, pips, end, now };
  }

  seek(second) {
    this.second = clamp(second, 0, this.clock.length);
    for (const { player } of this.views) { player.seek(this.second, 0.3); player.draw(); }
    this.words();
  }

  words() {
    const frame = Math.floor(this.clock.frame(this.second));
    for (const { film, pips, end, now } of this.views) {
      const reached = film.milestones.filter((m) => m.frame <= frame), last = reached.at(-1);
      [...pips.children].forEach((li, i) => li.classList.toggle("on", i < reached.length));
      const text = last ? `${titleOf(last.name)[0]}, ${reached.length} of 9` : "";
      if (now.textContent !== text) now.textContent = text;
      end.hidden = frame < film.count - 1;
    }
  }

  // One picture is drawn at a time. The newest run gets two of three.
  tick(dt) {
    if (!this.views.length || !this.playing || this.loading) return 0;
    this.second += dt;
    if (this.second >= this.clock.length) {
      if (this.views[0].number !== this.next && this.trouble !== this.next) { this.show(); return 0; }
      this.seek(0);
    }
    const began = performance.now(), view = this.views[this.views.length > 1 && this.turn++ % 3 === 2 ? 1 : 0];
    for (const { player } of this.views) { player.second = this.second; player.advance(dt); }
    view.since = Math.min(0.5, (view.since ?? 0) + dt); view.player.draw(view.since * (this.views.length > 1 ? 1.5 : 1)); view.since = 0;
    // Without a graphics card the drawing itself is the cost, and only waiting for it tells how much.
    if (this.soft) { const { gl } = view.player.renderer; gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); }
    this.words();
    return (performance.now() - began) * (this.soft ? navigator.hardwareConcurrency || 4 : 1);
  }
}

class Page {
  constructor(get) {
    this.story = new Story(); this.crowd = new Crowd($("crowd"), matchMedia("(prefers-reduced-motion: reduce)").matches && !options.has("motion"));
    this.films = new Films(get, () => this.curve());
    drawLogo($("logo"));
    $("play").addEventListener("click", () => { this.films.playing = !this.films.playing; if (this.films.playing && this.films.clock && this.films.second >= this.films.clock.length) this.films.seek(0); this.button(); });
    $("newest").addEventListener("click", () => { this.films.picked = undefined; this.films.show(); this.curve(); });
    new ResizeObserver(() => this.curve()).observe($("chart"));
    this.button();
  }

  button() { $("play").textContent = this.films.playing ? "Pause films" : "Play films"; }

  // `at_once`: the page was opened in the middle, so what is long past does not run in again.
  take(lines, at_once = false) {
    if (!lines.length) return;
    const { story, crowd } = this;
    const { keep } = (lines.find((l) => l.kind === "start") ?? story.start).settings;
    for (const line of lines.flatMap((l) => inPieces(l, keep))) {
      story.take(line);
      if (line.kind === "member") {
        if (crowd.round !== line.round) { crowd.begin(line.stage, columnsOf(line)); crowd.round = line.round; }
        crowd.add(line.member, columnOf(line), at_once);
      }
      if (line.kind === "round" && line.kept?.length) crowd.keep(line.kept, at_once);
    }
    if (story.rounds.length) this.films.offer(story.rounds);
    this.words(); this.curve(); crowd.draw();
  }

  get over() { return Boolean(this.story.test || this.story.stopped || this.given || this.gone); }

  words() {
    const { start, last, test, members, before, now, stopped } = this.story;
    if (!start) return;
    const done = last?.round >= start.rounds, next = Math.min(start.rounds, Math.max(now ?? 0, (last?.round ?? 0) + 1));
    $("title").textContent = test ? `Trained for ${several(last.round, "round")}` : !last ? "Playing before any training" : done ? "The last test, on new worlds" : stopped ? `Stopped after round ${last.round} of ${start.rounds}` : `Round ${next} of ${start.rounds}`;
    document.title = `${$("title").textContent}: Deeproot`;
    this.when();
    $("learns").textContent = `The bot's plan is written by hand. ${last?.round > start.fight_rounds ? "It learned how to fight the worm, and now it also tunes the plan." : "What it learns is how to fight the worm, starting from nothing."}${last ? ` Both films show world ${last.film.seed}, chosen before any bot had played it.` : ""}`;
    $("climb").hidden = !members.length;
    if (!members.length) return;
    const [one] = members, fight = isFight(one), sum = (of) => members.reduce((n, m) => n + m[of], 0), closed = last?.round === one.round;
    const each = (list) => (fight ? `${average(list.map((m) => m.wins)).toFixed(1)} of ${one.games}` : `${average(list.map(reachedBy)).toFixed(1)} of 9 milestones`);
    const known = before?.length && before[0].stage === one.stage && before[0].games === one.games ? `, after ${each(before)} in the round before` : "";
    $("crowd-title").textContent = `Round ${one.round}: ${start.settings.crowd} versions of the bot ${fight ? `each fight the worm ${several(one.games, "time")}` : `each play ${several(one.games, "whole game")}`}`;
    $("crowd-note").textContent = closed ? `In training they won ${sum("wins").toLocaleString("en")} of ${several(sum("games"), fight ? "fight" : "game")}, on average ${each(members)}${known}. ${last.round >= start.rounds ? `The ${last.kept.length} with a golden leaf shaped the bot` : `The next round builds on the ${last.kept.length} with a golden leaf`}.` : `So far ${members.length} of them have played, and won ${sum("wins").toLocaleString("en")} of ${several(sum("games"), fight ? "fight" : "game")} in training.`;
    $("crowd").ariaLabel = `How many versions stand where: ${columnsOf(one).map((label, i) => [label, members.filter((m) => columnOf(m) === i).length]).filter(([, n]) => n).map(([label, n]) => `${label}: ${n}`).join(", ")}`;
  }

  // The line at the top right: is anything still happening?
  when(age = this.age ?? 0, gone = this.gone) {
    Object.assign(this, { age, gone });
    $("slow").hidden = !this.films.soft || this.over;
    const { start, last, test, stopped } = this.story, state = $("state"), minutes = Math.floor((test ?? last)?.seconds / 60), spent = last ? `${minutes ? `${minutes} min ` : ""}${Math.round((test ?? last).seconds % 60)} s of training` : "";
    const says = test ? "Finished" : stopped ? "The same command goes on from here" : this.given ? "Recorded" : gone ? "The trainer has stopped. This is the last it told" : age > QUIET ? `No news for ${several(Math.round(age / 60), "minute")}` : start ? "Training now" : "";
    state.textContent = [says, spent].filter(Boolean).join(", "); state.classList.toggle("live", says === "Training now");
  }

  curve() {
    const { rounds, start, test, last } = this.story, box = $("chart");
    if (!rounds.length || !box.clientWidth) return;
    const { games, seeds: [from, to] } = rounds[0].check, most = Math.max(start.rounds, last.round), wide = box.clientWidth, high = box.clientHeight, left = 26, right = 16, top = 24, bottom = 22;
    $("curve-note").textContent = `After each round the bot plays the same ${games} worlds, ${from} to ${to}. Training never does. With so few worlds, a few wins more or less are chance.`;
    $("curve-note").hidden = Boolean(test);
    const x = (n) => left + (n / most) * (wide - left - right), y = (w) => high - bottom - (w / games) * (high - top - bottom);
    const svg = shape("svg", { width: wide, height: high, role: "group", "aria-label": "Worlds won after each round" });
    for (const w of [0, games / 2, games]) svg.append(shape("line", { class: "grid", x1: left, x2: wide - right, y1: y(w), y2: y(w) }), shape("text", { class: "tick", x: left - 6, y: y(w) + 4, "text-anchor": "end" }, String(Math.round(w))));
    svg.append(shape("text", { class: "tick", x: left, y: high - 4 }, "Before training"), shape("text", { class: "tick", x: wide - right, y: high - 4, "text-anchor": "end" }, `Round ${most}`));
    svg.append(shape("polyline", { class: "line", points: rounds.map((r) => `${x(r.round)},${y(r.check.wins)}`).join(" ") }));
    const shown = this.films.views[0]?.number, gap = x(1) - x(0);
    for (const r of rounds) {
      const words = `${r.round ? `Round ${r.round}` : "Before training"}: ${r.check.wins} of ${games} worlds won, ${r.check.mean_milestones} milestones on average`;
      svg.append(shape("circle", { class: `dot${r.round ? "" : " zero"}${r.round === shown ? " shown" : ""}`, cx: x(r.round), cy: y(r.check.wins), r: r.round === shown ? 7 : 5 }));
      if (this.given && !this.given[r.round]) continue;
      const hit = shape("rect", { class: "hit", x: x(r.round) - Math.max(6, gap / 2), y: 0, width: Math.max(12, gap), height: high - bottom, tabindex: 0, role: "button", "aria-label": `${words}. Show its film` }, shape("title", {}, `${words}. Click for its film`));
      const pick = () => { this.films.pick(r.round); this.curve(); };
      hit.addEventListener("click", pick); hit.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
      svg.append(hit);
    }
    const at = x(last.round), end = at > wide - 90, falls = rounds.length > 1 && rounds.at(-2).check.wins > last.check.wins && y(last.check.wins) < high - bottom - 34;
    svg.append(shape("text", { class: "big", x: end ? at - 2 : at + 4, y: falls ? y(last.check.wins) + 28 : Math.max(18, y(last.check.wins) - 11), "text-anchor": end ? "end" : "start" }, `${last.check.wins} of ${games}`));
    const focus = [...box.querySelectorAll(".hit")].indexOf(document.activeElement);
    box.replaceChildren(svg);
    if (focus >= 0) box.querySelectorAll(".hit")[focus]?.focus();
    $("newest").hidden = this.films.picked === undefined;
    $("test").hidden = !test;
    if (test) {
      const { untrained, by_hand, shipped } = test.others, [a, b] = [test.low, test.high].map((v) => Math.round(v * 100));
      const known = untrained === undefined ? "" : ` On the same worlds: ${untrained} before training, ${by_hand} with a fight written by hand, ${shipped} for our bot that trained for longer.`;
      $("test").replaceChildren(make("strong", { textContent: `Last test: ${test.wins} of ${test.games} new worlds won` }), make("p", { textContent: `Over many more worlds: ${a} to ${b} in 100.${known}${test.times_tested > 1 ? ` This is test number ${test.times_tested} on these worlds, and picking the best of several flatters.` : ""}` }));
    }
  }

  run() {
    let before = performance.now(), wait = 0, crowdAt = 0;
    const tick = (now) => {
      requestAnimationFrame(tick);
      const past = now - before;
      if (this.crowd.busy && now - crowdAt > 48) { this.crowd.advance(Math.min(0.2, (now - (crowdAt || now)) / 1000)); this.crowd.draw(); crowdAt = now; }
      if (!this.crowd.busy) crowdAt = now;
      if (past < wait) return;
      before = now;
      const spent = this.films.tick(Math.min(1, past / 1000));
      // At most 30 pictures a second, and never more than its share of the processor.
      this.cost = this.cost === undefined ? spent : this.cost * 0.9 + spent * 0.1;
      wait = Math.max(32, this.cost / (this.over ? FREE : BUDGET)) - 4;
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
