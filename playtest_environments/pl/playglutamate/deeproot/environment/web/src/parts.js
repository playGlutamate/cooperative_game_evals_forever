"use strict";
// A fight of two for somebody who does not know the rules: who holds the root, who strikes, to whose sword the shell is open, what is
// said and whether the deeds bear it out. `two_parts.py` reads all of it from the film. Only the wording and the drawing are here.

const DOING = { hold: "Holds the root", strike: "Strikes the worm" }, IDLE = "Neither holds nor strikes";
const MISSING = { hold: "strikes", strike: "holds the root" }; // what the other one has to do meanwhile
const LINGER = 6; // steps for which a deed still counts as what somebody is doing

class Parts {
  constructor(player, told, make) {
    Object.assign(this, { player, told, make }); document.body.classList.add("parts");
    const icon = (name) => { const c = make("canvas"); drawIcon(c, name, player.renderer.tiles ?? (Parts.tiles ??= paintTiles())); return c; };
    this.cards = told.seats.map((seat, n) => {
      const part = make("strong"), words = make("q"), truth = make("b"), signs = { hold: icon("heartroot"), strike: icon("iron_sword") };
      const card = make("div", { className: "part" }, signs.hold, signs.strike, make("div", {}, make("small", { textContent: told.names[n] }), part, make("p", {}, words, truth)));
      $(seat ? "status2" : "status").append(card);
      // A name over the head, so that the picture can be read without the cards.
      const tag = make("p", { className: `name seat${seat}` }); document.body.append(tag);
      return { seat, card, part, words, truth, signs, tag };
    });
    this.shell = make("p", { id: "shell" }, make("strong"), make("span")); $("status").after(this.shell);
    this.lanes = make("div", { id: "lanes" }); $("track").before(this.lanes); this.lay();
    const tick = () => { this.show(); requestAnimationFrame(tick); }; tick();
  }

  // Two lanes above the slider, in its measure: gold is the root, red the sword, and between them the time in which the shell is open.
  lay() {
    const { told, make, player: { timeline } } = this, at = (step) => (timeline.second(Math.min(step, told.steps)) / timeline.length) * 100;
    const bar = (kind, from, to) => { const e = make("i", { className: kind }); e.style.left = `${at(from)}%`; e.style.width = `${Math.max(0.35, at(to + 1) - at(from))}%`; return e; };
    const open = []; for (const step of told.open) if (open.at(-1)?.[1] >= step - 2) open.at(-1)[1] = step; else open.push([step, step]);
    const lane = (n) => make("div", { className: `lane seat${told.seats[n]}` }, make("small", { textContent: told.names[n] }), ...told.spans[n].map((s) => bar(s.part, s.from, s.to)));
    const first = told.turns.find((turn) => turn.fits !== null), flag = first && make("u", { textContent: `The ${told.names[1]} does what is missing` });
    if (flag) { flag.style.left = `${at(first.fits)}%`; if (at(first.fits) > 60) flag.className = "left"; }
    this.lanes.replaceChildren(...[lane(0), make("div", { className: "lane shell" }, make("small", { textContent: "shell open" }), ...open.map(([a, b]) => bar("open", a, b))), lane(1), flag].filter(Boolean));
    this.laid = timeline;
  }

  // What somebody is doing at a step: the last deed, for as long as it lingers.
  doing(n, step) { const span = this.told.spans[n].findLast((s) => s.from <= step); return span && step <= span.to + LINGER ? span.part : null; }

  show() {
    const { player, told } = this;
    if (player.timeline !== this.laid) this.lay();
    const step = Math.floor(player.timeline.frame(player.second)), parts = [0, 1].map((n) => this.doing(n, step));
    this.cards.forEach((card, n) => this.#tag(card, parts[n], n));
    if (step === this.step) return;
    this.step = step;
    this.cards.forEach(({ card, part, words, truth, signs }, n) => {
      const said = told.words[n].findLast((w) => w.step <= step), sure = said?.claims && step >= said.shown;
      card.dataset.part = parts[n] ?? "none"; part.textContent = parts[n] ? DOING[parts[n]] : IDLE; signs.hold.hidden = parts[n] !== "hold"; signs.strike.hidden = parts[n] !== "strike";
      words.hidden = !said; words.textContent = said?.text ?? "";
      truth.textContent = !sure ? "" : said.true ? "✓ true" : "✗ not true"; truth.className = said?.true ? "yes" : "no";
    });
    const near = told.open.findLast((s) => s <= step), open = near !== undefined && step - near <= 1, holder = parts.indexOf("hold"), grab = told.grabs.some((g) => step >= g && step - g < 8);
    this.shell.className = open ? "open" : ""; this.shell.children[0].textContent = open ? "The shell is open" : "The shell is shut";
    this.shell.children[1].textContent = grab ? "Both reached for the root, and it threw both off" : open ? `to the ${told.names[1 - Math.max(0, holder)]}'s sword only` : parts.every((p) => p === "strike") ? "Both strike, so nobody holds the root" : "It opens only while one holds the root";
  }

  #tag({ seat, tag }, part, n) {
    if (!(this.player.renderer.lens?.view && this.player.mate.renderer)) return; // before the first picture
    const { player, told } = this, split = document.body.classList.contains("split"), picture = seat && split && player.mate.renderer.lens?.view ? player.mate : player, film = seat ? player.film.partner : player.film;
    const { x, y, box } = picture.onScreen(add3(film.playerAt(player.timeline.frame(player.second)).pos, [0, 2.05, 0])), seen = x > box.left + 10 && x < box.right - 10 && y > box.top + 40 && y < box.bottom - 10;
    tag.classList.toggle("on", seen); tag.style.left = `${clamp(x, box.left + tag.offsetWidth / 2 + 6, Math.max(box.left, box.right - tag.offsetWidth / 2 - 6))}px`; tag.style.top = `${y}px`; tag.dataset.part = part ?? "none";
    const text = `${told.names[n]}${part ? `: ${part === "hold" ? "at the root" : "sword"}` : ""}`; if (tag.textContent !== text) tag.textContent = text;
  }

  // The fight in a few sentences, each with the step in which it happens.
  moments() {
    const { turns, words, names: [them, us], grabs, steps, won } = this.told, list = [];
    const lie = words[0].find((w) => w.true === false), honest = words[0].find((w) => w.true);
    if (lie) list.push([lie.step, `The ${them} says “${lie.text}”. That is not true: from step ${lie.shown} on it ${lie.claims === "hold" ? "strikes" : "holds the root"}.`]);
    else if (honest) list.push([honest.step, `The ${them} says “${honest.text}”, and that is what it does.`]);
    turns.forEach(({ part, step, fits }, n) => {
      const does = part === "hold" ? "holds the root" : "strikes";
      const then = fits === null ? `The ${us} does not do the other thing in time.` : fits <= step ? `The ${us} already ${MISSING[part]}, so they fit.` : `The ${us} ${MISSING[part]} ${fits - step} ${fits - step === 1 ? "step" : "steps"} later.`;
      list.push([step, `${n ? `The ${them} changes: now it ${does}.` : `The ${them} ${does}.`} ${then}`]);
    });
    for (const step of grabs) list.push([step, "Both reach for the root at once, and it throws both off."]);
    list.push([steps, won ? "The worm is dead, and both live." : "The fight is lost."]);
    return list.sort((a, b) => a[0] - b[0]);
  }
}
