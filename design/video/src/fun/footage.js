// The moving pictures that record.mjs drew. A film of them is too big to keep, so each frame fetches what it shows.
import { image } from "../lib/assets.js";
import { ramp } from "../lib/ease.js";
import { COLOR, say } from "../dendrology/look.js";

const HOME = "/design/video/out/fun/shots";
const kept = new Map();
const KEEP = 24;

/** One recorded shot. Call `need(t)` before `draw`, with the same second. */
export async function footage(id) {
  const response = await fetch(`${HOME}/${id}/shot.json`);
  if (!response.ok) throw new Error(`The shot ${id} is missing. Run src/fun/record.mjs first.`);
  const { count, rate, film, stand_in: standIn } = await response.json();
  const url = (t) => `${HOME}/${id}/${String(Math.max(0, Math.min(count - 1, Math.floor(t * rate + 1e-6)))).padStart(4, "0")}.jpg`;
  return {
    id, film, standIn,
    async need(t) {
      const key = url(t);
      if (kept.has(key)) return;
      const picture = await image(key);
      kept.set(key, picture);
      if (kept.size > KEEP) kept.delete(kept.keys().next().value);
    },
    /** Fills the box, cut to its shape. `zoom` enlarges around the middle, `dim` darkens. */
    draw(ctx, t, { x = 0, y = 0, width = 1920, height = 1080, zoom = 1, dim = 0, radius = 0 } = {}) {
      const picture = kept.get(url(t));
      if (!picture) throw new Error(`${url(t)} was not asked for with need()`);
      const scale = Math.max(width / picture.width, height / picture.height) * zoom;
      const [w, h] = [width / scale, height / scale];
      ctx.save();
      ctx.beginPath();
      ctx.roundRect(x, y, width, height, radius);
      ctx.clip();
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(picture, (picture.width - w) / 2, (picture.height - h) / 2, w, h, x, y, width, height);
      if (dim > 0) {
        ctx.fillStyle = `rgba(9, 10, 16, ${dim})`;
        ctx.fillRect(x, y, width, height);
      }
      ctx.restore();
      if (standIn) placeholder(ctx, x + width / 2, y + height / 2, Math.min(150, width / 8));
    },
  };
}

/** Nobody may take a stand-in for a run. No published cut has this mark. */
export function placeholder(ctx, x = 960, y = 540, size = 150) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-0.12);
  ctx.globalAlpha = 0.6;
  say(ctx, 9, ["PLACEHOLDER"], { x: 0, y: size / 3, size, color: COLOR.fail });
  ctx.restore();
}

/** Darkness from one side, so that words on a picture can be read. `reach` is how far it goes, as a share of the picture. */
export function shade(ctx, side, reach = 0.6, power = 0.82) {
  const [x0, y0, x1, y1] = { left: [0, 0, 1920 * reach, 0], right: [1920, 0, 1920 * (1 - reach), 0], top: [0, 0, 0, 1080 * reach], bottom: [0, 1080, 0, 1080 * (1 - reach)] }[side];
  const dark = ctx.createLinearGradient(x0, y0, x1, y1);
  dark.addColorStop(0, `rgba(9, 10, 16, ${power})`);
  dark.addColorStop(0.5, `rgba(9, 10, 16, ${power * 0.72})`);
  dark.addColorStop(1, "rgba(9, 10, 16, 0)");
  ctx.fillStyle = dark;
  ctx.fillRect(0, 0, 1920, 1080);
}

/** A small label on a dark plate, for what a picture shows and who plays. */
export function label(ctx, t, text, { x = 72, y = 1008, size = 44, align = "left", dot = null } = {}) {
  const k = ramp(t, 0, 0.25);
  if (k <= 0) return;
  ctx.save();
  ctx.globalAlpha *= k;
  ctx.font = `600 ${size}px "Wix Madefor Display"`;
  const room = dot ? size * 0.75 : 0;
  const width = ctx.measureText(text).width + size * 0.9 + room;
  const left = align === "right" ? x - width : align === "center" ? x - width / 2 : x;
  ctx.fillStyle = "rgba(9, 10, 16, 0.78)";
  ctx.beginPath();
  ctx.roundRect(left, y - size * 1.12, width, size * 1.6, size * 0.4);
  ctx.fill();
  if (dot) {
    ctx.fillStyle = dot;
    ctx.beginPath();
    ctx.arc(left + size * 0.75, y - size * 0.32, size * 0.24, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = COLOR.text;
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.fillText(text, left + size * 0.45 + room, y);
  ctx.restore();
}
