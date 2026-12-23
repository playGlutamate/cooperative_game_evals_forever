// Input, animation and messages. Every action goes to the Python server, which decides what happens.
import { drawState, loadSprites } from "./render.js";

const KEYS = {
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  w: "up", s: "down", a: "left", d: "right", z: "undo", r: "reset",
};
const DELTAS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const SLIDE_MS = 90;
const IDLE_FRAME_MS = 300;
const MAX_TILE = 96;
const WATCH_STEP_MS = 160;
const WATCH_END_MS = 1200;
const OTHER_ROWS = 260; // Pixels for the text and buttons around the board.

const canvas = document.querySelector("#board");
const ctx = canvas.getContext("2d");
const message = document.querySelector("#message");
const moves = document.querySelector("#moves");
const results = document.querySelector("#results");
const note = document.querySelector("#note");
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

let sprites;
let state;
let tile = MAX_TILE;
let slide = null; // { from, direction, start, done } while a move animates
let queue = Promise.resolve();
let waiting = 0;
let attempts = [];
let watching = null; // { attempt, start } while a posted attempt plays on the board

async function api(path, body) {
  const response = await fetch(`api/${path}`, body && { method: "POST", body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

/** The old state with everything that moved shifted by `amount` (0 to 1) of a tile. Looks only. */
function between({ from, direction }, amount) {
  const [dx, dy] = DELTAS[direction];
  const [px, py] = from.players[0];
  const sheepAt = (x, y) => from.sheep.findIndex((s) => s[0] === x && s[1] === y);
  const line = [];
  for (let i = 1, found; (found = sheepAt(px + dx * i, py + dy * i)) >= 0; i++) line.push(found);
  const merged = state.sheep.length < from.sheep.length && state.penned.length === from.penned.length;
  if (merged) line.pop(); // The last sheep stands still and absorbs the one behind it.
  const moved = new Set(line);
  const shift = ([x, y, ...rest]) => [x + dx * amount, y + dy * amount, ...rest];
  return {
    ...from,
    sheep: from.sheep.map((sheep, i) => (moved.has(i) ? shift(sheep) : sheep)),
    players: from.players.map((player, i) => (i === 0 ? shift(player) : player)),
  };
}

/** The state of the watched attempt at this moment. Goes back to the player's own board when it is over. */
function watched(now) {
  const { attempt, start } = watching;
  const last = attempt.states.length - 1;
  const step = Math.min(last, Math.max(0, Math.floor((now - start) / WATCH_STEP_MS)));
  moves.textContent = `Moves: ${step} of ${last}`;
  if (now - start > last * WATCH_STEP_MS + WATCH_END_MS) stopWatching();
  return attempt.states[step];
}

function draw(now) {
  let shown = state;
  if (watching) {
    shown = watched(now);
  } else if (slide) {
    const amount = Math.max(0, now - slide.start) / SLIDE_MS;
    if (amount < 1) {
      shown = between(slide, amount);
    } else {
      slide.done();
      slide = null;
    }
  }
  const frame = stillness.matches ? 0 : Math.floor(now / IDLE_FRAME_MS);
  drawState(ctx, shown, sprites, { tile, frame });
  requestAnimationFrame(draw);
}

function animate(from, direction) {
  return new Promise((done) => {
    slide = { from, direction, start: performance.now(), done };
    setTimeout(done, SLIDE_MS * 2); // Hidden tabs get no animation frames.
  });
}

function describe() {
  if (state.status === "won") return `You won in ${state.moves} moves! Press R to play again.`;
  if (state.status === "lost") return "Wrong sheep! Undo or restart.";
  if (state.next_needed === 0) return "All the sheep are in. Walk into the pen!";
  return `The pen needs sheep ${state.next_needed}.`;
}

function showText() {
  const text = describe();
  if (message.textContent !== text) message.textContent = text;
  message.dataset.status = state.status;
  moves.textContent = `Moves: ${state.moves}`;
  const sheep = state.sheep.map(([x, y, value]) => `sheep ${value} at column ${x + 1}, row ${y + 1}`);
  const [x, y] = state.players[0];
  canvas.setAttribute("aria-label", [`Carrot at column ${x + 1}, row ${y + 1}`, ...sheep].join("; "));
  showResults();
}

function addRow(body, name, count, kind = "") {
  const row = body.insertRow();
  row.className = kind;
  row.insertCell().textContent = name;
  row.insertCell().textContent = count;
  return row.insertCell();
}

/** After a win: the player's moves beside those of every posted attempt. */
function showResults() {
  results.hidden = state.status !== "won" || attempts.length === 0 || watching !== null;
  if (results.hidden) return;
  results.querySelector("h2").textContent = `You won in ${state.moves} moves`;
  const body = results.querySelector("tbody");
  body.replaceChildren();
  addRow(body, "Shortest possible", attempts[0].shortest);
  addRow(body, "You", state.moves, "you");
  for (const attempt of attempts) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Watch";
    button.setAttribute("aria-label", `Watch ${attempt.model}`);
    button.addEventListener("click", () => watch(attempt));
    addRow(body, attempt.model, attempt.won ? attempt.moves : "did not win").append(button);
  }
}

function watch(attempt) {
  watching = { attempt, start: performance.now() };
  message.textContent = `Watching ${attempt.model}. Press a key or tap the board to stop.`;
  message.dataset.status = "playing";
  note.hidden = false;
  note.querySelector("h2").textContent = `What ${attempt.model} wrote about the level`;
  note.querySelector("p").textContent = attempt.note.replace(/\*+|^#+ /gm, "");
  document.activeElement?.blur();
  showResults();
}

function stopWatching() {
  watching = null;
  showText();
}

async function perform(name) {
  try {
    const from = state;
    if (name === "reset") {
      state = await api("reset", {});
    } else {
      const result = await api("step", { name, player: 0 });
      state = result.state;
      const slides = result.changed && name in DELTAS && waiting === 1 && !stillness.matches;
      if (slides) await animate(from, name);
    }
    showText();
  } catch (error) {
    message.textContent = `The game server did not answer (${error.message}). Is it still running?`;
    message.dataset.status = "lost";
  }
}

/** Run actions one at a time, in the order they were pressed. */
function act(name) {
  note.hidden = true;
  waiting += 1;
  queue = queue.then(() => perform(name)).finally(() => (waiting -= 1));
}

function resize() {
  const [columns, rows] = [state.grid[0].length, state.grid.length];
  const size = Math.min(MAX_TILE, canvas.parentElement.clientWidth / columns, Math.max(200, innerHeight - OTHER_ROWS) / rows);
  tile = Math.max(1, Math.floor(size * devicePixelRatio));
  canvas.width = columns * tile;
  canvas.height = rows * tile;
  canvas.style.width = `${canvas.width / devicePixelRatio}px`;
}

function listen() {
  addEventListener("resize", resize);
  addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (watching) {
      event.preventDefault();
      stopWatching();
      return;
    }
    const name = KEYS[event.key] ?? KEYS[event.key.toLowerCase()];
    if (!name) return;
    event.preventDefault();
    if (!event.repeat || waiting === 0) act(name);
  });
  canvas.addEventListener("click", (event) => {
    if (watching) {
      stopWatching();
      return;
    }
    const box = canvas.getBoundingClientRect();
    const column = Math.floor(((event.clientX - box.left) / box.width) * state.grid[0].length);
    const row = Math.floor(((event.clientY - box.top) / box.height) * state.grid.length);
    const [x, y] = state.players[0];
    const step = Object.entries(DELTAS).find(([, [dx, dy]]) => x + dx === column && y + dy === row);
    if (step) act(step[0]);
  });
  for (const [id, name] of [["#undo", "undo"], ["#restart", "reset"]]) {
    document.querySelector(id).addEventListener("click", () => (watching ? stopWatching() : act(name)));
  }
}

try {
  [sprites, state, attempts] = await Promise.all([loadSprites("assets/"), api("state"), api("attempts")]);
  resize();
  showText();
  listen();
  requestAnimationFrame(draw);
} catch (error) {
  message.textContent = `The game could not start: ${error.message}`;
}
