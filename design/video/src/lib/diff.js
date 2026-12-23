import { clamp } from "./ease.js";
import { alpha } from "./versus.js";
import { COLOR, FONT } from "./theme.js";

const TRANSCRIPT =
  "derived_tasks/add_hole_mechanic/rollouts/claude-opus-5-6/20261223T060843Z-add_hole_mechanic-claude-opus-5-6/transcript.jsonl";

/** The first `count` lines of the rule for holes, exactly as Opus 5.6 typed it, cut out of the recorded edit to engine.py. */
export async function recordedEdit(level, count) {
  const response = await fetch(`${level}/${TRANSCRIPT}`);
  if (!response.ok) throw new Error("no transcript for the hole rollout");
  const calls = (await response.text()).trim().split("\n").map((line) => JSON.parse(line));
  const edit = calls.map((c) => c.arguments?.command ?? "").find((c) => c.includes("sub('carrot_count_sheep/engine.py'"));
  const start = edit?.indexOf("    if front in board.holes:\n") ?? -1;
  const end = edit?.indexOf("\n    elif board'''", start) ?? -1;
  if (start < 0 || end < 0) throw new Error("the recorded edit to engine.py was not found");
  return edit.slice(start, end).split("\n").slice(0, count).map((line) => line.slice(4));
}

const WORD = /(\b(?:if|elif|in|dict)\b)|(\bholes\b)|(-?\b\d+\b)|(.)/g;

/** Types `lines` as added code. `k` is the share of characters shown, `lit` how strongly the last line is marked. */
export function drawDiff(ctx, lines, k, { x, y, size, width, lit = 0 }) {
  const step = size * 1.5;
  let left = Math.floor(lines.join("").length * clamp(k));
  ctx.save();
  ctx.font = `700 ${size}px "${FONT.mono}"`;
  const cell = ctx.measureText("0").width;
  for (const [row, line] of lines.entries()) {
    if (left <= 0) break;
    const shown = line.slice(0, left);
    const live = left <= line.length && k < 1;
    left -= line.length;
    const top = y + row * step;
    ctx.fillStyle = alpha(COLOR.win, live ? 0.34 : 0.15 + (row === lines.length - 1 ? 0.3 * lit : 0));
    ctx.fillRect(x, top, width, step - 4);
    ctx.fillStyle = COLOR.win;
    ctx.fillRect(x, top, 10, step - 4);
    ctx.fillText("+", x + 34, top + size * 1.08);
    for (const match of shown.matchAll(WORD)) {
      ctx.fillStyle = match[1] ? "#ff9ad0" : match[2] ? COLOR.gold : match[3] ? "#8fd0ff" : COLOR.paper;
      ctx.fillText(match[0], x + 34 + cell * (2 + match.index), top + size * 1.08);
    }
    if (live) {
      ctx.fillStyle = COLOR.paper;
      ctx.fillRect(x + 34 + cell * (2 + shown.length) + 4, top + 8, cell * 0.8, step - 20);
    }
  }
  ctx.restore();
}
