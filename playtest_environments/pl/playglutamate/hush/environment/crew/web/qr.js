// A QR code for a short link. One size only: version 4 with error correction L, which holds 78 bytes.

const SIZE = 33;
const DATA_BYTES = 80;
const CHECK_BYTES = 20;
export const LONGEST = 78;

function multiply(a, b) {
  let product = 0;
  for (; b; b >>= 1) {
    if (b & 1) product ^= a;
    a = a & 128 ? (a << 1) ^ 0x11d : a << 1;
  }
  return product;
}

/** Reed-Solomon check bytes: the remainder of the data divided by (x - 1)(x - 2)(x - 4)... */
function checkBytes(data) {
  let divisor = [1];
  for (let i = 0, root = 1; i < CHECK_BYTES; i++, root = multiply(root, 2)) {
    const next = [...divisor, 0];
    divisor.forEach((value, k) => (next[k + 1] ^= multiply(value, root)));
    divisor = next;
  }
  const rest = [...data, ...Array(CHECK_BYTES).fill(0)];
  for (let i = 0; i < data.length; i++) {
    const factor = rest[i];
    divisor.forEach((value, k) => (rest[i + k] ^= multiply(value, factor)));
  }
  return rest.slice(data.length);
}

function codewords(text) {
  const bytes = new TextEncoder().encode(text);
  if (bytes.length > LONGEST) throw new Error("the text is too long for this QR code");
  let bits = "0100" + bytes.length.toString(2).padStart(8, "0");
  for (const byte of bytes) bits += byte.toString(2).padStart(8, "0");
  bits = (bits + "0000").slice(0, DATA_BYTES * 8);
  bits = bits.padEnd(Math.ceil(bits.length / 8) * 8, "0");
  const data = bits.match(/.{8}/g).map((b) => parseInt(b, 2));
  for (let i = 0; data.length < DATA_BYTES; i++) data.push(i % 2 ? 0x11 : 0xec);
  return [...data, ...checkBytes(data)];
}

/** Rows of true for dark and false for light. */
export function qr(text) {
  const grid = Array.from({ length: SIZE }, () => Array(SIZE).fill(null));
  const square = (cx, cy, reach, dark) => {
    for (let dy = -reach; dy <= reach; dy++) {
      for (let dx = -reach; dx <= reach; dx++) {
        if (grid[cy + dy]?.[cx + dx] !== undefined) grid[cy + dy][cx + dx] = dark(Math.max(Math.abs(dx), Math.abs(dy)));
      }
    }
  };
  for (const [x, y] of [[3, 3], [SIZE - 4, 3], [3, SIZE - 4]]) square(x, y, 4, (d) => d !== 2 && d !== 4);
  square(26, 26, 2, (d) => d !== 1);
  for (let i = 8; i < SIZE - 8; i++) grid[6][i] = grid[i][6] = i % 2 === 0;
  // Correction level L and mask 0, with their own check bits.
  const format = 0b01000;
  let rest = format << 10;
  for (let i = 14; i >= 10; i--) if ((rest >> i) & 1) rest ^= 0x537 << (i - 10);
  const mark = ((format << 10) | rest) ^ 0x5412;
  const bit = (i) => ((mark >> i) & 1) === 1;
  for (let i = 0; i < 15; i++) {
    const near = i < 6 ? i : i < 8 ? i + 1 : SIZE - 15 + i;
    const far = i < 8 ? SIZE - 1 - i : i === 8 ? 7 : 14 - i;
    grid[near][8] = bit(i);
    grid[8][far] = bit(i);
  }
  grid[SIZE - 8][8] = true;
  const bits = codewords(text).flatMap((byte) => [7, 6, 5, 4, 3, 2, 1, 0].map((i) => (byte >> i) & 1));
  let next = 0;
  let up = true;
  for (let right = SIZE - 1; right > 0; right -= 2) {
    if (right === 6) right = 5; // the column of the timing pattern
    for (let step = 0; step < SIZE; step++) {
      const y = up ? SIZE - 1 - step : step;
      for (const x of [right, right - 1]) {
        if (grid[y][x] === null) grid[y][x] = ((bits[next++] ?? 0) === 1) !== ((x + y) % 2 === 0);
      }
    }
    up = !up;
  }
  return grid;
}

export function drawQr(canvas, text) {
  const rows = qr(text);
  const scale = 6;
  const quiet = 4;
  canvas.width = canvas.height = (SIZE + 2 * quiet) * scale;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#04121b";
  rows.forEach((row, y) => row.forEach((dark, x) => dark && ctx.fillRect((x + quiet) * scale, (y + quiet) * scale, scale, scale)));
}
