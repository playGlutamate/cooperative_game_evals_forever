import { COLOR, FONT } from "../lib/theme.js";

// Placeholder until the real scene lands.
export default {
  id: "multiview",
  async load() {},
  draw(ctx, t) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
    ctx.fillStyle = COLOR.paper;
    ctx.font = `120px "${FONT.display}"`;
    ctx.fillText("multiview " + t.toFixed(2), 120, 580);
  },
};
