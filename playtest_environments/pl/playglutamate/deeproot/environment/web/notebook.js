"use strict";
// The notebook beside a life on a strange island. `notebook_page.py` puts it into the page of an attempt, and `island.js`
// has it beside a game that somebody plays.
// It is worked out anew for every step from the notes up to there, so it is right after any jump.

let TOLD = $("notebook-data") && JSON.parse($("notebook-data").textContent);
const PICK_NAMES = ["bare hands", "wooden pick", "stone pick", "iron pick"];
const plain = (name) => name.replaceAll("_", " ");
const listed = (parts, last = "and") => (parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} ${last} ${parts.at(-1)}`);
const amounts = (use) => listed(Object.entries(use).map(([name, n]) => `${n} ${plain(name)}`));
const article = (name) => ({ plank: "planks", torch: "torches", cooked_meat: "cooked meat", iron_boots: "iron boots" })[name] ?? `${/^[aeio]/.test(name) ? "an" : "a"} ${plain(name)}`;

// What follows from the notes up to a step.
function knowledge(notes) {
  const items = {}, picks = {}, foods = {};
  for (const [item, could] of Object.entries(TOLD.ranges)) items[item] = { made: null, tries: 0, parts: Object.fromEntries(Object.entries(could).map(([name, [low, high]]) => [name, { low, high, is: "open" }])) };
  for (const [block, [low, high]] of Object.entries(TOLD.tiers)) picks[block] = { low, high };
  let lost = 0, spoiled = 0, dusk = null;
  for (const n of notes) {
    if (n.craft) {
      const item = items[n.craft], { parts } = item;
      item.tries++;
      if (n.lost) { spoiled++; for (const k of Object.values(n.use)) lost += k; }
      for (const [name, k] of Object.entries(n.use)) {
        const part = parts[name];
        if (!part) continue;
        if (n.no?.includes(name)) { part.is = "no"; continue; }
        part.is = "yes";
        if (n.little?.includes(name)) part.low = Math.max(part.low, k + 1); else part.high = Math.min(part.high, k);
      }
      // Nothing is missing, so nothing else belongs in.
      if (!n.missing) for (const [name, part] of Object.entries(parts)) if (!(name in n.use)) part.is = "no";
      if (!n.lost) item.made ??= n;
    }
    if (n.weak) picks[n.weak].low = Math.max(picks[n.weak].low, n.tier + 1);
    if (n.cut) picks[n.cut].high = Math.min(picks[n.cut].high, n.tier);
    if (n.ate && !(foods[n.ate]?.exact)) foods[n.ate] = { fed: Math.max(n.fed, foods[n.ate]?.fed ?? 0), exact: !n.full, ill: n.ill };
    if (n.dusk) dusk = n.dusk;
  }
  return { items, picks, foods, lost, spoiled, dusk };
}

// Once it was made, the most that it can take is what went in.
const span = ({ low, high }, made) => (low === high ? `${low}` : made ? `≤ ${high}` : `${low}–${high}`);

// The news of one note, in words.
function news(n, before) {
  if (n.craft && !n.lost) return before.items[n.craft].made ? null : ["good", `So THAT makes ${article(n.craft)}: ${amounts(n.use)}.`];
  if (n.craft) {
    const why = [n.no.length && `No ${listed(n.no.map(plain), "or")} in ${article(n.craft)}.`, n.little.length && `More ${listed(n.little.map(plain))}.`, n.missing && "Something is missing."].filter(Boolean);
    return ["bad", `Spoiled, and ${amounts(n.use)} gone. ${why.join(" ")}`];
  }
  if (n.weak) return ["bad", `The ${PICK_NAMES[n.tier]} is too weak for ${plain(n.weak)}.`];
  if (n.cut) return before.picks[n.cut].high > n.tier ? ["good", `A ${PICK_NAMES[n.tier]} cuts ${plain(n.cut)}.`] : null;
  if (n.ate) return n.ill ? ["bad", `${plain(n.ate)} makes ill here!`] : before.foods[n.ate] ? null : ["good", `${plain(n.ate)} is good to eat.`];
  return n.dusk ? ["good", `Dusk comes at ${n.dusk} of the day here.`] : null;
}

const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(Boolean)); return e; };

// The lists: what goes into everything, which pick cuts what, and what can be eaten.
class Book {
  constructor(tiles) {
    this.tiles = tiles;
    this.sum = el("p", { className: "sum" }); this.rows = el("ul", { className: "recipes" }); this.others = el("ul", { className: "others" });
  }

  icon(name) { const canvas = el("canvas"); drawIcon(canvas, name, this.tiles); return canvas; }

  chip(part, p, made) {
    return el("span", { className: `${p.is}${p.low === p.high && p.is === "yes" ? " exact" : ""}`, title: { yes: `${plain(part)} goes in, ${p.low === p.high ? p.low : `${p.low} to ${p.high}`} of it`, no: `No ${plain(part)} goes in`, open: `${plain(part)} could go in` }[p.is] }, this.icon(part), p.is === "no" ? "" : p.is === "yes" ? span(p, made) : "?");
  }

  // `k` is the knowledge. `now` is the note that was just made, if any. `truth` has the true rules once they may be shown.
  // `press(name)` gives what a click on a thing does and says, or null.
  fill(k, { now = null, truth = null, press }) {
    const found = Object.values(k.items).filter((item) => item.made).length;
    this.sum.textContent = `${found} of ${Object.keys(k.items).length} things made. ${k.spoiled} ${k.spoiled === 1 ? "try" : "tries"} spoiled, and ${k.lost} pieces lost.`;
    this.rows.replaceChildren(...Object.entries(k.items).map(([name, item]) => {
      const parts = Object.entries(item.parts).sort(([, a], [, b]) => (a.is === "no") - (b.is === "no")), [run, title] = press(name) ?? [];
      const button = el("button", { type: "button", disabled: !run, title: title ?? "" }, this.icon(name), el("b", { textContent: plain(name) }));
      if (run) button.addEventListener("click", run);
      return el("li", { className: `${item.made ? "made" : item.tries ? "tried" : "unknown"}${now?.craft === name ? " now" : ""}` }, button, el("div", {}, ...parts.map(([part, p]) => this.chip(part, p, item.made))), truth && this.compare(item, truth.recipes[name]));
    }));
    const line = (icon, name, fresh, text, really) => el("li", { className: fresh ? "now" : "" }, this.icon(icon), el("b", { textContent: name }), el("span", { textContent: text }), truth && el("em", { textContent: `Truth: ${really}` }));
    this.others.replaceChildren(
      ...Object.entries(k.picks).map(([block, p]) => line(block === "gall" ? "blight" : block, plain(block), [now?.weak, now?.cut].includes(block), p.low === p.high ? `needs ${p.low === 3 ? "an" : "a"} ${PICK_NAMES[p.low]}` : `${PICK_NAMES[p.low]} or ${PICK_NAMES[p.high]}?`, PICK_NAMES[truth?.tiers[block]])),
      ...TOLD.foods.map((name) => { const f = k.foods[name]; return line(name, plain(name), now?.ate === name, !f ? "?" : f.ill ? "makes ill" : `feeds ${f.exact ? "" : "at least "}${f.fed}`, truth?.food[name] || "makes ill"); }),
    );
  }

  // What was put in, beside what it really takes.
  compare(item, need) {
    const words = `Truth: ${amounts(need)}. `;
    if (!item.made) return el("em", { className: "never", textContent: words + (item.tries ? "Never made." : "Never tried.") });
    const over = Object.entries(item.made.use).reduce((sum, [name, n]) => sum + n - need[name], 0);
    return el("em", { className: over ? "over" : "right", textContent: words + (over ? `${over} more than needed went in.` : "Just that went in.") });
  }
}

class Notebook {
  constructor(player) {
    this.player = player;
    const { notes } = TOLD;
    // Notes that say something new, and what they say.
    this.told = notes.map((n, i) => { const words = news(n, knowledge(notes.slice(0, i))); return words && { n, kind: words[0], text: words[1][0].toUpperCase() + words[1].slice(1) }; }).filter(Boolean);
    // The short cut slows down where something is found out.
    player.film.grabs = [...player.film.grabs, ...this.told.map(({ n }) => n.step)];
    player.direct();
    this.said = el("p", { id: "found-out", ariaLive: "polite" });
    this.book = new Book(player.renderer.tiles);
    this.truth = el("button", { type: "button", textContent: "Show the true rules" });
    this.truth.addEventListener("click", () => { this.open = !this.shows; this.show(this.step, true); });
    const book = el("section", { id: "notebook", ariaLabel: "What can be known by now" }, el("h2", {}, "What is known by now", this.truth), this.book.sum, this.book.rows, this.book.others, el("p", { className: "fine", textContent: "Worked out from the tries and from what the game said. What the bot thought is not recorded." }));
    const side = $("beside"), list = side.querySelector("ol");
    side.insertBefore(book, list);
    // A film of an open island was never graded. How it ends is kept back until the film gets there.
    if (attempt.open) {
      this.result = side.querySelector("header p"); this.result.className = "";
      this.result.textContent = "Here the book is wrong, and nobody told the bot. It has to find out what everything takes, and then win the game.";
      this.facts = $("facts").textContent;
      $("facts").textContent = `Seed ${player.film.json.seed}. ${player.film.json.by}`;
    }
    if (!list.children.length) list.remove();
    document.body.append(this.said); document.body.classList.add("notes");
    this.step = -1;
    const follow = () => { const f = Math.floor(player.timeline.frame(player.second)); if (f !== this.step) this.show(f); requestAnimationFrame(follow); };
    follow();
  }

  // The first note about something, to jump to it.
  jump(step) { const { player } = this; player.play(false); $("opening").hidden = true; player.seek(player.timeline.second(Math.min(step, player.film.count - 1)), 0.5); player.stir(); }

  show(step, again = false) {
    const upTo = TOLD.notes.filter((n) => n.step <= step), end = step >= this.player.film.count - 1;
    this.step = step;
    const latest = this.told.findLast(({ n }) => n.step <= step), fresh = latest && step - latest.n.step < 45;
    this.said.className = fresh ? `on ${latest.kind}` : "";
    if (fresh && this.said.textContent !== latest.text) this.said.textContent = latest.text;
    this.shows = this.open ?? end;
    if (this.result && this.shows) {
      this.result.textContent = attempt.summary; this.result.className = attempt.passed ? "passed" : "failed";
      $("facts").textContent = this.facts; this.result = null;
    }
    const state = `${upTo.length} ${this.shows} ${fresh && latest.n.step}`;
    if (state === this.state && !again) return;
    this.state = state;
    this.truth.textContent = this.shows ? "Hide the true rules" : "Show the true rules";
    const k = knowledge(upTo);
    this.book.fill(k, { now: fresh ? latest.n : null, truth: this.shows ? TOLD.truth : null, press: (name) => {
      const first = k.items[name].made ?? upTo.find((n) => n.craft === name);
      return first && [() => this.jump(first.step), "Go to where it was found out"];
    } });
    const at = this.book.rows.querySelector(".now") ?? this.book.others.querySelector(".now");
    if (at) { const book = $("notebook"); book.scrollTo({ top: at.offsetTop - book.clientHeight / 2 }); }
  }
}

// The film is unpacked first, and `attempt.js` puts its own column there.
if (TOLD) (function wait() {
  if (window.deeproot && $("beside")) { window.notebook = new Notebook(window.deeproot); document.documentElement.dataset.notebook = "yes"; } else if (!document.documentElement.dataset.ready || !$("beside")) requestAnimationFrame(wait);
})();
