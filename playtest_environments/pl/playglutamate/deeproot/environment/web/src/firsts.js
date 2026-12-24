"use strict";
// The first time that any life of the training reached a milestone: a short scene from that very life, and a place on the shelf.

const FIRST = { wood: "The first wood", workbench: "The first workbench", stone_tools: "The first stone tools", first_night: "The first night survived", iron: "The first iron", armour: "The first armour", rootworld: "The first step into the Rootworld", boss_down: "The first whole life that beats the worm", bloom: "The first bloom" };
const SIGNS = { wood: "log", workbench: "workbench", stone_tools: "stone_pick", first_night: "torch", iron: "ingot", armour: "iron_plate", rootworld: "glowcap", boss_down: "heartroot", bloom: "heartseed" };
const SHORT = { stone_tools: "Stone", first_night: "Night", rootworld: "Rootworld", boss_down: "Worm", bloom: "Bloom" };
// Seconds of the film before and after the moment. The early ones come fast after each other.
const LONG = { wood: [1.8, 1.4], workbench: [1.8, 1.4], stone_tools: [1.8, 1.4], first_night: [2.2, 1.8], boss_down: [5, 2.4], bloom: [2.5, 9] }, USUAL = [3.6, 2.4];

class Firsts {
  constructor(get, tiles, calm) {
    Object.assign(this, { get, tiles, calm, queue: [], known: new Map() });
    $("firsts").replaceChildren(...NINE.map((name) => {
      const icon = make("canvas"), button = make("button", { type: "button", disabled: true, title: FIRST[name] }, icon, make("strong", { textContent: SHORT[name] ?? titleOf(name)[0] }), make("small", { textContent: "not yet" }));
      drawIcon(icon, SIGNS[name], tiles); button.addEventListener("click", () => this.play(name));
      return make("li", { data: { name } }, button);
    }));
    addEventListener("keydown", (e) => { if (e.key === "Escape" && this.scene) this.close(); });
  }

  // `lives` is how many lives the bot had learned from by then.
  take(line, lives, at_once, can_play) {
    this.known.set(line.name, { ...line, lives });
    const button = $("firsts").children[NINE.indexOf(line.name)].firstElementChild;
    button.disabled = !can_play; button.parentElement.classList.add("on"); button.querySelector("small").textContent = `Round ${line.round}, ${Math.floor(line.seconds / 60)}:${String(Math.floor(line.seconds % 60)).padStart(2, "0")}`;
    if (at_once || this.calm || !can_play) return;
    button.parentElement.classList.add("fresh"); this.queue.push(line.name);
    // Two firsts in the same step of the same life are one scene, about the later one.
    const [before, now] = this.queue.slice(-2).map((name) => this.known.get(name));
    if (now && before.step === now.step && before.seed === now.seed) this.queue.splice(-2, 1);
  }

  clock(seconds) { const minutes = Math.floor(seconds / 60); return minutes ? `${minutes} min ${Math.round(seconds % 60)} s` : `${Math.round(seconds)} s`; }

  next() { if (!this.scene && !this.loading && this.queue.length) this.play(this.queue.shift()); }

  async play(name) {
    if (this.loading) return;
    this.close(false); this.loading = true;
    try {
      const line = this.known.get(name), film = await this.get(name), canvas = make("canvas", { role: "img", ariaLabel: FIRST[name] }), big = name === "bloom" && !this.calm, where = line.member === null ? ", in a world that it never trained on" : "", icon = make("canvas");
      const words = name === "bloom" ? `After ${this.clock(line.seconds)} and ${line.lives.toLocaleString("en")} lives of training, a bot that began with dice has won the game${where}` : `Round ${line.round}, after ${this.clock(line.seconds)} and ${line.lives.toLocaleString("en")} lives${where}`;
      const shut = make("button", { type: "button", textContent: "Back" }), box = make("div", { className: `scene${big ? " big" : ""}` }, canvas, make("div", { className: "banner" }, icon, make("p", {}, make("strong", { textContent: FIRST[name] }), words)), shut);
      drawIcon(icon, SIGNS[name], this.tiles); shut.addEventListener("click", () => this.close());
      (big ? document.body : $("now").querySelector(".picture") ?? $("now")).append(box);
      const clock = new Timeline(film, true), player = new Runner(film, { canvas, clock }), at = clock.second(line.step), [before, after] = LONG[name] ?? USUAL;
      player.renderer.setQuality(this.soft ? { scale: 0.6, shadow: 512, shadowEvery: 6 } : { scale: 1, shadow: 1024, shadowEvery: 2 });
      this.scene = { name, box, player, second: Math.max(0, at - before), end: Math.min(clock.length, at + after), at };
      player.seek(this.calm ? at : this.scene.second, 0.3); player.draw();
      if (this.calm) this.scene.second = -Infinity;
    } catch (error) { console.error(error); } finally { this.loading = false; }
  }

  close(go_on = true) {
    if (!this.scene) return;
    this.scene.player.renderer.gl.getExtension("WEBGL_lose_context")?.loseContext(); this.scene.box.remove(); this.scene = null;
    if (go_on) this.next();
  }

  // Returns what the drawing cost, in milliseconds.
  tick(dt) {
    const { scene } = this;
    if (!scene || scene.second === -Infinity) return 0;
    const began = performance.now(), { player } = scene;
    // While others wait, it goes a little faster.
    scene.second += dt * (this.queue.length > 1 ? 1.4 : 1); player.second = scene.second; player.advance(Math.min(0.25, dt)); player.draw(Math.min(0.5, dt));
    if (this.soft) { const { gl } = player.renderer; gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); }
    scene.box.classList.toggle("now", scene.second >= scene.at - 0.2);
    if (scene.second >= scene.end) this.close();
    return performance.now() - began;
  }
}
