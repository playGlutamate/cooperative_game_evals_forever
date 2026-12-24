"use strict";
// How a training ends: the best life that it has filmed, from the first log to the bloom, in the moments that counted.
// Beside it, at the same steps of their lives, the bot before any training and the one of the last round.

// The moments of a life: [from, to] in frames. Between them the film is cut.
function momentsOf(film) {
  const { count, milestones, bloomFrame, fight } = film, last = count - 1, found = [[0, 14]];
  for (const m of milestones) if (m.name !== "bloom") found.push(m.name === "boss_down" ? [m.frame - 34, m.frame + 7] : [m.frame - 15, m.frame + 9]);
  if (fight[0] < Infinity) found.push([fight[0] - 3, fight[0] + 24]);
  found.push([Math.min(bloomFrame, last) - (bloomFrame < Infinity ? 6 : 26), last]);
  const joined = [];
  for (const [from, to] of found.map(([a, b]) => [Math.max(0, a), Math.min(last, b)]).sort((a, b) => a[0] - b[0])) {
    if (joined.length && from - joined.at(-1)[1] < 20) joined.at(-1)[1] = Math.max(joined.at(-1)[1], to); else joined.push([from, to]);
  }
  return joined;
}

// Most milestones, and of equal ones the bot that had learned for longest. A life that was won in a check world counts
// only if none was won in the world of the films. `best_life` in training_page.py chooses in the same way.
function bestLife(rounds, firsts) {
  const best = rounds.reduce((a, b) => (b.film.milestones >= a.film.milestones ? b : a)), bloom = firsts.find((f) => f.name === "bloom");
  if (best.film.won || !bloom) return { key: best.round, round: best.round, ...best.film };
  return { key: "bloom", round: bloom.round, seed: bloom.seed, won: true, milestones: NINE.length, steps: bloom.step };
}

class Ending {
  constructor(get, calm) {
    Object.assign(this, { get, calm, views: [], playing: !calm, turn: 0 });
    $("ending-again").addEventListener("click", () => { this.seek(0); this.playing = true; });
    $("ending-clip").addEventListener("click", () => this.record());
    $("ending-clip").hidden = !Clip.type;
  }

  get shown() { return this.views.length > 0 && !this.away; }

  async show(rounds, firsts) {
    if (this.loading || this.views.length) return;
    this.loading = true;
    try {
      const best = bestLife(rounds, firsts), first = rounds[0], last = rounds.at(-1), film = await this.get(best.key), clock = new Timeline(film, true, momentsOf(film));
      const name = (round) => (round ? `After round ${round}` : "Before training"), others = [first, last].filter((r, i, all) => r.round !== best.round && all.indexOf(r) === i), films = [film];
      for (const r of others) films.push(await this.get(r.round));
      this.clock = clock; this.best = best;
      this.views = [best, ...others].map((r, i) => new FilmView(films[i], { name: `${i ? "" : best.won ? "The best life: " : "The life that got furthest: "}${i ? name(r.round) : name(r.round).toLowerCase()}`, clock, bot: r.round ? "trained" : "zero", small: i > 0 }));
      $("ending-best").replaceChildren(...this.views[0].nodes); $("ending-best").dataset.bot = "trained";
      $("ending-others").replaceChildren(...this.views.slice(1).map((v) => make("article", { data: { bot: v.bot } }, ...v.nodes)));
      const worlds = new Set([best.seed, ...others.map((r) => r.film.seed)]);
      $("ending-title").textContent = `What it learned in ${several(last.round, "round")}`;
      $("ending-note").textContent = `${best.won ? "" : `No life that was filmed got to the bloom. This one got furthest, to ${best.milestones} of 9 milestones. `}${others.length ? `${others.length > 1 ? "All are" : "Both are"} shown at the same step of their lives` : "The life is shown in its moments"}${worlds.size > 1 ? `. The large one is in world ${best.seed}, the ${others.length > 1 ? "others" : "other"} in world ${others[0].film.seed}.` : `, in world ${best.seed}.`} Between the moments the film is cut.`;
      $("ending").hidden = false; $("main").classList.add("over");
      this.seek(this.calm ? this.clock.length : 0);
    } catch (error) { console.error(error); this.views = []; } finally { this.loading = false; }
  }

  // Somebody looks at another round, or the training goes on.
  hide(for_good = false) {
    this.away = true; this.stopRecording?.(); $("ending").hidden = true; $("main").classList.remove("over");
    if (!for_good) return;
    for (const { player } of this.views) player.renderer.gl.getExtension("WEBGL_lose_context")?.loseContext();
    this.views = []; this.away = false;
  }
  back() { this.away = false; $("ending").hidden = false; $("main").classList.add("over"); }

  seek(second) {
    this.second = clamp(second, 0, this.clock.length);
    for (const v of this.views) { v.player.seek(this.second, 0.3); v.player.draw(); v.tell(this.second); this.reel?.paint(v, this.views.indexOf(v)); }
  }

  // Returns what the drawing cost, in milliseconds. One picture is drawn at a time, the large one twice as often.
  tick(dt, soft) {
    if (!this.playing || this.second >= this.clock.length) return 0;
    const began = performance.now(), before = this.clock.frame(this.second);
    this.second = Math.min(this.clock.length, this.second + dt);
    // At a cut nothing flies over from the moment before.
    if (this.clock.frame(this.second) - before > 20) this.seek(this.second);
    else {
      const order = this.views.length > 2 ? [0, 1, 0, 2] : this.views.length > 1 ? [0, 0, 1] : [0], n = order[this.turn++ % order.length], view = this.views[n];
      for (const { player } of this.views) { player.second = this.second; player.advance(Math.min(0.25, dt)); }
      view.player.draw(Math.min(0.5, dt * order.length)); this.reel?.paint(view, n);
      if (soft) { const { gl } = view.player.renderer; gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); }
      for (const v of this.views) v.tell(this.second);
    }
    if (this.second >= this.clock.length) { this.playing = false; this.stopRecording?.(true); }
    return (performance.now() - began) * (soft ? navigator.hardwareConcurrency || 4 : 1);
  }

  // The clip is what plays on the page, from its beginning. Nothing leaves the page.
  async record() {
    const button = $("ending-clip"), words = button.textContent;
    if (this.reel) { this.stopRecording(); return; }
    this.reel = new Clip(this.views, `${$("ending-title").textContent}: Deeproot`);
    button.textContent = "Recording. Stop";
    const whole = new Promise((done) => { this.stopRecording = done; });
    this.seek(0); this.playing = true; this.reel.start();
    const finished = await whole, video = await this.reel.stop();
    this.reel = this.stopRecording = null; button.textContent = words;
    if (finished) Clip.save(video, `deeproot-training-${this.clock.length.toFixed(0)}s`);
  }
}

// Paints the pictures of the page into one, with their words, and records it.
class Clip {
  static type = globalThis.MediaRecorder && HTMLCanvasElement.prototype.captureStream ? ["video/mp4;codecs=avc1.640028", "video/webm;codecs=vp9", "video/webm"].find((one) => MediaRecorder.isTypeSupported(one)) : undefined;
  static save(video, name) {
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(video), download: `${name}.${video.type.startsWith("video/mp4") ? "mp4" : "webm"}` });
    link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
  }

  constructor(views, title) {
    this.canvas = Object.assign(document.createElement("canvas"), { width: 1280, height: 720 }); this.pen = this.canvas.getContext("2d");
    const { pen } = this;
    pen.fillStyle = "#16122b"; pen.fillRect(0, 0, 1280, 720); this.words(title, 24, 46, 32, "#fff7ec", 1230);
    this.words("github.com/playGlutamate/cooperative_game_evals_forever", 24, 704, 17, "#cfc6dc", 900);
    // One picture beside the large one, or two.
    this.places = views.length > 2 ? [[24, 66, 812, 548], [856, 66, 400, 244], [856, 370, 400, 244]] : views.length > 1 ? [[24, 66, 812, 548], [856, 66, 400, 548]] : [[24, 66, 1232, 548]];
  }
  words(text, x, y, size, colour, wide) { const { pen } = this; pen.font = `700 ${size}px ui-rounded, "SF Pro Rounded", "Nunito", system-ui, sans-serif`; pen.fillStyle = colour; pen.fillText(text, x, y, wide); }

  paint(view, n) {
    const { pen } = this, [x, y, wide, high] = this.places[n], { canvas } = view, k = Math.max(wide / canvas.width, high / canvas.height), w = wide / k, h = high / k;
    pen.drawImage(canvas, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h, x, y, wide, high);
    pen.fillStyle = view.bot === "zero" ? "#8f86e0" : "#1fa37a"; pen.fillRect(x, y + high, wide, 5);
    pen.fillStyle = "#16122b"; pen.fillRect(x, y + high + 5, wide, 50);
    this.words(view.name, x, y + high + 28, n ? 19 : 24, "#fff7ec", wide); this.words(view.now.textContent, x, y + high + 49, 16, "#cfc6dc", wide);
    view.pips.childNodes.forEach((li, i) => { pen.fillStyle = li.classList.contains("on") ? "#fff7ec" : "#0d0b1a80"; pen.fillRect(x + 12 + (i * (wide - 24)) / 9, y + 12, (wide - 24) / 9 - 4, 6); });
    const said = view.end.hidden ? view.deed.textContent : view.end.firstChild.textContent;
    if (said) { pen.font = "700 19px ui-rounded, system-ui, sans-serif"; const long = pen.measureText(said).width; pen.fillStyle = "#0d0b1ac4"; pen.fillRect(x + 12, y + high - 44, long + 24, 32); this.words(said, x + 24, y + high - 21, 19, "#fff7ec", wide - 40); }
  }
  start() {
    this.parts = []; this.recorder = new MediaRecorder(this.canvas.captureStream(30), { mimeType: Clip.type, videoBitsPerSecond: 8_000_000 });
    this.recorder.ondataavailable = (event) => this.parts.push(event.data); this.recorder.start();
  }
  stop() { return new Promise((done) => { this.recorder.onstop = () => done(new Blob(this.parts, { type: Clip.type })); this.recorder.stop(); }); }
}
