// What all four challenges share: the title that opens one, the stamp that ends one, and the outline that marks the pen.
import { clamp, inOut, lerp, out, outBack, ramp } from "./ease.js";
import { COLOR, face } from "./theme.js";

/** The largest size up to `most` at which `text` fits `width`. */
function fit(ctx, text, most, width) {
  ctx.save();
  face(ctx, 100);
  const size = Math.min(most, (100 * width) / ctx.measureText(text).width);
  ctx.restore();
  return size;
}

/**
 * "Challenge 1" above its title, `t` seconds into its scene. The words rise in at the centre and by 0.75 s they have
 * docked at the top left, where they stay. It hides the picture until then, and the picture is clear by 0.8 s: draw it last.
 */
export function chapter(ctx, t, number, title) {
  if (t < 0) return;
  ctx.save();
  if (t < 0.8) {
    ctx.globalAlpha = 1 - ramp(t, 0.7, 0.8);
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
  }
  const go = inOut(ramp(t, 0.48, 0.75));
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  let count = 0;
  const line = (text, big, small, from, to, color) => {
    const size = lerp(big, small, go);
    face(ctx, big);
    const centred = 960 - ctx.measureText(text).width / 2;
    face(ctx, size);
    let x = lerp(centred, 96, go);
    for (const word of text.split(" ")) {
      const k = ramp(t, count * 0.03, count * 0.03 + 0.22);
      count++;
      ctx.globalAlpha = k;
      ctx.fillStyle = color;
      ctx.fillText(word, x, lerp(from, to, go) + big * 0.2 * (1 - out(k)));
      x += ctx.measureText(`${word} `).width;
    }
  };
  line(`Challenge ${number}`, 72, 36, 440, 82, COLOR.hot);
  line(title, fit(ctx, title, 150, 1680), 54, 610, 142, COLOR.paper);
  ctx.restore();
}

/** The result of a challenge, `t` seconds after it lands from `from` times its size, centred on `x, y`. `note` is a small second line such as "41 inputs". */
export function stamp(ctx, t, { x, y, passed, note, scale = 1, from = 1.7 }) {
  if (t < 0) return;
  const color = passed ? COLOR.win : COLOR.fail;
  const text = passed ? "Passed" : "Failed";
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(passed ? -0.06 : 0.06);
  const size = scale * lerp(from, 1, outBack(ramp(t, 0, 0.16)));
  ctx.scale(size, size);
  ctx.globalAlpha *= clamp(t / 0.05 + 0.3);
  face(ctx, 124);
  const width = Math.max(ctx.measureText(text).width + 110, 560);
  const height = note ? 232 : 168;
  ctx.beginPath();
  ctx.roundRect(-width / 2, -height / 2, width, height, 22);
  ctx.fillStyle = "rgba(11, 13, 18, 0.93)";
  ctx.fill();
  ctx.lineWidth = 12;
  ctx.strokeStyle = color;
  ctx.stroke();
  ctx.textAlign = "center";
  ctx.fillStyle = color;
  ctx.fillText(text, 0, note ? 20 : 43);
  if (note) {
    face(ctx, fit(ctx, note, 50, width - 70));
    ctx.fillStyle = COLOR.paper;
    ctx.fillText(note, 0, 88);
  }
  ctx.restore();
}

/** The yellow frame round the pen. `x, y` is the top left corner of its cell. */
export function outlinePen(ctx, x, y, tile) {
  const line = Math.max(4, tile * 0.05);
  ctx.save();
  ctx.strokeStyle = COLOR.gold;
  ctx.lineWidth = line;
  ctx.strokeRect(x + line / 2, y + line / 2, tile - line, tile - line);
  ctx.restore();
}
