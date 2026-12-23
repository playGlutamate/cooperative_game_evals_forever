// The instruments. Each draws only what the server sent to this station, which is all that this station may know.

const TAU = Math.PI * 2;
const SONAR = "#8ff4ff";
const HELM = "#ff8fc0";
const DELTAS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const BEARINGS = {
  "to the right": 0, "below and to the right": 45, below: 90, "below and to the left": 135, "to the left": 180,
  "above and to the left": 225, above: 270, "above and to the right": 315,
};
const SONAR_RANGE = 14; // cells from the middle to the rim
const HELM_RANGE = 2.3; // cells from the middle to the rim, unless the course is longer

function dial(ctx, size, colour) {
  ctx.clearRect(0, 0, size, size);
  const depth = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  depth.addColorStop(0, "#0c3344");
  depth.addColorStop(1, "#041019");
  ctx.fillStyle = depth;
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, size / 2 - 2, 0, TAU);
  ctx.fill();
  ctx.save();
  ctx.clip();
  return () => {
    ctx.restore();
    ctx.strokeStyle = colour;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(size / 2, size / 2, size / 2 - 2, 0, TAU);
    ctx.stroke();
  };
}

export function drawSonar(ctx, size, screen, clock) {
  const middle = size / 2;
  const cell = middle / SONAR_RANGE;
  const close = dial(ctx, size, SONAR);
  if (screen.echo) {
    const reach = (screen.echo.length - 1) / 2;
    screen.echo.forEach((row, y) => [...row].forEach((mark, x) => {
      ctx.fillStyle = mark === "#" ? "rgba(143, 244, 255, 0.6)" : "rgba(143, 244, 255, 0.1)";
      ctx.fillRect(middle + (x - reach - 0.5) * cell + 0.5, middle + (y - reach - 0.5) * cell + 0.5, cell - 1, cell - 1);
    }));
  }
  ctx.strokeStyle = "rgba(143, 244, 255, 0.22)";
  ctx.lineWidth = 1;
  for (const steps of [4, 8, 12]) {
    ctx.beginPath();
    ctx.arc(middle, middle, steps * cell, 0, TAU);
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.moveTo(middle, 0);
  ctx.lineTo(middle, size);
  ctx.moveTo(0, middle);
  ctx.lineTo(size, middle);
  ctx.stroke();
  if (screen.hears === "deaf") {
    // Static that changes twelve times a second, and stands still for people who asked for less motion.
    let seed = Math.floor(clock * 12) + 1;
    const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
    for (let i = 0; i < 700; i++) {
      ctx.fillStyle = `rgba(143, 244, 255, ${random() * 0.5})`;
      ctx.fillRect(random() * size, random() * size, 3, 3);
    }
  } else {
    ctx.save();
    ctx.translate(middle, middle);
    ctx.rotate(clock * 1.3);
    const sweep = ctx.createConicGradient(-0.9, 0, 0);
    sweep.addColorStop(0, "rgba(143, 244, 255, 0)");
    sweep.addColorStop(0.9 / TAU, "rgba(143, 244, 255, 0.35)");
    sweep.addColorStop(0.901 / TAU, "rgba(143, 244, 255, 0)");
    ctx.fillStyle = sweep;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, middle, -0.9, 0);
    ctx.fill();
    ctx.restore();
  }
  if (screen.hears === "noisy") {
    const angle = (BEARINGS[screen.bearing] * Math.PI) / 180;
    const wedge = ctx.createRadialGradient(middle, middle, 0, middle, middle, middle);
    wedge.addColorStop(0, "rgba(255, 59, 107, 0.05)");
    wedge.addColorStop(1, `rgba(255, 59, 107, ${0.55 + 0.2 * Math.sin(clock * 5)})`);
    ctx.fillStyle = wedge;
    ctx.beginPath();
    ctx.moveTo(middle, middle);
    ctx.arc(middle, middle, middle, angle - 0.45, angle + 0.45);
    ctx.fill();
  }
  if (screen.beast) {
    const [dx, dy] = screen.beast;
    const shrink = Math.min(1, (SONAR_RANGE - 1) / Math.max(1, Math.hypot(dx, dy)));
    const [x, y] = [middle + dx * cell * shrink, middle + dy * cell * shrink];
    const glow = ctx.createRadialGradient(x, y, 0, x, y, cell * 3);
    glow.addColorStop(0, `rgba(255, 59, 107, ${0.8 + 0.2 * Math.sin(clock * 6)})`);
    glow.addColorStop(1, "rgba(255, 59, 107, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(x - cell * 3, y - cell * 3, cell * 6, cell * 6);
    ctx.fillStyle = "#ffd9df";
    ctx.beginPath();
    ctx.arc(x, y, cell * 0.6, 0, TAU);
    ctx.fill();
  }
  ctx.fillStyle = "#ffc93d";
  ctx.beginPath();
  ctx.ellipse(middle, middle, cell * 0.7, cell * 0.42, 0, 0, TAU);
  ctx.fill();
  close();
}

/** The size of a cell, and the room that the numbers take at the edges. */
export function chartScale(width) {
  const cell = width / 29.7;
  return { cell, edge: cell * 1.4, height: cell * 14.4 };
}

/** `notes` are pencil marks: { at, beast, collapsed } as others told them, and `way`, the cells of a plan. */
export function drawChart(ctx, width, screen, picked, marks, notes = null) {
  const { cell, edge, height } = chartScale(width);
  ctx.fillStyle = "#d9cfae";
  ctx.fillRect(0, 0, width, height);
  const at = (x, y) => [edge + x * cell, edge + y * cell];
  screen.chart.forEach((row, y) => [...row].forEach((mark, x) => {
    const [px, py] = at(x, y);
    ctx.fillStyle = mark === "#" ? "#6d5b3e" : "#cbd8c0";
    ctx.fillRect(px, py, cell + 0.5, cell + 0.5);
    if (mark !== "#") {
      ctx.strokeStyle = "rgba(80, 70, 50, 0.22)";
      ctx.lineWidth = 1;
      ctx.strokeRect(px, py, cell, cell);
    }
  }));
  ctx.fillStyle = "#4a3c26";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `600 ${cell * 0.62}px system-ui, sans-serif`;
  for (let x = 0; x < screen.chart[0].length; x++) ctx.fillText(x, edge + (x + 0.5) * cell, edge / 2);
  for (let y = 0; y < screen.chart.length; y++) ctx.fillText(y, edge / 2, edge + (y + 0.5) * cell);
  const badge = ([x, y], letter, colour) => {
    const [px, py] = at(x + 0.5, y + 0.5);
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.arc(px, py, cell * 0.5, 0, TAU);
    ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.font = `800 ${cell * 0.68}px system-ui, sans-serif`;
    ctx.fillText(letter, px, py + cell * 0.04);
  };
  badge(screen.lair, "L", "#8d1f3c");
  badge(screen.exit, "E", "#0b6b86");
  screen.divers.forEach((diver) => badge(diver, "D", "#1d7a4c"));
  (screen.vents ?? []).forEach((vent) => badge(vent, "V", "#c05a12"));
  ctx.strokeStyle = "#d81e4a";
  ctx.lineWidth = Math.max(2, cell * 0.14);
  for (const key of marks) {
    const [px, py] = at(...key.split(",").map(Number));
    ctx.beginPath();
    ctx.moveTo(px + cell * 0.2, py + cell * 0.2);
    ctx.lineTo(px + cell * 0.8, py + cell * 0.8);
    ctx.moveTo(px + cell * 0.8, py + cell * 0.2);
    ctx.lineTo(px + cell * 0.2, py + cell * 0.8);
    ctx.stroke();
  }
  if (notes) drawNotes(ctx, cell, at, notes);
  if (picked) {
    const [px, py] = at(...picked);
    ctx.strokeStyle = "#04121b";
    ctx.strokeRect(px, py, cell, cell);
    ctx.fillStyle = "rgba(4, 18, 27, 0.13)";
    ctx.fillRect(edge, py, width - edge, cell);
    ctx.fillRect(px, edge, cell, height - edge);
  }
}

function drawNotes(ctx, cell, at, { at: here, beast, collapsed, way }) {
  ctx.fillStyle = "#6d5b3e";
  for (const [x, y] of collapsed) {
    const [px, py] = at(x, y);
    ctx.fillRect(px, py, cell, cell);
    ctx.beginPath();
    ctx.moveTo(px + cell * 0.15, py + cell * 0.15);
    ctx.lineTo(px + cell * 0.85, py + cell * 0.85);
    ctx.moveTo(px + cell * 0.85, py + cell * 0.15);
    ctx.lineTo(px + cell * 0.15, py + cell * 0.85);
    ctx.stroke();
  }
  if (beast) {
    const [px, py] = at(beast[0] + 0.5, beast[1] + 0.5);
    ctx.beginPath();
    ctx.arc(px, py, cell * 0.8, 0, TAU);
    ctx.stroke();
  }
  if (!here) return;
  if (way.length) {
    ctx.strokeStyle = "#04121b";
    ctx.beginPath();
    ctx.moveTo(...at(here[0] + 0.5, here[1] + 0.5));
    way.forEach(([x, y]) => ctx.lineTo(...at(x + 0.5, y + 0.5)));
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(...at(way.at(-1)[0] + 0.5, way.at(-1)[1] + 0.5), cell * 0.25, 0, TAU);
    ctx.stroke();
  }
  ctx.fillStyle = "#e0a100";
  ctx.strokeStyle = "#04121b";
  ctx.lineWidth = Math.max(1, cell * 0.08);
  ctx.beginPath();
  ctx.ellipse(...at(here[0] + 0.5, here[1] + 0.5), cell * 0.5, cell * 0.32, 0, 0, TAU);
  ctx.fill();
  ctx.stroke();
}

export function drawHelm(ctx, size, screen, clock) {
  const middle = size / 2;
  let [x, y] = [0, 0];
  const points = screen.course.map((name) => [(x += DELTAS[name][0]), (y += DELTAS[name][1])]);
  const cell = middle / Math.max(HELM_RANGE, ...points.map(([px, py]) => Math.hypot(px, py) + 1));
  const close = dial(ctx, size, HELM);
  for (const [name, [dx, dy]] of Object.entries(DELTAS)) {
    const rock = screen.rock.includes(name);
    ctx.fillStyle = rock ? "#4d3c33" : "#1d7089";
    ctx.fillRect(middle + (dx - 0.5) * cell + 1, middle + (dy - 0.5) * cell + 1, cell - 2, cell - 2);
    ctx.fillStyle = "#def3f5";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `600 ${cell * 0.27}px system-ui, sans-serif`;
    ctx.fillText(rock ? "rock" : "water", middle + dx * cell, middle + dy * cell);
  }
  ctx.fillStyle = "#1d7089";
  ctx.fillRect(middle - cell / 2, middle - cell / 2, cell, cell);
  if (points.length) {
    ctx.strokeStyle = HELM;
    ctx.lineWidth = cell * 0.14;
    ctx.lineJoin = "round";
    ctx.setLineDash([cell * 0.22, cell * 0.16]);
    ctx.lineDashOffset = -clock * cell;
    ctx.beginPath();
    ctx.moveTo(middle, middle);
    points.forEach(([px, py]) => ctx.lineTo(middle + px * cell, middle + py * cell));
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = HELM;
    ctx.beginPath();
    ctx.arc(middle + x * cell, middle + y * cell, cell * 0.24, 0, TAU);
    ctx.fill();
  }
  ctx.fillStyle = "#ffc93d";
  ctx.beginPath();
  ctx.ellipse(middle, middle, cell * 0.4, cell * 0.23, 0, 0, TAU);
  ctx.fill();
  close();
}

