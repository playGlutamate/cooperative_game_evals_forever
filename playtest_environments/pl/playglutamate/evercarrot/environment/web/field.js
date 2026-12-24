// The same field as in `evercarrot/field.py`, number for number. A test compares the two.
export const SIZE = 24, CHANNELS = 12, HIDDEN = 64, ONE = 4096, SOLID = 3, ALIVE = 410;
const SENSES = 3 * CHANNELS, LIMIT = 8 * ONE, CELLS = SIZE * SIZE;

// For every cell, the nine around it: up left, up, up right, left, itself, right, down left, down, down right.
const AROUND = new Uint16Array(CELLS * 9);
for (let cell = 0; cell < CELLS; cell++) {
  const x = cell % SIZE, y = (cell - x) / SIZE;
  for (let k = 0; k < 9; k++) {
    AROUND[cell * 9 + k] =
      ((y + Math.floor(k / 3) - 1 + SIZE) % SIZE) * SIZE + ((x + (k % 3) - 1 + SIZE) % SIZE);
  }
}

/** The three parts of the net, from its 3,136 whole numbers of 1/4096. */
export function net(whole) {
  const all = Float64Array.from(whole), feel = SENSES * HIDDEN;
  return {
    feel: all.subarray(0, feel),
    bias: all.subarray(feel, feel + HIDDEN),
    change: all.subarray(feel + HIDDEN),
  };
}

export function oneCell() {
  const field = new Float64Array(CELLS * CHANNELS);
  field.fill(ONE, ((SIZE / 2) * SIZE + SIZE / 2) * CHANNELS + SOLID, ((SIZE / 2) * SIZE + SIZE / 2 + 1) * CHANNELS);
  return field;
}

export function acts(seed, step, cell) {
  let h = (seed ^ Math.imul(step, 0x9e3779b1) ^ Math.imul(cell, 0x85ebca77)) >>> 0;
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d) >>> 0;
  h = Math.imul(h ^ (h >>> 15), 0x297a2d39) >>> 0;
  return ((h ^ (h >>> 15)) & 1) === 1;
}

function alive(field) {
  const near = new Uint8Array(CELLS);
  for (let cell = 0; cell < CELLS; cell++) {
    if (field[cell * CHANNELS + SOLID] > ALIVE) for (let k = 0; k < 9; k++) near[AROUND[cell * 9 + k]] = 1;
  }
  return near;
}

const clip = (v) => (v > LIMIT ? LIMIT : v < -LIMIT ? -LIMIT : v);

/** The field one step later. */
export function grow(field, rule, seed, step) {
  const { feel, bias, change } = rule, before = alive(field), after = Float64Array.from(field);
  const senses = new Float64Array(SENSES), hidden = new Float64Array(HIDDEN);
  for (let cell = 0; cell < CELLS; cell++) {
    if (!before[cell] || !acts(seed, step, cell)) continue;
    const at = (k, c) => field[AROUND[cell * 9 + k] * CHANNELS + c];
    for (let c = 0; c < CHANNELS; c++) {
      senses[c] = 8 * at(4, c);
      senses[CHANNELS + c] = 2 * (at(5, c) - at(3, c)) + at(8, c) - at(6, c) + at(2, c) - at(0, c);
      senses[2 * CHANNELS + c] = 2 * (at(7, c) - at(1, c)) + at(8, c) - at(2, c) + at(6, c) - at(0, c);
    }
    hidden.fill(0);
    for (let s = 0; s < SENSES; s++) {
      const v = senses[s];
      if (v) for (let h = 0, w = s * HIDDEN; h < HIDDEN; h++) hidden[h] += v * feel[w + h];
    }
    for (let h = 0; h < HIDDEN; h++) hidden[h] = Math.max(0, Math.floor(hidden[h] / (8 * ONE)) + bias[h]);
    for (let c = 0; c < CHANNELS; c++) {
      let sum = 0;
      for (let h = 0; h < HIDDEN; h++) sum += hidden[h] * change[h * CHANNELS + c];
      after[cell * CHANNELS + c] = clip(field[cell * CHANNELS + c] + Math.floor(sum / ONE));
    }
  }
  const still = alive(after);
  for (let cell = 0; cell < CELLS; cell++) {
    if (!before[cell] || !still[cell]) after.fill(0, cell * CHANNELS, (cell + 1) * CHANNELS);
  }
  return after;
}

export function bite(field, x, y, radius) {
  const left = Float64Array.from(field);
  for (let row = 0; row < SIZE; row++) {
    for (let column = 0; column < SIZE; column++) {
      if ((row - y) ** 2 + (column - x) ** 2 <= radius * radius) {
        left.fill(0, (row * SIZE + column) * CHANNELS, (row * SIZE + column + 1) * CHANNELS);
      }
    }
  }
  return left;
}

export function living(field) {
  let count = 0;
  for (let cell = 0; cell < CELLS; cell++) if (field[cell * CHANNELS + SOLID] > ALIVE) count++;
  return count;
}
