// Draws one state of HUSH. Holds no rules and needs no pictures: everything here is drawn by code.

const INK = {
  waterTop: "#1c6f86", waterDeep: "#0a2a48", rock: [9, 19, 28], rim: [104, 190, 196], rubble: [66, 48, 40],
  rubbleRim: [176, 122, 84], sub: "#ffc93d", subDark: "#a8621a", beast: "#2a0a24", beastRim: "#c22a66",
  glow: "#ff3b6b", diver: "#b9ffd8", exit: "#a5ecff", decoy: "#ffae2b", text: "#d9f3f5", quiet: "#7fa3ab",
};
const SOUND_COLOURS = { engine: "#4fe3d2", ping: "#8ff4ff", decoy: "#ffae2b", winch: "#ff7b4a", bump: "#ffffff", vent: "#ff9d5c" };
export const STATION_COLOURS = { sonar: "#8ff4ff", chart: "#b8f06a", engine: "#ffae2b", helm: "#ff8fc0" };
const STATIONS = ["sonar", "chart", "engine", "helm"];
const BANNERS = { won: "ESCAPED", sunk: "SUNK", no_air: "OUT OF AIR" };
const ROUNDS = 22;
const TAU = Math.PI * 2;

/** Part of the environment contract. HUSH has no sprites. */
export async function loadSprites() {
  return {};
}

const clamp = (v, low = 0, high = 1) => Math.min(high, Math.max(low, v));
const smooth = (v) => v * v * (3 - 2 * v);
const part = (t, from, to) => smooth(clamp((t - from) / (to - from)));
const rgba = (hex, alpha) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
};

function hash(x, y) {
  let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

function noise(x, y) {
  const [cx, cy] = [Math.floor(x), Math.floor(y)];
  const [fx, fy] = [smooth(x - cx), smooth(y - cy)];
  const top = hash(cx, cy) * (1 - fx) + hash(cx + 1, cy) * fx;
  const low = hash(cx, cy + 1) * (1 - fx) + hash(cx + 1, cy + 1) * fx;
  return top * (1 - fy) + low * fy;
}

function layer(width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width));
  canvas.height = Math.max(1, Math.round(height));
  return canvas;
}

const rocks = new Map();

/** The cave walls, once per map and size: cells melted together, roughened, and lit along their edges. */
function rockLayer(solid, fallen, tile) {
  const key = `${tile}|${solid.join("")}|${fallen.join("")}`;
  if (rocks.has(key)) return rocks.get(key);
  const [columns, rows] = [solid[0].length, solid.length];
  const detail = Math.max(6, Math.round(tile / 3));
  const canvas = layer(columns * detail, rows * detail);
  const ctx = canvas.getContext("2d");
  const picture = ctx.createImageData(canvas.width, canvas.height);
  const at = (map, x, y) => (map[clamp(y, 0, rows - 1)][clamp(x, 0, columns - 1)] === "#" ? 1 : 0);
  const blend = (map, x, y) => {
    const [cx, cy] = [Math.floor(x - 0.5), Math.floor(y - 0.5)];
    const [fx, fy] = [smooth(x - 0.5 - cx), smooth(y - 0.5 - cy)];
    const top = at(map, cx, cy) * (1 - fx) + at(map, cx + 1, cy) * fx;
    return top * (1 - fy) + (at(map, cx, cy + 1) * (1 - fx) + at(map, cx + 1, cy + 1) * fx) * fy;
  };
  for (let py = 0; py < canvas.height; py++) {
    for (let px = 0; px < canvas.width; px++) {
      const [x, y] = [(px + 0.5) / detail, (py + 0.5) / detail];
      const rough = (noise(x * 2.3, y * 2.3) - 0.5) * 0.3 + (noise(x * 7, y * 7) - 0.5) * 0.16;
      const depth = blend(solid, x, y) + rough - 0.5;
      const alpha = clamp(depth * detail * 0.7 + 0.5);
      if (alpha === 0) continue;
      const rubble = clamp(blend(fallen, x, y) * 2.4 - 0.5);
      const rim = Math.exp(-Math.max(0, depth) * 8);
      const strata = 0.72 + 0.4 * noise(x * 0.8, y * 4.5) + 0.2 * noise(x * 9, y * 9);
      const crack = rubble * (Math.abs(noise(x * 3.4 + 40, y * 3.4) - 0.5) < 0.045 ? 0.35 : 1) + (1 - rubble);
      const i = (py * canvas.width + px) * 4;
      for (let c = 0; c < 3; c++) {
        const body = INK.rock[c] * (1 - rubble) + INK.rubble[c] * rubble;
        const edge = INK.rim[c] * (1 - rubble) + INK.rubbleRim[c] * rubble;
        picture.data[i + c] = (body * strata * (1 - rim) + edge * rim * (0.55 + 0.5 * strata)) * crack;
      }
      picture.data[i + 3] = alpha * 255;
    }
  }
  ctx.putImageData(picture, 0, 0);
  if (rocks.size > 24) rocks.clear();
  rocks.set(key, canvas);
  return canvas;
}

function glow(ctx, x, y, radius, colour, strength) {
  if (strength <= 0 || radius <= 0) return;
  const light = ctx.createRadialGradient(x, y, 0, x, y, radius);
  light.addColorStop(0, rgba(colour, strength));
  light.addColorStop(0.35, rgba(colour, strength * 0.42));
  light.addColorStop(1, rgba(colour, 0));
  ctx.fillStyle = light;
  ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
}

/** A point `amount` (0 to 1) of the way along a list of cells, in cell units. */
function along(path, amount) {
  const place = clamp(amount) * (path.length - 1);
  const i = Math.min(Math.floor(place), path.length - 2);
  if (path.length < 2) return [path[0][0] + 0.5, path[0][1] + 0.5, 0, 0];
  const [a, b] = [path[i], path[i + 1]];
  const f = place - i;
  return [a[0] + (b[0] - a[0]) * f + 0.5, a[1] + (b[1] - a[1]) * f + 0.5, b[0] - a[0], b[1] - a[1]];
}

/** Embers rise from a crack in the floor, and a fountain of them when it roars. */
function drawVent(ctx, T, [x, y], clock, roaring) {
  const [cx, floor] = [(x + 0.5) * T, (y + 0.98) * T];
  glow(ctx, cx, floor, T * (roaring ? 1.6 : 0.6), SOUND_COLOURS.vent, roaring ? 0.9 : 0.55);
  for (let i = 0; i < (roaring ? 40 : 7); i++) {
    const age = (clock * (roaring ? 1.6 : 0.35) + hash(i, x + y)) % 1;
    const drift = (hash(i, 9) - 0.5) * T * (roaring ? 1.6 : 0.5) * age + Math.sin(clock * 3 + i) * T * 0.05;
    ctx.fillStyle = rgba(i % 3 ? SOUND_COLOURS.vent : "#ffe3b0", (1 - age) * 0.8);
    ctx.beginPath();
    ctx.arc(cx + drift, floor - age * T * (roaring ? 2.2 : 0.9), T * (0.03 + 0.05 * hash(i, 4)), 0, TAU);
    ctx.fill();
  }
}

/** How far a sound carries is counted in steps, so its front is a diamond. */
function wave(ctx, T, [x, y], loudness, colour, amount) {
  const [cx, cy] = [(x + 0.5) * T, (y + 0.5) * T];
  for (let i = 0; i < 3; i++) {
    const age = amount - i * 0.13;
    if (age <= 0 || age >= 1) continue;
    const reach = (loudness + 0.5) * T * (1 - (1 - age) ** 2);
    ctx.beginPath();
    ctx.moveTo(cx, cy - reach);
    ctx.lineTo(cx + reach, cy);
    ctx.lineTo(cx, cy + reach);
    ctx.lineTo(cx - reach, cy);
    ctx.closePath();
    ctx.lineJoin = "round";
    const fade = (1 - age) ** 1.1 * (1 - i * 0.28);
    ctx.strokeStyle = rgba(colour, 0.16 * fade);
    ctx.lineWidth = T * 0.3;
    ctx.stroke();
    ctx.strokeStyle = rgba(colour, 0.9 * fade);
    ctx.lineWidth = T * 0.045;
    ctx.stroke();
  }
}

function drawSub(ctx, T, x, y, facing, tilt, state, clock) {
  ctx.save();
  ctx.translate(x * T, (y + Math.sin(clock * 1.7) * 0.025) * T);
  ctx.scale(facing * T * 1.3, T * 1.3);
  ctx.rotate(tilt);
  const spin = Math.abs(Math.sin(clock * 14));
  ctx.fillStyle = INK.subDark;
  ctx.fillRect(-0.47, -0.13 * spin - 0.02, 0.05, 0.26 * spin + 0.04);
  ctx.beginPath();
  ctx.moveTo(-0.3, 0);
  ctx.lineTo(-0.44, -0.17);
  ctx.lineTo(-0.44, 0.17);
  ctx.fill();
  const hull = ctx.createLinearGradient(0, -0.22, 0, 0.22);
  hull.addColorStop(0, "#fff0b0");
  hull.addColorStop(0.35, INK.sub);
  hull.addColorStop(1, INK.subDark);
  ctx.fillStyle = hull;
  ctx.fillRect(-0.09, -0.32, 0.19, 0.16);
  ctx.fillRect(0.03, -0.41, 0.03, 0.1);
  ctx.beginPath();
  ctx.ellipse(0, 0, 0.4, 0.21, 0, 0, TAU);
  ctx.fill();
  STATIONS.forEach((station, i) => {
    const busy = state.station === station && state.status === "playing";
    ctx.beginPath();
    ctx.arc(-0.2 + i * 0.145, -0.01, busy ? 0.062 : 0.045, 0, TAU);
    ctx.fillStyle = busy ? "#ffffff" : STATION_COLOURS[station];
    ctx.fill();
    ctx.lineWidth = 0.022;
    ctx.strokeStyle = "#5b3410";
    ctx.stroke();
  });
  if (state.hull < 2) {
    ctx.beginPath();
    [[-0.3, -0.12], [-0.2, 0.03], [-0.1, -0.09], [-0.02, 0.09], [0.08, 0.0], [0.14, 0.15]].forEach(([a, b], i) =>
      i ? ctx.lineTo(a, b) : ctx.moveTo(a, b));
    ctx.strokeStyle = "#1a0408";
    ctx.lineWidth = 0.04;
    ctx.stroke();
  }
  ctx.restore();
}

/** The body: the last cells it swam through, up to the head, as a smooth weaving line from head to tail. */
function spine(state, amount, clock) {
  const moved = state.beast_path.length - 1;
  const kept = Math.max(1, state.trail.length - moved);
  const cells = state.trail.slice(0, kept);
  const head = moved > 0 ? along(state.beast_path, amount) : [state.beast[0] + 0.5, state.beast[1] + 0.5];
  if (moved > 0) cells.push(...state.beast_path.slice(1, 1 + Math.floor(clamp(amount) * moved)));
  const points = [...cells.map(([x, y]) => [x + 0.5, y + 0.5]), [head[0], head[1]]].reverse();
  const at = (i) => points[clamp(i, 0, points.length - 1)];
  const line = [];
  for (let i = 0; i < points.length - 1; i++) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    if (b[0] === c[0] && b[1] === c[1]) continue;
    for (let k = 0; k < 10; k++) {
      const f = k / 10;
      line.push([0, 1].map((n) => 0.5 * (2 * b[n] + (c[n] - a[n]) * f + (2 * a[n] - 5 * b[n] + 4 * c[n] - d[n]) * f * f
        + (3 * b[n] - a[n] - 3 * c[n] + d[n]) * f * f * f)));
    }
  }
  return line.map(([x, y], i) => {
    const next = line[Math.min(i + 1, line.length - 1)];
    const last = line[Math.max(i - 1, 0)];
    const size = Math.hypot(next[0] - last[0], next[1] - last[1]) || 1;
    const sway = Math.sin(i * 0.33 - clock * 5) * 0.11 * clamp(i / 14);
    return [x - ((next[1] - last[1]) / size) * sway, y + ((next[0] - last[0]) / size) * sway];
  });
}

function drawSleeper(ctx, T, [x, y], clock) {
  const breath = 1 + Math.sin(clock * 1.3) * 0.035;
  ctx.save();
  ctx.translate((x + 0.5) * T, (y + 0.52) * T);
  ctx.scale(T * 1.25 * breath, T * 1.1 * breath);
  for (let i = 90; i >= 0; i--) {
    const turn = i * 0.115;
    const reach = 0.07 + i * 0.0044;
    const [bx, by] = [Math.cos(turn) * reach, Math.sin(turn) * reach];
    ctx.beginPath();
    ctx.arc(bx, by, 0.115 - Math.abs(i - 40) * 0.0008, 0, TAU);
    ctx.fillStyle = i % 9 === 0 ? INK.beastRim : INK.beast;
    ctx.fill();
  }
  for (let i = 4; i < 90; i += 9) {
    const turn = i * 0.115;
    const reach = 0.07 + i * 0.0044;
    ctx.beginPath();
    ctx.arc(Math.cos(turn) * reach, Math.sin(turn) * reach, 0.022, 0, TAU);
    ctx.fillStyle = rgba(INK.glow, 0.45 + 0.35 * Math.sin(clock * 1.3 + i));
    ctx.fill();
  }
  ctx.restore();
}

function drawBeast(ctx, T, state, amount, clock) {
  if (state.mood === "asleep" || state.trail.length < 2) {
    drawSleeper(ctx, T, state.beast, clock);
    return [state.beast[0] + 0.5, state.beast[1] + 0.5];
  }
  const line = spine(state, amount, clock);
  if (!line.length) {
    // It has not left the lair yet, so there is no body to stretch out.
    const from = state.beast_path[0] ?? state.beast;
    drawSleeper(ctx, T, from, clock);
    return [from[0] + 0.5, from[1] + 0.5];
  }
  const girth = (i) => 0.06 + 0.29 * (1 - i / line.length) ** 0.7 * clamp(0.75 + i / 24);
  const body = (grow, colour) => {
    ctx.fillStyle = colour;
    for (let i = line.length - 1; i >= 0; i--) {
      ctx.beginPath();
      ctx.arc(line[i][0] * T, line[i][1] * T, (girth(i) + grow) * T, 0, TAU);
      ctx.fill();
    }
  };
  body(0.03, INK.beastRim);
  body(0, INK.beast);
  for (let i = 8; i < line.length - 2; i += 6) {
    const pulse = 0.5 + 0.5 * Math.sin(clock * 6 - i * 0.35);
    glow(ctx, line[i][0] * T, line[i][1] * T, T * 0.17, INK.glow, 0.35 + 0.6 * pulse);
  }
  const [hx, hy] = line[0];
  const neck = line[Math.min(6, line.length - 1)];
  const chewing = state.mood === "stunned";
  const angry = state.mood === "hunting";
  const jaw = chewing ? 0.25 + 0.25 * Math.abs(Math.sin(clock * 7)) : angry ? 0.5 + 0.08 * Math.sin(clock * 9) : 0.2;
  ctx.save();
  ctx.translate(hx * T, hy * T);
  ctx.scale(T * 1.7, T * 1.7);
  ctx.rotate(Math.atan2(hy - neck[1], hx - neck[0]));
  for (const side of [-1, 1]) {
    ctx.save();
    ctx.scale(1, side);
    ctx.rotate(-jaw);
    ctx.beginPath();
    ctx.moveTo(-0.22, 0);
    ctx.quadraticCurveTo(-0.08, -0.33, 0.24, -0.2);
    ctx.quadraticCurveTo(0.44, -0.13, 0.47, 0);
    ctx.lineTo(-0.1, 0.03);
    ctx.fillStyle = INK.beast;
    ctx.fill();
    ctx.strokeStyle = INK.beastRim;
    ctx.lineWidth = 0.03;
    ctx.stroke();
    ctx.fillStyle = "#ffe9e2";
    for (let i = 0; i < 6; i++) {
      const x = 0.02 + i * 0.078;
      ctx.beginPath();
      ctx.moveTo(x, -0.01);
      ctx.lineTo(x + 0.055, -0.01);
      ctx.lineTo(x + 0.035, i % 2 ? 0.08 : 0.13);
      ctx.fill();
    }
    ctx.restore();
  }
  ctx.restore();
  return [hx, hy];
}

function drawDiver(ctx, T, [x, y], clock) {
  const bob = Math.sin(clock * 2 + x) * 0.04;
  ctx.save();
  ctx.translate((x + 0.5) * T, (y + 0.5 + bob) * T);
  ctx.scale(T, T);
  ctx.strokeStyle = "#35705f";
  ctx.lineCap = "round";
  ctx.lineWidth = 0.075;
  const kick = Math.sin(clock * 4 + x) * 0.05;
  for (const [ax, ay, bx, by] of [[0, 0.06, -0.09 - kick, 0.3], [0, 0.06, 0.09 + kick, 0.3], [0, -0.04, -0.17, -0.17 - kick], [0, -0.04, 0.17, 0.05]]) {
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
    ctx.stroke();
  }
  ctx.lineWidth = 0.15;
  ctx.beginPath();
  ctx.moveTo(0, -0.03);
  ctx.lineTo(0, 0.08);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(0, -0.17, 0.115, 0, TAU);
  ctx.fillStyle = "#e6b04c";
  ctx.fill();
  ctx.beginPath();
  ctx.arc(0.01, -0.17, 0.07, 0, TAU);
  ctx.fillStyle = INK.diver;
  ctx.fill();
  ctx.restore();
}

function drawDecoy(ctx, T, [x, y], clock) {
  ctx.save();
  ctx.translate((x + 0.5) * T, (y + 0.5) * T);
  ctx.scale(T, T);
  ctx.rotate(Math.sin(clock * 18) * 0.25);
  ctx.fillStyle = INK.decoy;
  ctx.beginPath();
  ctx.ellipse(0, 0, 0.17, 0.12, 0, 0, TAU);
  ctx.fill();
  ctx.fillStyle = "#fff3cf";
  ctx.fillRect(-0.03, -0.24, 0.06, 0.14);
  ctx.restore();
}

function drawHud(ctx, T, columns, rows, state) {
  const size = T * 0.36;
  const y = T * 0.5;
  ctx.textBaseline = "middle";
  ctx.font = `600 ${size}px ui-monospace, "DejaVu Sans Mono", Menlo, Consolas, monospace`;
  let x = T * 0.55;
  const say = (text, colour) => {
    ctx.fillStyle = colour;
    ctx.fillText(text, x, y);
    x += ctx.measureText(text).width;
  };
  ctx.fillStyle = "rgba(1, 7, 13, 0.72)";
  ctx.fillRect(0, 0, columns * T, T * 0.96);
  const bar = (label, value, full, colour) => {
    say(`${label} `, INK.quiet);
    const step = (T * 0.115 * 22) / full;
    for (let i = 0; i < full; i++) {
      ctx.fillStyle = i < value ? colour : "rgba(127, 163, 171, 0.18)";
      ctx.fillRect(x, y - size * 0.42, step * 0.72, size * 0.8);
      x += step;
    }
    x += T * 0.5;
  };
  bar("AIR", state.air, ROUNDS, state.air <= 5 ? INK.glow : INK.exit);
  bar("BATTERY", state.battery, 20, state.battery <= 4 ? INK.glow : STATION_COLOURS.chart);
  bar("HULL", state.hull, 2, state.hull < 2 ? INK.glow : INK.sub);
  if (!state.vents) bar("DECOYS", state.decoys, 3, INK.decoy);
  bar("DIVERS", state.rescued, state.all_divers.length, INK.diver);
  const label = `ROUND ${Math.min(ROUNDS, state.round - (state.status === "playing" ? 0 : 1))}`;
  ctx.fillStyle = INK.text;
  ctx.textAlign = "right";
  ctx.fillText(label, (columns - 0.5) * T, y);
  ctx.textAlign = "left";
}

function banner(ctx, T, columns, rows, state, amount) {
  const text = BANNERS[state.outcome];
  if (!text || amount <= 0) return;
  const [cx, cy] = [(columns * T) / 2, (rows * T) / 2];
  const won = state.outcome === "won";
  ctx.save();
  ctx.globalAlpha = amount;
  const shade = ctx.createLinearGradient(0, cy - T * 2.4, 0, cy + T * 2.4);
  shade.addColorStop(0, "rgba(1, 6, 12, 0)");
  shade.addColorStop(0.5, "rgba(1, 6, 12, 0.86)");
  shade.addColorStop(1, "rgba(1, 6, 12, 0)");
  ctx.fillStyle = shade;
  ctx.fillRect(0, cy - T * 2.4, columns * T, T * 4.8);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `800 ${T * 1.7}px system-ui, "Inter", sans-serif`;
  ctx.letterSpacing = `${T * 0.35}px`;
  ctx.shadowColor = won ? INK.exit : INK.glow;
  ctx.shadowBlur = T * 0.7;
  ctx.fillStyle = won ? "#effdff" : "#ffd9df";
  ctx.fillText(text, cx + T * 0.17, cy);
  ctx.restore();
}

/** How far a sound would carry if it were made: a filled diamond, so nobody has to count steps. */
function drawReach(ctx, T, { at, loudness, source }, clock) {
  const [cx, cy] = [(at[0] + 0.5) * T, (at[1] + 0.5) * T];
  const reach = (loudness + 0.5) * T;
  ctx.beginPath();
  ctx.moveTo(cx, cy - reach);
  ctx.lineTo(cx + reach, cy);
  ctx.lineTo(cx, cy + reach);
  ctx.lineTo(cx - reach, cy);
  ctx.closePath();
  ctx.fillStyle = rgba(SOUND_COLOURS[source], 0.05);
  ctx.fill();
  ctx.strokeStyle = rgba(SOUND_COLOURS[source], 0.55);
  ctx.lineWidth = T * 0.05;
  ctx.setLineDash([T * 0.3, T * 0.2]);
  ctx.lineDashOffset = -clock * T * 0.4;
  ctx.stroke();
  ctx.setLineDash([]);
}

/** A step that cannot be taken: the course knocks against the rock, in red. `age` runs from 0 to 1. */
function drawRefusal(ctx, T, { from, to, age }) {
  const knock = 0.5 + 0.12 * Math.sin(age * Math.PI * 5) * (1 - age);
  const end = [0, 1].map((n) => (from[n] + (to[n] - from[n]) * knock + 0.5) * T);
  ctx.save();
  ctx.globalAlpha = 1 - age ** 3;
  ctx.strokeStyle = INK.glow;
  ctx.lineWidth = T * 0.12;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo((from[0] + 0.5) * T, (from[1] + 0.5) * T);
  ctx.lineTo(...end);
  ctx.stroke();
  const size = T * 0.17;
  ctx.beginPath();
  ctx.moveTo(end[0] - size, end[1] - size);
  ctx.lineTo(end[0] + size, end[1] + size);
  ctx.moveTo(end[0] + size, end[1] - size);
  ctx.lineTo(end[0] - size, end[1] + size);
  ctx.stroke();
  ctx.restore();
}

/** Which of the rocks fell after the chart was drawn. */
function rubbleOf(grid, chart) {
  return grid.map((row, y) => [...row].map((c, x) => (c === "#" && chart[y][x] !== "#" ? "#" : ".")).join(""));
}

/**
 * Draw `state` (the shape of `HushEnv.state()`) from the canvas origin.
 *
 * `tile` is the size of a cell in canvas pixels and `frame` counts idle frames of 0.3 seconds. Callers that
 * animate pass `clock` in seconds, and `t` from 0 to 1 while the last round plays out: the submarine moves,
 * the sounds spread, the beast answers. `crew` hides what the crew cannot know:
 * `{ rocks: [rows], fallen: [rows], beast: { at: [x, y], age } | null }`. `reach` lists sounds not made yet, as
 * `{ at, loudness, source }`, to show who would hear them. `refused` is a step into rock, as `{ from, to, age }`.
 */
export function drawState(ctx, state, sprites, { tile = 96, frame = 0, clock = frame * 0.3, t = 1, crew = null, course = [], reach = [], refused = null, hud = true } = {}) {
  const T = tile;
  const [columns, rows] = [state.grid[0].length, state.grid.length];
  const [width, height] = [columns * T, rows * T];
  const moved = state.sub_path.length > 1;
  const [sx, sy] = moved ? along(state.sub_path, part(t, 0, 0.42)) : [state.sub[0] + 0.5, state.sub[1] + 0.5];
  const steps = state.sub_path.map((c, i) => (i ? c[0] - state.sub_path[i - 1][0] : 0));
  const facing = steps.findLast((d) => d !== 0) ?? 1;
  const bitten = state.events.includes("bite");
  const hunt = part(t, 0.55, 1);
  const spread = clamp((t - 0.36) / 0.6);

  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, width, height);
  ctx.clip();
  if (bitten && t > 0.9 && t < 1) ctx.translate(Math.sin(clock * 90) * T * 0.12, Math.cos(clock * 77) * T * 0.1);

  const water = ctx.createLinearGradient(0, 0, 0, height);
  water.addColorStop(0, INK.waterTop);
  water.addColorStop(1, INK.waterDeep);
  ctx.fillStyle = water;
  ctx.fillRect(0, 0, width, height);
  for (let i = 0; i < 150; i++) {
    const depth = 0.3 + hash(i, 5) * 0.7;
    const x = (hash(i, 1) * columns + Math.sin(clock * 0.4 + i) * 0.25 + columns) % columns;
    const y = (hash(i, 2) * rows + clock * 0.13 * depth) % rows;
    ctx.fillStyle = `rgba(170, 225, 232, ${0.12 + 0.3 * depth * hash(i, 3)})`;
    ctx.beginPath();
    ctx.arc(x * T, y * T, T * 0.022 * depth + 0.4, 0, TAU);
    ctx.fill();
  }

  // Everything that a lamp can fall on.
  const taken = state.sub_path.slice(1).filter((c) => state.all_divers.some((d) => d[0] === c[0] && d[1] === c[1]));
  const waiting = [...state.divers, ...(state.events.includes("rescue") && t < 0.36 ? taken.filter((c) => !state.divers.some((d) => d[0] === c[0] && d[1] === c[1])) : [])];
  waiting.forEach((cell) => drawDiver(ctx, T, cell, clock));
  const solid = crew ? crew.rocks : state.grid;
  const fallen = crew ? crew.fallen : rubbleOf(state.grid, state.chart);
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(rockLayer(solid, fallen, T), 0, 0, width, height);

  // Darkness: a dim copy of the scene, and light only where something shines.
  const dark = layer(width / 4, height / 4);
  const light = dark.getContext("2d");
  light.scale(0.25, 0.25);
  light.fillStyle = crew ? "rgb(96, 114, 126)" : "rgb(112, 130, 142)";
  light.fillRect(0, 0, width, height);
  light.globalCompositeOperation = "lighter";
  glow(light, sx * T, sy * T, T * 4.6, "#fff0c4", 0.95);
  glow(light, (sx + facing * 1.6) * T, sy * T, T * 3, "#fff0c4", 0.6);
  waiting.forEach(([x, y]) => glow(light, (x + 0.5) * T, (y + 0.5) * T, T * 1.9, INK.diver, 0.7));
  glow(light, (state.exit[0] + 1) * T, (state.exit[1] + 0.5) * T, T * 5, INK.exit, 0.95);
  if (!crew) {
    const [bx, by] = along(state.beast_path.length > 1 ? state.beast_path : [state.beast, state.beast], hunt);
    glow(light, bx * T, by * T, T * 3.2, INK.glow, state.mood === "asleep" ? 0.35 : 0.8);
  }
  const roaring = state.sounds.some((sound) => sound.source === "vent") && t < 1;
  for (const [x, y] of state.vents ?? []) glow(light, (x + 0.5) * T, (y + 0.7) * T, T * (roaring ? 4 : 2), SOUND_COLOURS.vent, roaring ? 1 : 0.5);
  if (state.decoy) glow(light, (state.decoy[0] + 0.5) * T, (state.decoy[1] + 0.5) * T, T * 3.4, INK.decoy, 0.8);
  ctx.globalCompositeOperation = "multiply";
  ctx.drawImage(dark, 0, 0, width, height);
  ctx.globalCompositeOperation = "lighter";
  glow(ctx, (state.exit[0] + 1.1) * T, (state.exit[1] + 0.5) * T, T * (3 + 0.2 * Math.sin(clock)), INK.exit, 0.75);
  waiting.forEach(([x, y]) => {
    const blink = 0.35 + 0.4 * Math.max(0, Math.sin(clock * 3 + x)) ** 3;
    glow(ctx, (x + 0.5) * T, (y + 0.33) * T, T * 0.9, INK.diver, blink);
  });
  const beam = ctx.createLinearGradient(sx * T, 0, (sx + facing * 3.2) * T, 0);
  beam.addColorStop(0, "rgba(255, 240, 190, 0.4)");
  beam.addColorStop(1, "rgba(255, 240, 190, 0)");
  ctx.fillStyle = beam;
  ctx.beginPath();
  ctx.moveTo((sx + facing * 0.32) * T, (sy - 0.05) * T);
  ctx.lineTo((sx + facing * 3.2) * T, (sy - 0.75) * T);
  ctx.lineTo((sx + facing * 3.2) * T, (sy + 0.75) * T);
  ctx.lineTo((sx + facing * 0.32) * T, (sy + 0.06) * T);
  ctx.fill();
  glow(ctx, sx * T, sy * T, T * 1.3, INK.sub, 0.32);

  for (const cell of state.vents ?? []) drawVent(ctx, T, cell, clock, roaring);

  // Sounds. Fresh ones spread with `t`; a decoy that still rings and a ping just sent go on with the clock.
  if (t < 1) {
    for (const { source, at, loudness } of state.sounds) {
      const early = ["ping", "decoy", "vent"].includes(source);
      wave(ctx, T, at, loudness, SOUND_COLOURS[source], early ? clamp(t / 0.6) : spread);
    }
  } else {
    const beat = (clock * 0.55) % 1;
    if (state.pinged) wave(ctx, T, state.sub, 10, SOUND_COLOURS.ping, beat);
    if (state.decoy) wave(ctx, T, state.decoy, 16, SOUND_COLOURS.decoy, (beat + 0.4) % 1);
  }
  ctx.globalCompositeOperation = "source-over";

  reach.forEach((sound) => drawReach(ctx, T, sound, clock));
  if (state.decoy) drawDecoy(ctx, T, state.decoy, clock);
  if (!crew) {
    if (state.target && state.mood === "hunting") {
      const [x, y] = [(state.target[0] + 0.5) * T, (state.target[1] + 0.5) * T];
      ctx.strokeStyle = rgba(INK.glow, 0.75);
      ctx.lineWidth = T * 0.05;
      ctx.setLineDash([T * 0.16, T * 0.12]);
      ctx.beginPath();
      ctx.arc(x, y, T * (0.52 + 0.05 * Math.sin(clock * 5)), clock, clock + TAU);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    const [hx, hy] = drawBeast(ctx, T, state, hunt, clock);
    ctx.globalCompositeOperation = "lighter";
    glow(ctx, hx * T, hy * T, T * 1.5, INK.glow, state.mood === "asleep" ? 0.16 : 0.42);
    ctx.globalCompositeOperation = "source-over";
  } else if (crew.beast) {
    const [x, y] = [(crew.beast.at[0] + 0.5) * T, (crew.beast.at[1] + 0.5) * T];
    const fade = Math.max(0.25, 1 - crew.beast.age * 0.3);
    ctx.globalCompositeOperation = "lighter";
    glow(ctx, x, y, T * 1.3, INK.glow, (0.6 + 0.25 * Math.sin(clock * 4)) * fade);
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = rgba("#ffd9df", fade);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `700 ${T * 0.5}px system-ui, sans-serif`;
    ctx.fillText(crew.beast.age ? "?" : "!", x, y);
    ctx.textAlign = "left";
  }
  if (course.length) {
    ctx.strokeStyle = STATION_COLOURS.helm;
    ctx.lineWidth = T * 0.08;
    ctx.lineJoin = "round";
    ctx.setLineDash([T * 0.14, T * 0.14]);
    ctx.lineDashOffset = -clock * T;
    ctx.beginPath();
    ctx.moveTo(sx * T, sy * T);
    course.forEach(([x, y]) => ctx.lineTo((x + 0.5) * T, (y + 0.5) * T));
    ctx.stroke();
    ctx.setLineDash([]);
    const [x, y] = course.at(-1);
    ctx.beginPath();
    ctx.arc((x + 0.5) * T, (y + 0.5) * T, T * 0.16, 0, TAU);
    ctx.fillStyle = STATION_COLOURS.helm;
    ctx.fill();
  }
  if (refused) drawRefusal(ctx, T, refused);
  const tilt = moved && t < 0.42 ? clamp(along(state.sub_path, part(t, 0, 0.42))[3], -1, 1) * 0.35 : 0;
  drawSub(ctx, T, sx, sy, facing, tilt, state, clock);

  const edge = ctx.createRadialGradient(width / 2, height / 2, height * 0.45, width / 2, height / 2, width * 0.62);
  edge.addColorStop(0, "rgba(0, 3, 8, 0)");
  edge.addColorStop(1, "rgba(0, 3, 8, 0.7)");
  ctx.fillStyle = edge;
  ctx.fillRect(0, 0, width, height);
  if (bitten && t > 0.86) {
    ctx.fillStyle = rgba(INK.glow, t < 1 ? 0.55 * (1 - Math.abs(t - 0.95) * 8) : 0.1);
    ctx.fillRect(-T, -T, width + 2 * T, height + 2 * T);
  }
  if (hud) drawHud(ctx, T, columns, rows, state);
  banner(ctx, T, columns, rows, state, state.status === "playing" ? 0 : part(t, 0.8, 1));
  ctx.restore();
}
