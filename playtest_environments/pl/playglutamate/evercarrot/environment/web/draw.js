// Draws a field: a cut through the earth, with every cell as a bead. Size and colour are the cell's own numbers.
import { CHANNELS, ONE, SIZE } from "./field.js";

const GROUND = 8.5; // the row where the earth begins
const small = document.createElement("canvas");
small.width = small.height = SIZE;
const pen = small.getContext("2d"), pixels = pen.createImageData(SIZE, SIZE);
const unit = (v) => (v <= 0 ? 0 : v >= ONE ? 1 : v / ONE);

/** Where the field lies on the canvas. */
export function place(canvas) {
  const w = canvas.width, h = canvas.height, cell = Math.min(w / 17, h / 26);
  return { cell, left: w / 2 - 11.7 * cell, top: h * 0.42 - 11.6 * cell };
}

let earth, earthFor = "";
function ground(canvas, at) {
  const { width: w, height: h } = canvas, key = `${w}x${h}`;
  if (earthFor === key) return earth;
  earthFor = key;
  earth = document.createElement("canvas");
  earth.width = w;
  earth.height = h;
  const c = earth.getContext("2d"), line = at.top + GROUND * at.cell;
  let fill = c.createLinearGradient(0, 0, 0, line);
  fill.addColorStop(0, "#f7b98b");
  fill.addColorStop(1, "#ffe3b0");
  c.fillStyle = fill;
  c.fillRect(0, 0, w, line + at.cell);
  fill = c.createLinearGradient(0, line, 0, h);
  fill.addColorStop(0, "#5b3a3c");
  fill.addColorStop(0.25, "#3c2530");
  fill.addColorStop(1, "#1d1119");
  c.fillStyle = fill;
  c.beginPath();
  c.moveTo(0, h);
  for (let x = 0; x <= w + 8; x += 8) {
    c.lineTo(x, line + Math.sin(x / at.cell * 0.55) * at.cell * 0.16 + Math.sin(x / at.cell * 1.7) * at.cell * 0.07);
  }
  c.lineTo(w, h);
  c.fill();
  let dice = 7; // the same stones every time
  const next = () => (dice = (dice * 48271) % 2147483647) / 2147483647;
  for (let k = 0; k < 90; k++) {
    const x = next() * w, y = line + at.cell * 0.8 + next() * (h - line), r = (0.06 + next() * 0.22) * at.cell;
    c.fillStyle = next() < 0.5 ? "#ffffff0d" : "#00000030";
    c.beginPath();
    c.ellipse(x, y, r * 1.5, r, next() * 3, 0, 7);
    c.fill();
  }
  return earth;
}

/** The colour of a cell. `inside` shows three of the eight numbers that nobody sees instead. */
function colour(field, i, inside) {
  if (inside) return [4, 5, 6].map((c) => 0.5 + Math.max(-0.5, Math.min(0.5, field[i + c] / ONE / 2)));
  const solid = Math.max(0.05, unit(field[i + 3]));
  return [0, 1, 2].map((c) => Math.min(1, unit(field[i + c]) / solid));
}

export function draw(canvas, before, after, part, { inside = false, mouth, crumbs = [], hint = 0 } = {}) {
  const c = canvas.getContext("2d"), at = place(canvas), { cell, left, top } = at;
  c.setTransform(1, 0, 0, 1, 0, 0);
  c.drawImage(ground(canvas, at), 0, 0);
  const now = new Float64Array(after.length);
  for (let i = 0; i < now.length; i++) now[i] = before[i] + (after[i] - before[i]) * part;
  const beads = [];
  for (let k = 0; k < SIZE * SIZE; k++) {
    const i = k * CHANNELS, solid = unit(now[i + 3]), rgb = colour(now, i, inside);
    for (let n = 0; n < 3; n++) pixels.data[k * 4 + n] = rgb[n] * 255;
    pixels.data[k * 4 + 3] = solid * 255;
    if (solid > 0.02) {
      let busy = 0;
      for (let n = 0; n < 4; n++) busy += Math.abs(after[i + n] - before[i + n]) / ONE;
      beads.push([k % SIZE, Math.floor(k / SIZE), solid, rgb, Math.min(1, busy)]);
    }
  }
  pen.putImageData(pixels, 0, 0);
  c.imageSmoothingEnabled = true;
  c.imageSmoothingQuality = "high";
  c.globalAlpha = 0.75;
  c.drawImage(small, left, top, SIZE * cell, SIZE * cell); // the flesh between the beads
  c.globalAlpha = 1;
  for (const [x, y, solid, rgb, busy] of beads) {
    const size = cell * (0.3 + 0.64 * solid), px = left + (x + 0.5) * cell, py = top + (y + 0.5) * cell;
    c.fillStyle = `rgb(${rgb.map((v) => Math.round(v * 255)).join(" ")} / ${Math.min(1, 0.25 + solid)})`;
    c.beginPath();
    c.roundRect(px - size / 2, py - size / 2, size, size, size * 0.34);
    c.fill();
    if (busy > 0.04) { // a cell that is changing glows
      c.fillStyle = `rgb(255 250 210 / ${busy * 0.75})`;
      c.beginPath();
      c.arc(px, py, size * 0.42, 0, 7);
      c.fill();
    }
  }
  for (const k of crumbs) {
    c.fillStyle = k.colour;
    c.globalAlpha = Math.max(0, k.life);
    c.beginPath();
    c.roundRect(left + k.x * cell, top + k.y * cell, k.size * cell, k.size * cell, k.size * cell * 0.3);
    c.fill();
  }
  c.globalAlpha = 1;
  if (mouth) ring(c, at, mouth, 0.95, mouth.open);
  if (hint) ring(c, at, { x: 9, y: 11, radius: mouth?.radius ?? 3.2 }, hint, 1);
}

/** The mouth: a dashed ring that closes when it bites. */
function ring(c, { cell, left, top }, { x, y, radius }, alpha, open) {
  const teeth = 14, r = radius * cell * (0.72 + 0.28 * open);
  c.strokeStyle = `rgb(255 250 235 / ${alpha})`;
  c.lineWidth = Math.max(2.5, cell * 0.16);
  c.lineCap = "round";
  c.setLineDash([(r * 6.283) / teeth * 0.5, (r * 6.283) / teeth * 0.5]);
  c.shadowColor = "#000a";
  c.shadowBlur = cell * 0.3;
  c.beginPath();
  c.arc(left + (x + 0.5) * cell, top + (y + 0.5) * cell, r, 0, 6.2832);
  c.stroke();
  c.setLineDash([]);
  c.shadowBlur = 0;
}
