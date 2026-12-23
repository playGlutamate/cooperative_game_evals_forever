// Draws one state with the game's sprites. Mirrors carrot_count_sheep/render.py and holds no rules.

const GRASS = "rgb(58, 122, 62)";
const WATER = "rgb(70, 130, 200)";
const PLAYER_TINTS = [null, [90, 140, 255], [255, 105, 180], [190, 110, 255]];
const CELL = 128;
const CARROT_CELL = 64;

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error(`could not load ${url}`));
    image.src = url;
  });
}

function tinted(image, tint) {
  if (!tint) return image;
  const canvas = document.createElement("canvas");
  canvas.width = image.width;
  canvas.height = image.height;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(image, 0, 0);
  const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const { data } = pixels;
  for (let i = 0; i < data.length; i += 4) {
    const luma = Math.round(0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]);
    const grey = Math.min(255, Math.floor(luma * 1.4));
    for (let c = 0; c < 3; c++) data[i + c] = Math.round((grey * tint[c]) / 255);
  }
  ctx.putImageData(pixels, 0, 0);
  return canvas;
}

/** Load the art. `baseUrl` is the folder that holds the PNG files. */
export async function loadSprites(baseUrl) {
  const base = String(baseUrl).replace(/\/*$/, "/");
  const names = ["brick_wall", "put_here", "sheep_idle", "sheep_digits", "carrot_idle"];
  const [wall, pen, sheep, digits, carrot] = await Promise.all(names.map((name) => loadImage(`${base}${name}.png`)));
  return { wall, pen, sheep, digits, carrots: PLAYER_TINTS.map((tint) => tinted(carrot, tint)) };
}

/**
 * Draw `state` (the shape of `CarrotCountSheepEnv.view()`) from the canvas origin.
 * `tile` is the size of a cell in canvas pixels. `frame` is a counter that picks the idle frame:
 * leave it at 0 for a still picture. Positions may be fractions, which is how callers animate moves.
 */
export function drawState(ctx, state, sprites, { tile = 96, frame = 0 } = {}) {
  const { grid } = state;
  const sprite = (image, cell, column, row, x, y) =>
    ctx.drawImage(image, column * cell, row * cell, cell, cell, Math.round(x), Math.round(y), tile, tile);

  ctx.save();
  ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = GRASS;
  ctx.fillRect(0, 0, grid[0].length * tile, grid.length * tile);

  grid.forEach((row, y) => {
    [...row].forEach((cell, x) => {
      if (cell === "~") {
        ctx.fillStyle = WATER;
        ctx.fillRect(x * tile, y * tile, tile, tile);
      } else if (cell === "#") {
        sprite(sprites.wall, CELL, 0, frame % 2, x * tile, y * tile);
      } else if (cell === "P") {
        sprite(sprites.pen, CELL, 0, frame % 2, x * tile, y * tile);
      }
    });
  });

  for (const [x, y, value] of state.sheep) {
    const pose = frame % 3;
    sprite(sprites.sheep, CELL, pose % 2, Math.floor(pose / 2), x * tile, y * tile);
    const digits = String(value);
    [...digits].forEach((digit, i) => {
      if (digit === "0") return; // The sheet has no zero.
      const shift = Math.trunc(((i - (digits.length - 1) / 2) * tile) / 4);
      const cell = 2 * Number(digit) - 1 + (frame % 2);
      sprite(sprites.digits, CELL, cell % 4, Math.floor(cell / 4), Math.max(0, x * tile + shift), y * tile);
    });
  }

  state.players.forEach(([x, y], player) => {
    const pose = frame % 3;
    sprite(sprites.carrots[player], CARROT_CELL, pose % 2, Math.floor(pose / 2), x * tile, y * tile);
  });
  ctx.restore();
}
