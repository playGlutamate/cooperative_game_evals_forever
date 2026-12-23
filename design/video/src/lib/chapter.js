// What all four challenges share: the title that opens one, the stamp that ends one, and the outline that marks the pen.
import { clamp, inOut, lerp, out, outBack, ramp } from "./ease.js";
import { COLOR, FONT } from "./theme.js";

const VERB = 210;
const LABEL = 92;
const DOCKED = { x: 96, y: 120, size: 56, width: 900 };

function word(ctx, text, x, y, size, color) {
  ctx.font = `${size}px "${FONT.display}"`;
  ctx.lineJoin = "round";
  ctx.lineWidth = size * 0.16;
  ctx.strokeStyle = COLOR.ink;
  ctx.strokeText(text, x, y);
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
}

/**
 * "CHALLENGE 1" above "PLAY IT", `t` seconds into its scene. It slams in at the centre and by 0.75 s it has docked at
 * the top left as one line, where it stays. A line too long for that corner docks as "4  CHANGE THE GAME". While it is
 * at the centre it hides the picture behind it: draw it last.
 */
export function chapter(ctx, t, number, verb) {
  if (t < 0) return;
  const dock = inOut(ramp(t, 0.5, 0.75));
  const slam = lerp(1.14, 1, out(ramp(t, 0, 0.18)));
  ctx.save();
  if (dock < 1) {
    ctx.globalAlpha = 1 - ramp(dock, 0.55, 1);
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
  }
  ctx.globalAlpha = 1;
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.font = `100px "${FONT.display}"`;
  const measure = (text) => ctx.measureText(text).width / 100;
  const wide = { name: measure("CHALLENGE "), number: measure(`${number}`), verb: measure(verb) };
  const label = wide.name + wide.number;
  const big = Math.min(VERB, 1728 / wide.verb);
  const short = (label + 0.5 + wide.verb) * DOCKED.size > DOCKED.width;
  const lead = short ? 0 : wide.name;
  // The label leaves first and the verb rises after it, so the two never cross on the way to one line.
  const go = inOut(ramp(t, 0.5, 0.66));
  const rise = inOut(ramp(t, 0.55, 0.75));
  const place = (text, from, to, color, y = go) => {
    const size = lerp(from.size * slam, DOCKED.size, go);
    const x = lerp(960 + from.x * from.size * slam, DOCKED.x + to * DOCKED.size, go);
    word(ctx, text, x, lerp(540 + (from.y - 540) * slam, DOCKED.y, y), size, color);
  };
  ctx.globalAlpha = short ? 1 - ramp(t, 0.5, 0.55) : 1;
  if (ctx.globalAlpha > 0) place("CHALLENGE", { x: -label / 2, size: LABEL, y: 420 }, 0, COLOR.hot);
  ctx.globalAlpha = 1;
  place(`${number}`, { x: wide.name - label / 2, size: LABEL, y: 420 }, lead, COLOR.hot);
  place(verb, { x: -wide.verb / 2, size: big, y: 460 + big * 0.72 }, lead + wide.number + 0.5, COLOR.paper, rise);
  ctx.restore();
}

/** The result of a challenge, `t` seconds after it lands, centred on `x, y`. `note` is a small second line such as "41 CLICKS". */
export function stamp(ctx, t, { x, y, passed, note, scale = 1 }) {
  if (t < 0) return;
  const color = passed ? COLOR.win : COLOR.fail;
  const text = passed ? "PASSED" : "FAILED";
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(passed ? -0.06 : 0.06);
  const size = scale * lerp(1.7, 1, outBack(ramp(t, 0, 0.16)));
  ctx.scale(size, size);
  ctx.globalAlpha *= clamp(t / 0.05 + 0.3);
  ctx.font = `120px "${FONT.display}"`;
  const width = ctx.measureText(text).width + 88;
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
    ctx.font = `46px "${FONT.display}"`;
    ctx.font = `${Math.min(46, (46 * (width - 60)) / ctx.measureText(note).width)}px "${FONT.display}"`;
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
