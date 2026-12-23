// Film-wide finishing, in one WebGL pass over the finished 2D frame: bloom, chromatic aberration, shake, cut
// transitions, vignette and grain. Everything is a function of film time. Away from a hit each pixel maps to
// itself, so small text stays sharp.
import { HEIGHT, WIDTH } from "../timeline.js";
import { noise, ramp } from "./ease.js";

const CUT_IN = 0.08;
const CUT_OUT = 0.12;
const MAX_HITS = 0.6; // Seconds after which a hit has faded out.

const VERTEX = `#version 300 es
out vec2 uv;
void main() {
  vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  uv = p;
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;

const HEAD = `#version 300 es
precision highp float;
in vec2 uv;
out vec4 color;
uniform sampler2D source;
`;

const BRIGHT = `${HEAD}
void main() {
  vec3 c = texture(source, uv).rgb;
  float peak = max(c.r, max(c.g, c.b));
  color = vec4(c * smoothstep(0.76, 1.0, peak), 1.0);
}`;

const BLUR = `${HEAD}
uniform vec2 stride;
void main() {
  vec3 sum = texture(source, uv).rgb * 0.1964826;
  sum += (texture(source, uv + stride * 1.4117647).rgb + texture(source, uv - stride * 1.4117647).rgb) * 0.2969069;
  sum += (texture(source, uv + stride * 3.2941176).rgb + texture(source, uv - stride * 3.2941176).rgb) * 0.0944703;
  sum += (texture(source, uv + stride * 5.1764706).rgb + texture(source, uv - stride * 5.1764706).rgb) * 0.0103813;
  color = vec4(sum, 1.0);
}`;

const FINISH = `${HEAD}
uniform sampler2D near;
uniform sampler2D far;
uniform vec2 shake;
uniform vec2 whip;
uniform float punch, zoom, split, bloom, flash, vignette, grain, seed;
float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
vec3 look(vec2 p) {
  vec2 d = (p - 0.5) * split;
  return vec3(texture(source, p + d).r, texture(source, p).g, texture(source, p - d).b);
}
void main() {
  vec2 p = (uv - 0.5) / punch + 0.5 + shake;
  vec2 smear = (p - 0.5) * zoom + whip;
  vec3 c = vec3(0.0);
  if (dot(smear, smear) > 1e-9) {
    float jitter = hash(gl_FragCoord.xy + 7.0);
    for (int i = 0; i < 20; i++) c += look(p - smear * ((float(i) + jitter) / 20.0 - 0.5));
    c /= 20.0;
  } else {
    c = look(p);
  }
  c += (texture(near, p).rgb * 0.45 + texture(far, p).rgb * 0.75) * bloom * (1.0 - c);
  c += flash * vec3(1.0, 0.86, 0.72);
  vec2 v = uv - 0.5;
  c *= 1.0 - vignette * smoothstep(0.42, 0.86, length(v * vec2(1.12, 1.0)));
  c += (hash(gl_FragCoord.xy + seed) - 0.5) * grain;
  color = vec4(c, 1.0);
}`;

/** Only cuts and the hits that scenes ask for move the picture. `extra` holds `{ time, power }` in film seconds. */
function schedule(scenes, extra) {
  const cuts = scenes.slice(1).map(({ start }) => ({ time: start, power: 0.6 }));
  return [...cuts, ...extra].sort((a, b) => a.time - b.time);
}

/**
 * The effect settings at one moment, kept apart from the drawing so they can be read and tested on their own. `calm` is
 * for a bright film: a trace of grain and nothing else. Its scenes fade in and out themselves.
 */
export function settings(time, hits, scenes, calm = false) {
  if (calm) {
    const grain = 0.012; // Just enough to keep the gradient from banding.
    const seed = Math.floor(time * 30 + 1e-6) % 997;
    return { shake: [0, 0], whip: [0, 0], punch: 1, zoom: 0, split: 0, bloom: 0, flash: 0, vignette: 0, grain, seed };
  }
  let kick = 0;
  let glow = 0;
  let x = 0;
  let y = 0;
  for (const hit of hits) {
    const dt = time - hit.time;
    if (dt < -1e-6 || dt > MAX_HITS) continue;
    const fade = hit.power * Math.exp(-dt / 0.075) * (1 - dt / MAX_HITS);
    glow += hit.power * Math.exp(-dt / 0.14) * (1 - dt / MAX_HITS);
    if (hit.power < 0.3) continue;
    kick += fade;
    const angle = noise(hit.time) * Math.PI * 2;
    const swing = fade * 16 * Math.cos(dt * 88);
    x += Math.cos(angle) * swing;
    y += Math.sin(angle + dt * 21) * swing;
  }
  let smear = 0;
  let index = 0;
  let side = 1;
  for (let i = 1; i < scenes.length; i++) {
    const dt = time - scenes[i].start;
    if (dt < -CUT_IN || dt > CUT_OUT) continue;
    index = i;
    side = dt < -1e-6 ? 1 : -1;
    smear = dt < -1e-6 ? ramp(dt, -CUT_IN, 0) ** 2 : (1 - ramp(dt, 0, CUT_OUT)) ** 2;
  }
  const whips = index % 2 === 0;
  if (kick < 0.02) kick = x = y = 0;
  return {
    shake: [Math.round(x) / WIDTH, Math.round(y) / HEIGHT],
    punch: 1 + 0.022 * Math.min(kick, 1.4) + (whips ? 0 : 0.16 * smear),
    zoom: whips ? 0 : 0.3 * smear,
    whip: [whips ? 0.22 * smear * (index % 4 ? side : -side) : 0, 0],
    split: 0.005 * Math.min(kick, 1.4) + 0.004 * smear,
    bloom: 0.3 + 0.4 * Math.min(glow, 1.2),
    flash: side < 0 ? 0.1 * smear : 0,
    vignette: 0.34,
    grain: 0.02,
    seed: Math.floor(time * 30 + 1e-6) % 997,
  };
}

/** Returns `apply(source, time)`, which draws the finished frame of `source` into `canvas`. `scenes` is the film's timeline. */
export function createPost(canvas, { scenes, calm, hits: extra = [] }) {
  const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, depth: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error("WebGL 2 is needed for post.js");
  const hits = schedule(scenes, extra);

  const program = (fragment) => {
    const made = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
      gl.attachShader(made, shader);
    }
    gl.linkProgram(made);
    if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(made));
    return { made, at: (name) => gl.getUniformLocation(made, name) };
  };
  const texture = () => {
    const made = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, made);
    for (const [key, value] of [
      [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
      [gl.TEXTURE_WRAP_S, gl.MIRRORED_REPEAT], [gl.TEXTURE_WRAP_T, gl.MIRRORED_REPEAT],
    ]) gl.texParameteri(gl.TEXTURE_2D, key, value);
    return made;
  };
  const target = (divide) => {
    const [width, height] = [Math.round(WIDTH / divide), Math.round(HEIGHT / divide)];
    const image = texture();
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    const buffer = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, buffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, image, 0);
    return { width, height, image, buffer };
  };

  const [bright, blur, finish] = [program(BRIGHT), program(BLUR), program(FINISH)];
  const frame = texture();
  const [nearA, nearB, farA, farB] = [target(4), target(4), target(12), target(12)];
  gl.bindVertexArray(gl.createVertexArray());

  const pass = (shader, images, into, set = () => {}) => {
    gl.useProgram(shader.made);
    Object.entries(images).forEach(([name, image], unit) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, image);
      gl.uniform1i(shader.at(name), unit);
    });
    set(shader);
    gl.bindFramebuffer(gl.FRAMEBUFFER, into?.buffer ?? null);
    gl.viewport(0, 0, into?.width ?? WIDTH, into?.height ?? HEIGHT);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  const soften = (from, spare, onto) => {
    pass(blur, { source: from.image }, spare, (s) => gl.uniform2f(s.at("stride"), 1 / spare.width, 0));
    pass(blur, { source: spare.image }, onto, (s) => gl.uniform2f(s.at("stride"), 0, 1 / onto.height));
  };

  return (source, time) => {
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, frame);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    pass(bright, { source: frame }, nearA);
    soften(nearA, nearB, nearA);
    soften(nearA, farB, farA);
    soften(farA, farB, farA);
    pass(finish, { source: frame, near: nearA.image, far: farA.image }, null, (shader) => {
      for (const [name, value] of Object.entries(settings(time, hits, scenes, calm))) {
        if (Array.isArray(value)) gl.uniform2f(shader.at(name), ...value);
        else gl.uniform1f(shader.at(name), value);
      }
    });
  };
}
