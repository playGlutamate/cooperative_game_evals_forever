// The window with every level: the game's own three, and those that players sent in. A level that somebody is still
// writing is here too, and says what is wrong with it.
import { place } from "./fall.js";

const KEY = "perihelion-levels";
export const DESIGN = "https://github.com/playGlutamate/cooperative_game_evals_forever/blob/main/playtest_environments/pl/playglutamate/perihelion/community_levels/README.md";
const COLOURS = { ember: "#ff8a4c", tide: "#4a9dff", rose: "#ff7fae", gold: "#ffcf5e", moss: "#86cf62", frost: "#bfe9ff" };

function book() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? {};
  } catch {
    return {}; // Private windows may have no storage. The levels can still be played.
  }
}

// The fewest launches that this browser has won a level with, or undefined.
export const record = (id) => book()[id];

export function keep(id, launches) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...book(), [id]: Math.min(launches, record(id) ?? launches) }));
  } catch { /* As above. */ }
}

export const launchesText = (count) => (count === 1 ? "1 launch" : `${count} launches`);

function make(tag, props = {}, ...children) {
  const element = Object.assign(document.createElement(tag), props);
  element.append(...children);
  return element;
}

function map(level) {
  const canvas = make("canvas", { width: 480, height: 270 }), pen = canvas.getContext("2d");
  const circle = (x, y, radius) => { pen.beginPath(); pen.arc(x, y, radius, 0, Math.PI * 2); };
  pen.scale(0.3, 0.3);
  pen.fillStyle = "#0b0d22";
  pen.fillRect(0, 0, 1600, 900);
  pen.lineWidth = 3;
  pen.strokeStyle = "#333c70";
  for (const { orbit } of level.bodies) if (orbit) { circle(orbit.x, orbit.y, orbit.radius); pen.stroke(); }
  pen.lineWidth = 9;
  pen.strokeStyle = "#ffce6e";
  for (const [x, y, radius] of level.rings) { circle(x, y, radius); pen.stroke(); }
  for (const body of level.bodies) {
    const [x, y] = place(body, 0), { radius } = body;
    const light = pen.createRadialGradient(x - radius / 3, y - radius / 3, 0, x, y, radius);
    light.addColorStop(0, COLOURS[body.look]);
    light.addColorStop(1, "#1a1c3a");
    pen.fillStyle = light;
    circle(x, y, radius * 1.1);
    pen.fill();
  }
  pen.fillStyle = "#fff";
  circle(...level.start, 17);
  pen.fill();
  return canvas;
}

function card({ id, by, proven, level, file, error }, playing, choose) {
  if (error) return make("div", { className: "draft" }, make("strong", { textContent: file }), make("span", { textContent: `Not a level yet: ${error}` }));
  const won = record(id), note = won ? `Won in ${launchesText(won)}` : proven ? "" : "Nobody has won it yet";
  const button = make("button", { type: "button" }, map(level), make("strong", { textContent: level.title }),
    make("span", { textContent: `by ${by}` }), ...(note ? [make("em", { textContent: note })] : []));
  if (id === playing) button.setAttribute("aria-current", "true");
  button.addEventListener("click", () => choose(id));
  return button;
}

// `choose` gets the id of a player's level, or null for the game's own three. `makers` are the ways to begin a level
// of your own, each a title, a note and what to do.
export function show(dialog, levels, playing, choose, makers) {
  const pick = (id) => { dialog.close(); choose(id); };
  const own = make("button", { type: "button", className: "own" }, make("strong", { textContent: "Levels 1 to 3" }), make("span", { textContent: "Go on where you were" }));
  own.addEventListener("click", () => pick(null));
  const starts = makers.map(([title, note, start]) => {
    const button = make("button", { type: "button" }, make("strong", { textContent: title }), make("span", { textContent: note }));
    button.addEventListener("click", () => { dialog.close(); start(); });
    return button;
  });
  const yours = make("a", { href: DESIGN, target: "_blank", rel: "noopener" }, make("strong", { textContent: "Your level here" }), make("span", { textContent: "In the game for good, with your name on it" }));
  const cards = [...levels.map((level) => card(level, playing, pick)), yours];
  dialog.querySelector("#own").replaceChildren(own, ...starts);
  dialog.querySelector("ul").replaceChildren(...cards.map((one) => make("li", {}, one)));
  dialog.showModal();
  dialog.scrollTop = 0;
}
