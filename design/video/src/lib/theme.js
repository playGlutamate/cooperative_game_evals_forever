// Shared look: the game's own green, ink and paper, plus one hot accent and one colour per player.
export const COLOR = {
  ink: "#0b0d12",
  paper: "#fbf8ef",
  grass: "#3a7a3e",
  water: "#4682c8",
  wall: "#def5cc",
  hot: "#ff5a1f",
  gold: "#ffd23f",
  win: "#46e08a",
  fail: "#ff3b4e",
  players: ["#b9bccb", "#5a8cff", "#ff69b4", "#be6eff"],
};
// Open fonts (OFL), installed from npm and loaded in index.html. Titles and text are one calm typeface, always at weight 600.
export const FONT = { display: "Wix Madefor Display", body: "Wix Madefor Display", mono: "JetBrains Mono" };

/** Sets the type for titles and text, a little tighter than the font's own spacing. */
export function face(ctx, size) {
  ctx.font = `600 ${size}px "${FONT.display}"`;
  ctx.letterSpacing = `${(-0.015 * size).toFixed(2)}px`;
}

/** The largest size up to `most` at which `text` fits `width`. */
export function fit(ctx, text, width, most = Infinity) {
  ctx.save();
  face(ctx, 100);
  const size = Math.min(most, (100 * width) / ctx.measureText(text).width);
  ctx.restore();
  return size;
}
