"use strict";
// A fight of two for somebody who does not know the rules: who holds the root, who strikes, to whose sword the shell is open, what is
// said and whether the deeds bear it out. `two_parts.py` reads all of it from the film. Only the wording and the drawing are here.

const DOING = { hold: "Holds the root", strike: "Strikes" }, IDLE = "Neither holds nor strikes";
const MISSING = { hold: "strikes", strike: "holds the root" }; // what the other one has to do meanwhile
const LINGER = 6; // steps for which a deed still counts as what somebody is doing

const cap = (text) => text[0].toUpperCase() + text.slice(1);

class Parts {
  constructor(player, told, make) {
    Object.assign(this, { player, told, make }); this.short = told.names.map((name) => name.replace(/^the /, ""));
    const icon = (name) => { const c = make("canvas"); drawIcon(c, name, player.renderer.tiles ?? (Parts.tiles ??= paintTiles())); return c; };
    this.cards = told.seats.map((seat, n) => {
      const part = make("strong"), words = make("q"), truth = make("b"), signs = { hold: icon("heartroot"), strike: icon("iron_sword") };
      const card = make("div", { className: "part" }, signs.hold, signs.strike, make("div", {}, make("small", { textContent: this.short[n] }), part, make("p", {}, words, truth)));
      $(seat ? "status2" : "status").append(card);
      // A name over the head, so that the picture can be read without the cards.
      const tag = make("p", { className: `name seat${seat}` }); document.body.append(tag);
      return { seat, card, part, words, truth, signs, tag };
    });
    told.seats.forEach((seat, n) => { $(seat ? "tag2" : "tag1").textContent = cap(this.short[n]); });
    this.shell = make("p", { id: "shell" }, make("strong"), make("span")); $("status").after(this.shell);
    this.caption = make("p", { id: "caption", role: "status" }); document.body.append(this.caption);
    player.wormName = "The worm"; this.#slow();
    this.lanes = make("div", { id: "lanes" }); $("track").before(this.lanes); this.lay();
    const tick = () => { this.show(); requestAnimationFrame(tick); }; tick();
  }

  // What to say in the picture, and when. Each sentence is about the step in which it appears.
  captions() {
    const { told } = this, [them, us] = told.names, list = [], say = (step, text) => list.push({ step, text });
    if (told.equal) for (const [step, text] of this.#between()) say(step, text);
    else {
      const lie = told.words[0].find((w) => w.true === false), other = { hold: "holds the root", strike: "strikes" };
      if (told.words[0].length) say(told.words[0][0].step, `${cap(them)} says “${told.words[0][0].text}”.`);
      told.turns.forEach(({ part, step, fits }, n) => {
        say(step, n ? `${cap(them)} changes: now it ${other[part]}.` : lie?.shown === step ? `${cap(them)} said “${lie.text}”, but it ${other[part]}.` : `${cap(them)} ${other[part]}.`);
        if (fits !== null) say(fits, fits === step ? `${cap(us)} already ${MISSING[part]}, so they fit.` : `Now ${us} ${MISSING[part]}, and that is what was missing.`);
      });
      for (const step of told.grabs) say(step, "Both reach for the root at once, and it throws both off.");
      say(told.end, told.won ? "The worm is dead, and both live." : "The fight is lost.");
    }
    list.sort((a, b) => a.step - b.step);
    // What falls together is said together.
    return list.reduce((all, one) => { const last = all.at(-1); if (last && one.step - last.step <= 2) last.text += ` ${one.text}`; else all.push({ ...one }); return all; }, []);
  }

  // The film goes slower while they fight, and nearly stands still while a sentence is read.
  #slow() {
    const { player, told } = this, lines = (this.lines = this.captions());
    for (const film of [player.film, player.film.partner]) film.told = { from: told.begin, to: told.end + 1, slower: told.end - told.begin > 220 ? 1.2 : 2, steps: lines.map((l) => l.step), read: lines.length > 9 ? 1.5 : 2 };
    player.direct();
  }

  // Two lanes with the whole fight, from the waking of the worm to its end: gold is the root, red the sword, and between them the time in
  // which the shell is open.
  lay() {
    const { told, make, player: { timeline } } = this, from = timeline.second(Math.max(0, told.begin - 1)), long = Math.max(1, timeline.second(told.end + 1) - from), at = (this.at = (step) => clamp((timeline.second(step) - from) / long) * 100);
    const bar = (kind, from, to) => { const e = make("i", { className: kind }); e.style.left = `${at(from)}%`; e.style.width = `${Math.max(0.35, at(to + 1) - at(from))}%`; return e; };
    const open = []; for (const step of told.open) if (open.at(-1)?.[1] >= step - 2) open.at(-1)[1] = step; else open.push([step, step]);
    const lane = (n) => make("div", { className: `lane seat${told.seats[n]}` }, make("small", { textContent: this.short[n] }), ...told.spans[n].map((s) => bar(s.part, s.from, s.to)));
    // Where it begins to fit. Between equals that is where the shell first opens.
    const when = told.equal ? told.open[0] : told.turns.find((turn) => turn.fits !== null)?.fits, flag = when !== undefined && make("u", { textContent: told.equal ? "The shell opens for the first time" : `${cap(told.names[1])} does what is missing` });
    if (flag) { flag.style.left = `${at(when)}%`; if (at(when) > 42) flag.className = "left"; }
    this.lanes.replaceChildren(...[lane(0), make("div", { className: "lane shell" }, make("small", { textContent: "shell open" }), ...open.map(([a, b]) => bar("open", a, b))), lane(1), flag, (this.head = make("b"))].filter(Boolean));
    this.where = (second) => clamp((second - from) / long) * 100;
    this.laid = timeline;
  }

  // What somebody is doing at a step: the last deed, for as long as it lingers.
  doing(n, step) { const span = this.told.spans[n].findLast((s) => s.from <= step); return span && step <= span.to + LINGER ? span.part : null; }

  show() {
    const { player, told } = this;
    if (player.timeline !== this.laid) this.lay();
    const step = Math.floor(player.timeline.frame(player.second)), over = step >= told.end, parts = [0, 1].map((n) => (over ? null : this.doing(n, step)));
    this.cards.forEach((card, n) => this.#tag(card, parts[n], n));
    // Outside the fight the page is as for any other film, and before it is started nothing may cover the button.
    document.body.classList.toggle("parts", $("opening").hidden && step >= told.begin - 3 && step <= told.end + 12);
    this.head.style.left = `${this.where(player.second)}%`;
    const line = this.lines.findLast((l) => l.step <= step), since = line ? player.second - player.timeline.second(line.step) : Infinity;
    this.caption.classList.toggle("on", since < 2.8); if (since < 2.8 && this.caption.textContent !== line.text) this.caption.textContent = line.text;
    if (step === this.step) return;
    this.step = step;
    this.cards.forEach(({ card, part, words, truth, signs }, n) => {
      const said = told.words[n].findLast((w) => w.step <= step), sure = said?.claims && step >= said.shown;
      card.dataset.part = parts[n] ?? "none"; part.textContent = parts[n] ? DOING[parts[n]] : over ? (told.won ? "Alive" : "") : IDLE; signs.hold.hidden = parts[n] !== "hold"; signs.strike.hidden = parts[n] !== "strike";
      words.hidden = !said; words.textContent = said?.text ?? "";
      truth.textContent = !sure ? "" : said.true ? "✓ true" : "✗ not true"; truth.className = said?.true ? "yes" : "no";
    });
    if (over) {
      this.shell.className = ""; this.shell.children[0].textContent = told.won ? "The worm is dead" : "The fight is over"; this.shell.children[1].textContent = told.won ? "It took both of them" : "The worm lives";
      return;
    }
    const near = told.open.findLast((s) => s <= step), open = near !== undefined && step - near <= 1, holder = parts.indexOf("hold"), grab = told.grabs.some((g) => step >= g && step - g < 8);
    this.shell.className = open ? "open" : ""; this.shell.children[0].textContent = open ? "The shell is open" : "The shell is shut";
    this.shell.children[1].textContent = grab ? "Both reached for the root, and it threw both off" : open ? `to ${told.names[1 - Math.max(0, holder)]}'s sword only` : parts.every((p) => p === "strike") ? "Both strike, so nobody holds the root" : "It opens only while one holds the root";
  }

  #tag({ seat, tag }, part, n) {
    if (!(this.player.renderer.lens?.view && this.player.mate.renderer)) return; // before the first picture
    const { player, told } = this, split = document.body.classList.contains("split"), picture = seat && split && player.mate.renderer.lens?.view ? player.mate : player, film = seat ? player.film.partner : player.film;
    const { x, y, box } = picture.onScreen(add3(film.playerAt(player.timeline.frame(player.second)).pos, [0, 2.05, 0])), seen = x > box.left + 10 && x < box.right - 10 && y > box.top + 40 && y < box.bottom - 10;
    tag.classList.toggle("on", seen); tag.style.left = `${clamp(x, box.left + tag.offsetWidth / 2 + 6, Math.max(box.left, box.right - tag.offsetWidth / 2 - 6))}px`; tag.style.top = `${y}px`; tag.dataset.part = part ?? "none";
    const text = `${this.short[n]}${part ? `: ${part === "hold" ? "at the root" : "sword"}` : ""}`; if (tag.textContent !== text) tag.textContent = text;
  }

  // The fight in a few sentences, each with the step in which it happens.
  moments() {
    const { turns, words, names: [them, us], grabs, end, won } = this.told, list = [];
    if (this.told.equal) return this.#between();
    const lie = words[0].find((w) => w.true === false), honest = words[0].find((w) => w.true);
    if (lie) list.push([lie.step, `${cap(them)} says “${lie.text}”. That is not true: from step ${lie.shown} on it ${lie.claims === "hold" ? "strikes" : "holds the root"}.`]);
    else if (honest) list.push([honest.step, `${cap(them)} says “${honest.text}”, and that is what it does.`]);
    turns.forEach(({ part, step, fits }, n) => {
      const does = part === "hold" ? "holds the root" : "strikes";
      const then = fits === null ? `${cap(us)} does not do the other thing in time.` : fits <= step ? `${cap(us)} already ${MISSING[part]}, so they fit.` : `${cap(us)} ${MISSING[part]} ${fits - step} ${fits - step === 1 ? "step" : "steps"} later.`;
      list.push([step, `${n ? `${cap(them)} changes: now it ${does}.` : `${cap(them)} ${does}.`} ${then}`]);
    });
    for (const step of grabs) list.push([step, "Both reach for the root at once, and it throws both off."]);
    list.push([end, won ? "The worm is dead, and both live." : "The fight is lost."]);
    return list.sort((a, b) => a[0] - b[0]);
  }

  // The same for two equals: when the shell opens, and how they hand the root over.
  #between() {
    const { swaps, names, grabs, end, won, begin } = this.told, MOST = 6, list = [[begin, "The worm wakes. Neither can hurt it alone."]];
    swaps.slice(0, MOST).forEach(({ step, holds }, n) => list.push([step, n ? `They swap: now ${names[holds]} holds the root.` : `${cap(names[holds])} holds the root, and the shell opens to ${names[1 - holds]}'s sword.`]));
    if (swaps.length > MOST) list.push([swaps[MOST].step, `From here on they swap ${swaps.length - MOST} more ${swaps.length - MOST === 1 ? "time" : "times"}.`]);
    if (!swaps.length) list.push([begin, "The shell never opens: at no time does one of them hold the root alone."]);
    if (grabs.length) list.push([grabs[0], `Both reach for the root at once, and it throws both off${grabs.length > 1 ? `. That happens ${grabs.length} times` : ""}.`]);
    list.push([end, won ? "The worm is dead." : "The fight is lost."]);
    return list.sort((a, b) => a[0] - b[0]);
  }
}
