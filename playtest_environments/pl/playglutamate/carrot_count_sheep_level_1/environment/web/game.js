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
const result = document.querySelector("#result");
const playtestNote = document.querySelector("#playtest-note");
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

let sprites;
let state;
let tile = MAX_TILE;
let slide = null; // { from, direction, start, done } while a move animates
let attempts = null; // { shortest, models } once loaded; the game works without it
let watching = null; // { attempt, start } while a posted attempt plays on the board
let queue = Promise.resolve();
let waiting = 0;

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

/** The state of the watched attempt at this moment. Returns to the player's own board when it is over. */
function watched(now) {
  const { attempt, start } = watching;
  const last = attempt.states.length - 1;
  const step = Math.min(last, Math.max(0, Math.floor((now - start) / WATCH_STEP_MS)));
  moves.textContent = `Moves: ${step} of ${last}`;
  if (now - start > last * WATCH_STEP_MS + WATCH_END_MS) stopWatching();
  return attempt.states[step];
}

function watch(attempt) {
  watching = { attempt, start: performance.now() };
  result.hidden = true;
  message.textContent = `Watching every try of ${attempt.model}. Press a key or tap the board to stop.`;
  message.dataset.status = "playing";
  playtestNote.hidden = false;
  playtestNote.querySelector("h2").textContent = `What ${attempt.model} wrote about the level`;
  playtestNote.querySelector("p").textContent = attempt.note.replace(/\*+|^#+ /gm, "");
}

function stopWatching() {
  watching = null;
  showText();
  result.hidden = false;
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
  const best = attempts?.models[0]?.moves;
  moves.textContent = `Moves: ${state.moves}${best ? `, best model's winning try: ${best}` : ""}`;
  const sheep = state.sheep.map(([x, y, value]) => `sheep ${value} at column ${x + 1}, row ${y + 1}`);
  const [x, y] = state.players[0];
  canvas.setAttribute("aria-label", [`Carrot at column ${x + 1}, row ${y + 1}`, ...sheep].join("; "));
}

/** After a win: your moves beside the shortest solution and what each model needed. */
function showResult() {
  const won = state.status === "won";
  const opening = won && result.hidden;
  result.hidden = !won;
  if (!opening) return;
  const models = attempts?.models ?? [];
  const beaten = models.filter((entry) => state.moves < entry.moves).length;
  const perfect = attempts?.shortest && state.moves <= attempts.shortest;
  let title = `You won in ${state.moves} moves!`;
  if (perfect) title = `${state.moves} moves: nobody can do better!`;
  else if (beaten) title = beaten === models.length ? "You beat every model!" : `You beat ${beaten} of ${models.length} models!`;
  document.querySelector("#result-title").textContent = title;
  const rows = [{ name: "You", moves: state.moves, you: true }];
  if (attempts?.shortest) rows.push({ name: "Shortest possible", moves: attempts.shortest });
  rows.push(...models.map((entry) => ({ name: entry.model, moves: entry.moves, attempt: entry })));
  rows.sort((a, b) => a.moves - b.moves); // You are first in the list, so you win ties.
  const most = Math.max(...rows.map((row) => row.moves));
  const items = rows.map((row) => {
    const item = document.createElement("li");
    item.classList.toggle("you", Boolean(row.you));
    item.style.setProperty("--length", `${(100 * row.moves) / most}%`);
    for (const text of [row.name, row.moves]) item.append(Object.assign(document.createElement("span"), { textContent: text }));
    if (row.attempt) {
      const button = Object.assign(document.createElement("button"), { type: "button", textContent: "Watch" });
      button.setAttribute("aria-label", `Watch ${row.name}`);
      button.addEventListener("click", () => watch(row.attempt));
      item.append(button);
    }
    return item;
  });
  document.querySelector("#ranking").replaceChildren(...items);
  const tries = models.map((entry) => entry.tries);
  const note = document.querySelector("#result-note");
  note.hidden = !models.length;
  const [low, high] = [Math.min(...tries), Math.max(...tries)];
  note.textContent = `Moves in the winning try. Nobody told the models the rules, and they needed ${
    low === high ? low : `${low} to ${high}`} ${high === 1 ? "try" : "tries"}.`;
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
    showResult();
  } catch (error) {
    message.textContent = `The game server did not answer (${error.message}). Is it still running?`;
    message.dataset.status = "lost";
  }
}

/** Run actions one at a time, in the order they were pressed. */
function act(name) {
  playtestNote.hidden = true;
  waiting += 1;
  queue = queue.then(() => perform(name)).finally(() => (waiting -= 1));
}

/** Say whose level this is, and which sheep it wants. A file without a title line keeps the page's own. */
function introduce({ title, by }) {
  if (title) {
    document.title = `${title}, Carrot Count Sheep`;
    document.querySelector("#title").textContent = by ? `${title}, by ${by}` : title;
  }
  const order = Array.from({ length: state.countdown }, (_, i) => state.countdown - i);
  document.querySelector("#order").textContent = order.join(", ");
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
  for (const [id, name] of [["#undo", "undo"], ["#restart", "reset"], ["#again", "reset"]]) {
    document.querySelector(id).addEventListener("click", () => (watching ? stopWatching() : act(name)));
  }
}

try {
  [sprites, state] = await Promise.all([loadSprites("assets/"), api("state")]);
  attempts = await api("attempts").catch(() => null);
  introduce(await api("level"));
  resize();
  showText();
  showResult();
  listen();
  requestAnimationFrame(draw);
} catch (error) {
  message.textContent = `The game could not start: ${error.message}`;
}
