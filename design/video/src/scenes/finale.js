import { blend, drawCarrot, drawSheep } from "../lib/actors.js";
import { clamp, inOut, lerp, noise, out, outBack, ramp } from "../lib/ease.js";
import { drawLogo, drawLoop, slab } from "../lib/logo.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BAR, BEAT, HEIGHT, WIDTH } from "../timeline.js";

const PITCH = BAR;
const CALL = 2 * BAR;
const TILE = 118;
const REPO = ["github.com/playGlutamate/", "cooperative_game_evals_forever"];

export default {
  id: "finale",
  hits: [[2 * BEAT, 0.5], [PITCH, 0.8], [PITCH + BEAT, 0.5], [PITCH + 2 * BEAT, 0.5], [CALL, 0.8]],
  calm: [[CALL, 3 * BAR]],

  async load(env) {
    const run = await env.replay("multi_agent_4p/opus");
    this.states = [run.initial_state, ...run.steps.map((step) => step.state)];
  },

  draw(ctx, t, env) {
    this.backdrop(ctx, t);
    const spin = 0.02 + t * 0.11;
    if (t < PITCH - 1e-6) {
      this.burst(ctx, t);
      const settle = 1 + 0.05 * Math.exp(-Math.abs(t - 2 * BEAT) / 0.08) * (t >= 2 * BEAT) + 0.03 * (t / PITCH);
      drawLogo(ctx, { x: 960, y: 542, scale: settle, progress: 0.16 + 0.84 * ramp(t, 0, 0.75), sprites: env.sprites, spin });
    } else if (t < CALL - 1e-6) this.pitch(ctx, t - PITCH, env);
    else this.call(ctx, t - CALL, env, spin);
  },

  backdrop(ctx, t) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    ctx.save();
    ctx.translate(960, 420);
    for (let i = 0; i < 18; i++) {
      const angle = (i / 18) * Math.PI * 2 + t * 0.09;
      const wide = 0.05 + 0.05 * noise(i + 3);
      const ray = ctx.createRadialGradient(0, 0, 80, 0, 0, 1250);
      ray.addColorStop(0, i % 2 ? "rgba(255, 90, 31, 0.26)" : "rgba(190, 110, 255, 0.2)");
      ray.addColorStop(1, "rgba(11, 13, 18, 0)");
      ctx.fillStyle = ray;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.arc(0, 0, 1250, angle - wide, angle + wide);
      ctx.fill();
    }
    ctx.restore();
    for (let i = 0; i < 46; i++) {
      const size = 4 + 9 * noise(i + 50);
      const y = HEIGHT + 20 - ((noise(i + 9) * HEIGHT + t * (50 + 130 * noise(i + 70))) % (HEIGHT + 40));
      ctx.fillStyle = [COLOR.hot, COLOR.gold, ...COLOR.players][i % 6];
      ctx.globalAlpha = 0.5;
      ctx.fillRect(noise(i) * WIDTH, y, size, size);
    }
    ctx.globalAlpha = 1;
  },

  burst(ctx, t) {
    ctx.save();
    ctx.translate(960, 500);
    const k = ramp(t, 0, 0.55);
    if (k < 1) {
      ctx.strokeStyle = COLOR.gold;
      ctx.lineWidth = 60 * (1 - k);
      ctx.beginPath();
      ctx.arc(0, 0, 200 + 1100 * out(k), 0, Math.PI * 2);
      ctx.stroke();
    }
    for (let i = 0; i < 90; i++) {
      const life = ramp(t, 0, 0.9 + 0.7 * noise(i + 1));
      if (life >= 1) continue;
      const angle = noise(i + 11) * Math.PI * 2;
      const far = 260 + (500 + 700 * noise(i + 21)) * out(life);
      ctx.save();
      ctx.translate(Math.cos(angle) * far, Math.sin(angle) * far * 0.7 + 260 * life * life);
      ctx.rotate(angle + t * 7);
      const size = (12 + 26 * noise(i + 31)) * (1 - life);
      ctx.fillStyle = [COLOR.hot, COLOR.gold, COLOR.win, ...COLOR.players][i % 7];
      ctx.fillRect(-size / 2, -size / 2, size, size);
      ctx.restore();
    }
    ctx.restore();
  },

  /** A level lands tile by tile, then the four agents of the recorded Opus 5.6 team run drop in and play. */
  pitch(ctx, t, env) {
    const { grid } = this.states[0];
    const { sheep, players } = blend(this.states, Math.max(0, t - BEAT - 0.3) / 0.075, [4, 4]);
    const leave = inOut(ramp(t, BAR - 0.14, BAR));
    ctx.save();
    ctx.translate(1400 + 900 * leave, 560);
    ctx.rotate(0.05);
    ctx.translate(-4 * TILE, -4 * TILE);
    ctx.imageSmoothingEnabled = false;
    grid.forEach((row, y) => [...row].forEach((cell, x) => {
      const k = ramp(t, 0.02 * (x + y), 0.02 * (x + y) + 0.18);
      if (k <= 0) return;
      const size = TILE * outBack(k);
      const [cx, cy] = [(x + 0.5) * TILE, (y + 0.5) * TILE - 160 * (1 - out(k))];
      ctx.fillStyle = cell === "~" ? COLOR.water : (x + y) % 2 ? COLOR.grass : "#458549";
      ctx.fillRect(cx - size / 2, cy - size / 2, size + 1, size + 1);
      const art = cell === "#" ? env.sprites.wall : cell === "P" ? env.sprites.pen : null;
      if (art) ctx.drawImage(art, 0, 0, 128, 128, cx - size / 2, cy - size / 2, size, size);
    }));
    const frame = Math.floor(t * 9);
    const cast = [
      ...sheep.map((one) => ({ ...one, at: 0.17 + one.value * 0.05 })),
      ...players.map((one, player) => ({ ...one, player, gone: 0, at: BEAT - 0.12 + player * 0.06 })),
    ].sort((a, b) => a.y - b.y);
    for (const { x, y, value, player, at, gone } of cast) {
      const k = ramp(t, at, at + 0.16);
      if (k <= 0 || gone > 0.85) continue;
      const land = Math.exp(-Math.max(0, t - at - 0.16) / 0.07) * (k >= 1);
      const hop = k >= 1 ? 0.12 * Math.abs(Math.sin((t / BEAT) * Math.PI)) : 0;
      const style = { frame, lift: 3 * (1 - k * k) + hop, squash: 0.3 * land };
      const at2 = [(x + 0.5) * TILE, (y + 0.5) * TILE];
      if (value) drawSheep(ctx, env.sprites, ...at2, TILE * 1.15 * (1 - gone), { value, ...style });
      else drawCarrot(ctx, env.sprites, ...at2, TILE * 1.2, { player, ...style });
    }
    ctx.restore();

    const lines = [
      ["YOUR LEVEL.", 0, 280, 790, COLOR.paper, "#4a4c58"],
      ["AI AGENTS", BEAT, 500, 790, COLOR.hot, "#7d1f04"],
      ["PLAY IT.", BEAT + 0.06, 660, 640, COLOR.hot, "#7d1f04"],
      ["OPEN SOURCE.", 2 * BEAT, 880, 790, COLOR.gold, "#6b4a00"],
    ];
    for (const [text, at, y, width, fill, side] of lines) {
      const k = ramp(t, at - 0.01, at + 0.18);
      if (k <= 0) continue;
      ctx.save();
      ctx.translate(96 - 1100 * leave, y);
      ctx.globalAlpha = clamp(k * 5);
      const size = lerp(1.6, 1, outBack(k));
      ctx.scale(size, size);
      slab(ctx, text, 0, 0, width, { fill, side, align: "left" });
      ctx.restore();
    }
  },

  call(ctx, t, env, spin) {
    const k = ramp(t, 0, 0.1);
    const shade = ctx.createLinearGradient(0, 380, 0, HEIGHT);
    shade.addColorStop(0, "rgba(11, 13, 18, 0)");
    shade.addColorStop(0.5, "rgba(11, 13, 18, 0.8)");
    ctx.fillStyle = shade;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);

    ctx.save();
    ctx.translate(480, 262);
    drawLoop(ctx, { sprites: env.sprites, spin, rx: 370, ry: 190, width: 58, size: 128 });
    ctx.restore();
    slab(ctx, "COOPERATIVE", 960, 190, 640, { align: "left", side: "#4a4c58" });
    slab(ctx, "GAME EVALS", 960, 310, 864, { align: "left", side: "#4a4c58" });
    slab(ctx, "FOREVER", 960, 420, 600, { align: "left", fill: COLOR.hot, side: "#7d1f04" });

    ctx.save();
    ctx.translate(960, 660);
    const size = lerp(1.25, 1, out(k));
    ctx.scale(size, size);
    slab(ctx, "AUTHOR AN EVAL TODAY", 0, 0, 1728, { fill: COLOR.gold, side: "#6b4a00" });
    ctx.restore();

    ctx.save();
    ctx.translate(960, 860);
    ctx.fillStyle = "#151821";
    ctx.strokeStyle = COLOR.hot;
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(-860, -121, 1720, 242, 40);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = COLOR.paper;
    ctx.textAlign = "center";
    ctx.font = `700 60px "${FONT.mono}"`;
    ctx.fillText(REPO[0], 0, -38);
    ctx.font = `700 90px "${FONT.mono}"`;
    ctx.fillText(REPO[1], 0, 68);
    ctx.restore();
  },
};
