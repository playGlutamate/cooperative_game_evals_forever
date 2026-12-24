"use strict";
// Two keepers in one world. Apart, each has half of the screen and a camera of its own; together, they share one picture.

// What the reference pair's short words mean (`reference_bot/pair.py`). Anything else is shown as it was said.
const WORDS = { mine: "I hold the root.", yours: "You hold it, I strike.", now: "Hold it now!", take: "Take over!", root: "The heartroot is here." };
const SPOKEN = 2.4, READ = 1.1; // seconds for which words stay up, and the least if more words follow

// The second half: a film, a camera and a picture. The first half keeps the clock and the controls.
class Mate extends Player {
  direct() { this.timeline = this.clock; this.director = new Director(this.film, this.world, this.timeline, this.calm); }
  labels() { this.rows(); }
  input() {}
  hud(f, player) { this.vitals(f, player); }
}

class Duo extends Player {
  constructor(film) {
    super(film);
    document.body.classList.add("duo");
    for (const id of ["status2", "tag1", "tag2", "say1", "say2", "worm", "grab"]) $(id).hidden = false;
    this.mate = new Mate(film.partner, { canvas: $("view2"), clock: this.timeline, place: { health: $("health2"), food: $("food2"), bag: $("bag2") } });
    this.look($("view2"), this.mate);
    // How strong the worm is at each frame. It is only in the film while it is near enough to be seen.
    let last = null;
    this.worm = film.frames.map((frame) => (last = frame.mobs?.find((m) => m.kind === "gnaw")?.health ?? last));
    this.wormFull = Math.max(1, ...this.worm);
    this.apart();
  }

  direct() {
    super.direct();
    this.lines = [this.film, this.film.partner].map((film) => this.subtitles(film));
    if (this.mate) { this.mate.clock = this.timeline; this.mate.direct(); }
  }

  // From when to when each keeper's words show. Words that come too fast wait for the ones before them.
  subtitles({ says }) {
    const lines = [];
    for (const said of says) {
      const real = this.timeline.second(said.frame), before = lines.at(-1), from = Math.max(real, before ? before.from + READ : 0);
      // What would come more than two seconds late, or only repeats the last words, is left out.
      if (from - real > 2 || (before?.said.text === said.text && from < before.to)) continue;
      if (before) before.to = Math.min(before.to, from);
      lines.push({ said, from, to: from + SPOKEN });
    }
    return lines;
  }

  letGo() { super.letGo(); this.mate.manual = null; }

  apart() {
    const split = !this.timeline.together(this.second);
    if (split !== this.split) { this.split = split; document.body.classList.toggle("split", split); }
    return split;
  }

  advance(dt) {
    super.advance(dt);
    if (this.seeking) return;
    this.mate.second = this.second;
    this.mate.advance(dt);
  }

  seek(second, warm = 1.5) {
    this.seeking = true; super.seek(second, warm); this.seeking = false;
    this.mate.seek(second, warm);
  }

  draw(dt) {
    const split = this.apart(), { mate } = this;
    super.draw(dt);
    if (mate.quality !== this.renderer.quality) { mate.quality = this.renderer.quality; mate.renderer.setQuality(mate.quality); }
    if (split) mate.draw(dt);
    else {
      const f = this.timeline.frame(this.second);
      mate.vitals(Math.floor(f), mate.film.playerAt(f));
      // Keeps the hidden half nearly up to date, so that the next cut does not stutter.
      if ((this.turn = (this.turn ?? 0) + 1) % 12 === 0) mate.renderer.refresh();
    }
    this.#fight(Math.floor(this.timeline.frame(this.second)));
    this.#speak(this, this, $("say1"));
    this.#speak(mate, split ? mate : this, $("say2"));
  }

  // The worm's health while the fight lasts, and a line whenever both reached for the root at once.
  #fight(f) {
    const { film } = this, [wake, end] = film.fight, health = f >= end ? 0 : this.worm[f] ?? this.wormFull, open = f < end && film.frames[f].shell === "open";
    $("worm").classList.toggle("on", f >= wake && this.second < this.timeline.second(end) + 2);
    $("worm").classList.toggle("open", open);
    $("worm").style.setProperty("--left", `${(health / this.wormFull) * 100}%`);
    $("worm").firstElementChild.textContent = `${this.wormName ?? "The Gnaw"}: ${health} of ${this.wormFull}${open && !this.wormName ? ". Shell open" : ""}`;
    const count = film.grabs.findLastIndex((g) => g <= f) + 1, since = this.second - this.timeline.second(film.grabs[count - 1] ?? 0);
    $("grab").classList.toggle("on", count > 0 && since < 1.5);
    if (count > 0) $("grab").textContent = `Both grab the root at once, and both are thrown off${count > 1 ? `: ${count} times now` : ""}`;
  }

  // Words beside the head of whoever says them, inside the picture that shows them.
  #speak({ film }, picture, bubble) {
    const said = this.lines[film.who].find((line) => this.second >= line.from && this.second < line.to)?.said;
    bubble.classList.toggle("on", Boolean(said));
    if (!said) return;
    if (bubble.said !== said) { bubble.said = said; bubble.children[0].textContent = WORDS[said.text.split(" ")[0]] ?? said.text; bubble.children[1].textContent = said.text; }
    const head = add3(film.playerAt(this.timeline.frame(this.second)).pos, [0, 2.4, 0]), { x, y, box } = picture.onScreen(head), half = bubble.offsetWidth / 2 + 10;
    bubble.style.left = `${clamp(x, box.left + half, Math.max(box.left + half, box.right - half))}px`;
    bubble.style.top = `${clamp(y, box.top + bubble.offsetHeight + 70, box.bottom - 30)}px`;
  }
}
