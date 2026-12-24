"use strict";
// Where the learner of an attempt stands among others, and one lesson of our own learner. Its fights are films. The strip below
// the picture shows what a learner is never told: in which phase the shell of this worm is soft.

const told = JSON.parse($("told").textContent), { lesson } = told, STEP = 0.19, LAST = 2.6; // seconds for a step, and for the end of a fight
const PHASE = ["circles", "charges", "rests"], [SOFT, HALF, HARD] = ["#ff6fae", "#8c4a78", "#3a3358"];
const colour = (phase) => ({ 1: SOFT, 0: HARD })[lesson.soft[phase]] ?? HALF;
const shell = (phase) => ({ 1: "Its shell is open: a blow counts in full", 0: "Its shell is shut: a blow does nothing" })[lesson.soft[phase]] ?? "Its shell is half open: about a third of a blow gets through";
const list = (phases) => phases.map((p) => PHASE[p]).join(" or ");
const ended = (fight) => (fight.broken ? `Broken off after ${fight.steps} steps` : `${fight.won ? "Won" : "Lost"} after ${fight.steps} steps`);

class Bout extends Runner {
  constructor(film, canvas) {
    const at = Float64Array.from({ length: film.count + 1 }, (_, f) => 0.2 + f * STEP), length = at.at(-1) + LAST;
    film.fight = [0, film.count]; // all of it, so that the camera keeps both in the picture
    const frame = (s) => clamp((s - 0.2) / STEP, 0, film.count - 1);
    super(film, { canvas, clock: { at, length, frame, second: (f) => at[clamp(Math.floor(f), 0, film.count)], rate: () => 1 / STEP, scenes: [[0.2, length - 0.1]] } });
  }
  direct() { super.direct(); const { shots } = this.director; shots.shift(); shots[0].from = 0; }
}

function ladder() {
  const rows = [...told.learners].sort((a, b) => b.share - a.share || (a.own ? -1 : 1));
  $("learners").append(...rows.map(({ name, share, own }) => {
    const worm = make("i"); worm.style.width = `${share * 100}%`;
    return make("li", { className: own ? "own" : "" }, make("span", {}, name, make("b", { textContent: own ? (share * 100).toFixed(1) : Math.round(share * 100) })), make("div", { className: "track" }, worm));
  }));
  const mark = make("li", { id: "mark" }, make("span", { textContent: `${told.mark * 100} to pass` })); mark.style.left = `${told.mark * 100}%`;
  $("learners").append(mark); $("learners").style.setProperty("--mark", `${told.mark * 100}%`);
  $("facts").append(...told.facts.map(([number, words]) => make("div", {}, make("dt", { textContent: number }), make("dd", { textContent: words }))));
}

// The phases of a fight from left to right, blows on the worm above and bites below.
function strip(fight, film) {
  const canvas = $("phases"), box = canvas.getBoundingClientRect(), dots = Math.min(2, devicePixelRatio || 1), pen = canvas.getContext("2d"), n = film.count, x = (f) => (f / n) * box.width;
  canvas.width = box.width * dots; canvas.height = box.height * dots; pen.scale(dots, dots);
  for (let f = 0, from = 0; f < n; f++) if (f === n - 1 || fight.phases[f + 1] !== fight.phases[from]) {
    const phase = fight.phases[from]; pen.fillStyle = colour(phase); pen.fillRect(x(from), 0, x(f + 1) - x(from) - 1, box.height);
    pen.font = "600 12px ui-rounded, system-ui, sans-serif"; pen.fillStyle = lesson.soft[phase] === 1 ? "#33071e" : "#fff7ec";
    if (pen.measureText(PHASE[phase]).width < x(f + 1) - x(from) - 10) pen.fillText(PHASE[phase], x(from) + 5, box.height / 2 + 4);
    from = f + 1;
  }
  const worm = (f) => film.frames[f].mobs.find((m) => m.kind === "gnaw")?.health ?? 0;
  for (let f = 1; f < n; f++) {
    const hit = worm(f - 1) - worm(f), bite = film.frames[f - 1].player.health - film.frames[f].player.health;
    if (hit > 0) { pen.fillStyle = "#fff7ec"; pen.fillRect(x(f) - 1.5, 0, 3, 6 + hit); }
    if (bite > 0) { pen.fillStyle = "#ffb03a"; pen.fillRect(x(f) - 1.5, box.height - 5 - bite * 2, 3, 5 + bite * 2); }
  }
}

async function show() {
  $("result").textContent = told.result; $("who").textContent = told.who; $("passed").textContent = told.passed ? "Passed" : "Not passed"; $("passed").classList.toggle("yes", told.passed);
  ladder();
  const practice = lesson.fights.filter((f) => !f.counts).length;
  $("about").textContent = `This is our own learner with a worm that nobody is graded on: the record keeps no fights of an attempt. It practises ${practice} times, for 300 steps. After each fight it is told only whether it won, and after how many steps. Then it won ${lesson.won} of the ${lesson.of} fights that count.`;
  const films = []; for (const i of lesson.fights.keys()) films.push(await unpackFilm($(`film-${i}`).textContent));
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let bout = null, number = 0, second = 0, playing = false;

  const buttons = lesson.fights.map((fight, i) => {
    const button = make("button", { type: "button", className: fight.broken ? "broken" : fight.won ? "won" : "" }, make("b", { textContent: fight.counts ? "It counts" : `Practice ${i + 1}` }), `Strikes when it ${list(fight.strikes)}. `, make("span", { textContent: ended(fight) }));
    button.addEventListener("click", () => { open(i); play(true); }); return button;
  });
  $("fights").append(...buttons);

  const tell = () => {
    const film = films[number], fight = lesson.fights[number], f = Math.floor(bout.timeline.frame(second)), over = second > bout.timeline.at[film.count - 1] + 0.1, { player, mobs } = film.frames[f], worm = mobs.find((m) => m.kind === "gnaw")?.health ?? 0;
    $("keeper").querySelector("i").style.setProperty("--left", `${(player.health / 20) * 100}%`); $("worm").querySelector("i").style.setProperty("--left", `${(worm / lesson.health) * 100}%`);
    $("head").style.left = `${((bout.timeline.frame(second) + (over ? 1 : 0)) / film.count) * 100}%`;
    const words = `The worm ${PHASE[fight.phases[f]]}. ${shell(fight.phases[f])}.`; if ($("now").textContent !== words) $("now").textContent = words;
    $("end").hidden = !over; $("end").textContent = fight.broken ? "The 300 steps of practice are over" : `${ended(fight)}${fight.counts ? `. In all, ${lesson.won} of ${lesson.of}` : ""}`;
  };
  const seek = (to) => { second = clamp(to, 0, bout.timeline.length); bout.seek(second, 1); bout.draw(); tell(); };
  const play = (on) => { playing = on; $("play").textContent = on ? "Pause" : "Play"; };
  // One picture for all fights: each has a world of its own, so the old one makes room.
  const open = (i) => {
    number = i; bout?.renderer.gl.getExtension("WEBGL_lose_context")?.loseContext();
    const old = $("view"), canvas = old.cloneNode(); old.replaceWith(canvas);
    bout = new Bout(films[i], canvas); buttons.forEach((b, k) => b.setAttribute("aria-pressed", String(k === i)));
    strip(lesson.fights[i], films[i]); seek(0);
  };
  $("play").addEventListener("click", () => { if (!playing && second >= bout.timeline.length) open((number + 1) % films.length); play(!playing); });
  $("phases").addEventListener("click", (e) => { const box = $("phases").getBoundingClientRect(); seek(0.2 + ((e.clientX - box.left) / box.width) * films[number].count * STEP); });
  addEventListener("keydown", (e) => { if (e.key === " " && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); $("play").click(); } });
  new ResizeObserver(() => { strip(lesson.fights[number], films[number]); bout.draw(); }).observe($("strip"));

  let before = performance.now(), spent = 0, counted = 0;
  const tick = (now) => {
    const real = (now - before) / 1000, dt = Math.min(0.25, real); before = now;
    if (playing) {
      second = Math.min(bout.timeline.length, second + dt); bout.second = second;
      bout.advance(dt); bout.draw(dt); tell();
      if (second >= bout.timeline.length) { if (number < films.length - 1) open(number + 1); else play(false); }
      spent += real; counted++;
      if (counted === 45 || spent > 1.2) { // a slow machine gets a coarser picture
        const { renderer } = bout; if (spent / counted > 0.022 && !document.hidden) renderer.setQuality({ ...renderer.quality, shadowEvery: 4, scale: Math.max(0.45, renderer.quality.scale * 0.75) });
        spent = counted = 0;
      }
    } else spent = counted = 0;
    requestAnimationFrame(tick);
  };
  window.worms = { open, seek, play, at: () => ({ number, second, playing }), length: () => bout.timeline.length };
  open(0); if (!calm) play(true);
  requestAnimationFrame(tick);
  document.documentElement.dataset.ready = "yes";
}
show().catch((error) => { $("now").textContent = error.message; console.error(error); });
