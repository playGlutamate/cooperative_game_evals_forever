"use strict";
// GLSL ES 3.00. `COMMON` holds what every lit surface shares: sky colours, light from the world's volume, shadows.

const COMMON = `#version 300 es
precision highp float; precision highp int; precision highp sampler3D;
precision highp sampler2DArray; precision highp sampler2DShadow;
uniform mat4 uView, uShadowMat;
uniform vec3 uEye, uSunDir, uLightDir, uLightCol, uZenith, uHorizon, uSunCol, uGround, uVolume, uHeart, uWorld, uKeeper;
uniform float uTime, uDay, uNight, uWave, uWind, uSun, uTwilight, uCaveFill, uLantern;
uniform sampler2D uNoise;
const float UNDER = ${UNDER}.0;
float hash12(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 skyGlow(vec3 d) {
  float up = max(d.y, 0.), s = max(dot(d, uSunDir), 0.);
  vec3 c = mix(uHorizon, uZenith, pow(smoothstep(-.02, .6, up), .55));
  float low = exp(-abs(d.y) * 6.);
  c += uSunCol * uSun * (pow(s, 6.) * .16 * (low + .25) + pow(s, 60.) * .35);
  c += vec3(1., .34, .16) * uTwilight * pow(s, 3.) * low * .55;
  return c;
}`;

const LIGHT = `
uniform sampler3D uLightA, uLightB;
uniform sampler2DShadow uShadow;
// cut is 1 on a face that only a cutaway shows: it touches no air, so it has no light of its own.
struct Lit { vec3 lamp; float sky; float cut; float near; };
Lit lightAt(vec3 p) {
  vec3 q = ((p + vec3(1., UNDER + 1., 1.)) / uVolume).xzy; // stored x, z, y
  vec4 a = texture(uLightA, q); float s = texture(uLightB, q).r, w = max(a.a, .04);
  vec3 lamp = a.rgb / w;
  float bright = max(lamp.r, max(lamp.g, lamp.b));
  vec3 hue = mix(lamp / max(bright, .01), vec3(1.), .3);
  float flick = .93 + .07 * sin(uTime * 9. + p.x * 2.1) * sin(uTime * 13.7 + p.z * 1.7);
  // A little light goes with the keeper underground, so that a run without torches can be watched.
  vec3 near = p - uKeeper - vec3(0., 1.2, 0.);
  // Where the ground is cut open it is a lantern: what is hollow glows, and the rock around it stays dark.
  float close = exp(-dot(near, near) * .06);
  vec3 fill = vec3(1., .86, .66) * (uCaveFill * .55 + uLantern * .62) * close;
  return Lit(fill + hue * hue * bright * bright * (.35 + bright * 1.1) * flick * 1.5, min(1., s / w), step(a.a, .02), close);
}
float shadowAt(vec3 p, vec3 n, float spread) {
  vec4 q = uShadowMat * vec4(p + n * .07, 1.); vec3 s = q.xyz * .5 + .5;
  if (s.z > 1. || any(lessThan(s.xy, vec2(0.))) || any(greaterThan(s.xy, vec2(1.)))) return 1.;
  float a = hash12(gl_FragCoord.xy) * 6.283, sum = 0.;
  mat2 r = mat2(cos(a), sin(a), -sin(a), cos(a)) * spread / float(textureSize(uShadow, 0).x);
  const vec2 P[6] = vec2[6](vec2(.0, .0), vec2(.9, .2), vec2(-.5, .8), vec2(-.7, -.6), vec2(.3, -.9), vec2(.35, .55));
  for (int i = 0; i < 6; i++) sum += texture(uShadow, vec3(s.xy + r * P[i] * 1.7, s.z - .0006));
  return sum / 6.;
}
float awake(vec3 p) { return uWave < 0. ? 0. : smoothstep(uWave, uWave - 7., distance(p, uHeart)); }
vec3 grade(vec3 c, vec3 p) {
  float life = awake(p), grey = dot(c, vec3(.3, .55, .15));
  c = mix(vec3(grey), c, .9 + life * .16);
  float ring = uWave < 0. ? 0. : exp(-pow((distance(p, uHeart) - uWave + 3.) * .55, 2.)) * smoothstep(110., 20., uWave);
  return c * (1. + life * .1) + vec3(1., .62, .34) * ring * .3;
}
vec3 fog(vec3 c, vec3 p, float sky) {
  vec3 d = p - uEye; float far = length(d);
  float amount = (1. - exp(-pow(max(0., far - 14.) * .0042, 1.7))) * .6;
  amount += (1. - exp(-far * .012)) * smoothstep(-2., -26., p.y) * .4;
  return mix(c, skyGlow(normalize(vec3(d.x, max(d.y, 0.) * .4, d.z))), clamp(amount, 0., .85) * smoothstep(.0, .5, sky));
}
vec3 ambient(vec3 n, float sky) {
  vec3 hemi = mix(uGround, mix(uHorizon, uZenith, .55), n.y * .5 + .5);
  hemi = mix(hemi, vec3(dot(hemi, vec3(.3, .5, .2))) * vec3(1.02, 1., .98), .42 * (1. - uNight));
  return hemi * sky * sky + vec3(.03, .028, .044);
}`;

const SWAY = `
vec3 sway(vec3 p, float amount) {
  vec2 w = vec2(sin(uTime * 1.7 + p.x * .6 + p.z * .35 + p.y * .4), cos(uTime * 1.3 + p.z * .7 - p.x * .2));
  w += .45 * vec2(sin(uTime * 4.1 + p.x * 2.3), cos(uTime * 3.7 + p.z * 2.1));
  return p + vec3(w.x, .25 * w.y, w.y) * amount * uWind;
}`;

const TERRAIN_IN = `
layout(location = 0) in ivec4 aPos; layout(location = 1) in uvec4 aData;
out vec3 vPos; out vec3 vUv; out float vShade; flat out int vNormal; flat out int vFlags;
const vec3 N[6] = vec3[6](vec3(1,0,0), vec3(-1,0,0), vec3(0,1,0), vec3(0,-1,0), vec3(0,0,1), vec3(0,0,-1));
void unpackTerrain() {
  vPos = vec3(aPos.xyz) / 16.; vUv = vec3(vec2(aData.yz) / 16., float(aPos.w));
  vNormal = int(aData.x & 15u); vShade = float(aData.x >> 4) / 3.; vFlags = int(aData.w);
}`;

const SHADERS = {
  terrain: [`${COMMON}${TERRAIN_IN}${SWAY}
void main() {
  unpackTerrain();
  if ((vFlags & ${FLAG.late}) != 0) {
    float open = uWave < 0. ? 0. : smoothstep(uWave - 1., uWave - 6., distance(vPos, uHeart));
    vPos.y -= (1. - open) * 1.2;
  }
  if ((vFlags & ${FLAG.sway}) != 0) vPos = sway(vPos, .05);
  gl_Position = uView * vec4(vPos, 1.);
}`, `${COMMON}${LIGHT}
in vec3 vPos; in vec3 vUv; in float vShade; flat in int vNormal; flat in int vFlags;
uniform sampler2DArray uTiles, uGlow; uniform vec4 uCrack;
uniform float uClear; // how wide leaves make room for the keeper, in blocks
uniform vec4 uCut; // the open side of a cutaway: which way it looks, and where it lies
const vec3 N[6] = vec3[6](vec3(1,0,0), vec3(-1,0,0), vec3(0,1,0), vec3(0,-1,0), vec3(0,0,1), vec3(0,0,-1));
out vec4 color;
void main() {
  vec4 tile = texture(uTiles, vUv);
  bool cut = (vFlags & ${FLAG.cutout}) != 0;
  if (cut && tile.a < .42) discard;
  // Leaves dissolve when they come close to the lens.
  if (cut && distance(vPos, uEye) < 2. + 3. * hash12(floor(gl_FragCoord.xy))) discard;
  // Between the lens and the keeper they make room, most of it around the keeper. The method clearedLeaf in live.js is the same.
  if (cut && uClear > 0.) {
    vec3 d = uKeeper + vec3(0., 1., 0.) - uEye; float t = dot(vPos - uEye, d) / dot(d, d);
    if (t < 1.05 && distance(vPos, uEye + d * t) < uClear * mix(.35, 1., clamp(t, 0., 1.)) * (.75 + .5 * hash12(floor(gl_FragCoord.xy)))) discard;
  }
  vec3 n = N[vNormal], base = pow(tile.rgb, vec3(2.2));
  if ((vFlags & ${FLAG.vary}) != 0) {
    float v = texture(uNoise, vPos.xz * .013).r, w = texture(uNoise, vPos.zx * .05 + vPos.y * .02).g;
    float life = awake(vPos);
    base *= mix(vec3(.86, .9, .72), vec3(1.42, 1.06, .6), smoothstep(.3, .7, v)) * (.82 + w * .36);
    base = mix(base, base * vec3(.95, 1.22, .72), life * .6);
  }
  Lit l = lightAt(vPos + n * .5);
  float sun = cut ? .72 : max(dot(n, uLightDir), 0.);
  if (sun > 0.) sun *= shadowAt(vPos, cut ? uLightDir : n, 1.) * smoothstep(.0, .35, l.sky);
  if (cut) sun *= 1. + pow(max(dot(normalize(vPos - uEye), uLightDir), 0.), 4.) * 1.1;
  bool sawn = dot(n, uCut.xyz) > .5 && abs(dot(vPos, abs(uCut.xyz)) - uCut.w) < .02;
  if (sawn || l.cut > .5) { sun = 0.; l.lamp = (vec3(.42, .37, .43) * (1. - .72 * uLantern) + vec3(.3, .23, .17) * uLantern * l.near) * (.75 + .25 * n.y); }
  float ao = mix(.38, 1., vShade * (.6 + .4 * vShade));
  vec3 c = base * (uLightCol * sun * mix(1., ao, .35) + ambient(n, l.sky) * ao + l.lamp * ao);
  c += base * texture(uGlow, vUv).r * 2.2;
  if (uCrack.w > 0. && all(lessThan(abs(floor(vPos - n * .5) - uCrack.xyz), vec3(.5)))) {
    vec2 q = floor(vUv.xy * 16.) / 16. - .47; float r = length(q), a = atan(q.y, q.x);
    float line = abs(fract(a * 1.115 + texture(uNoise, q * .23 + .31).r * 2.2) - .5);
    if (r < uCrack.w * .8 && line < .06 + (1. - r) * .035) c *= .25;
    c *= 1. + uCrack.w * .12;
  }
  color = vec4(fog(grade(c, vPos), vPos, l.sky), 1.);
}`],

  terrainShadow: [`${COMMON}${TERRAIN_IN}${SWAY}
void main() {
  unpackTerrain();
  if ((vFlags & ${FLAG.sway}) != 0) vPos = sway(vPos, .05);
  gl_Position = (vFlags & ${FLAG.late}) != 0 ? vec4(2., 2., 2., 1.) : uShadowMat * vec4(vPos, 1.);
}`, `${COMMON}
in vec3 vPos; in vec3 vUv; in float vShade; flat in int vNormal; flat in int vFlags;
uniform sampler2DArray uTiles;
void main() { if ((vFlags & ${FLAG.cutout}) != 0 && texture(uTiles, vUv).a < .42) discard; }`],

  // Bodies and particles: one cube, drawn many times.
  boxes: [`${COMMON}
layout(location = 0) in vec3 aPos; layout(location = 1) in vec4 aFace;
layout(location = 2) in vec4 aR0; layout(location = 3) in vec4 aR1; layout(location = 4) in vec4 aR2;
layout(location = 5) in vec4 aTint; layout(location = 6) in vec4 aLook;
uniform bool uToShadow;
out vec3 vPos; out vec3 vN; out vec3 vUv; out vec4 vTint; flat out vec3 vMid;
const vec3 N[6] = vec3[6](vec3(1,0,0), vec3(-1,0,0), vec3(0,1,0), vec3(0,-1,0), vec3(0,0,1), vec3(0,0,-1));
void main() {
  vec4 p = vec4(aPos, 1.); vec3 n = N[int(aFace.z)];
  vPos = vec3(dot(aR0, p), dot(aR1, p), dot(aR2, p)); vMid = vec3(aR0.w, aR1.w, aR2.w);
  mat3 m = transpose(mat3(aR0.xyz, aR1.xyz, aR2.xyz));
  vN = normalize(m[0] / dot(m[0], m[0]) * n.x + m[1] / dot(m[1], m[1]) * n.y + m[2] / dot(m[2], m[2]) * n.z);
  vUv = vec3(aFace.xy * aLook.z + aLook.w, int(aFace.z) == 4 ? aLook.x : aLook.y); vTint = aTint;
  gl_Position = (uToShadow ? uShadowMat : uView) * vec4(vPos, 1.);
}`, `${COMMON}${LIGHT}
in vec3 vPos; in vec3 vN; in vec3 vUv; in vec4 vTint; flat in vec3 vMid;
uniform sampler2DArray uTiles, uGlow; uniform bool uToShadow;
out vec4 color;
void main() {
  if (uToShadow) return;
  vec4 tile = texture(uTiles, vUv); vec3 base = pow(tile.rgb * vTint.rgb, vec3(2.2)), n = normalize(vN);
  Lit a = lightAt(vMid), b = lightAt(vMid + vec3(0., 1., 0.));
  float sky = max(a.sky, b.sky); vec3 lamp = max(a.lamp, b.lamp);
  float sun = max(dot(n, uLightDir), 0.);
  if (sun > 0.) sun *= shadowAt(vPos, n, 1.) * smoothstep(.0, .35, sky);
  float rim = pow(1. - max(dot(n, normalize(uEye - vPos)), 0.), 3.) * .35;
  vec3 c = base * (uLightCol * sun + ambient(n, sky) * 1.1 + lamp * (.75 + .25 * n.y) + .015);
  c += rim * (ambient(n, sky) + lamp * .5) * .6;
  c += base * (texture(uGlow, vUv).r * 2.6 * step(vTint.a, 9.) + vTint.a);
  color = vec4(fog(grade(c, vPos), vPos, sky), 1.);
}`],

  sky: [`${COMMON}
uniform mat4 uInverse; out vec3 vDir;
void main() {
  vec2 p = vec2(gl_VertexID == 1 ? 3. : -1., gl_VertexID == 2 ? 3. : -1.);
  vec4 q = uInverse * vec4(p, 1., 1.); vDir = q.xyz / q.w - uEye; gl_Position = vec4(p, 1., 1.);
}`, `${COMMON}
in vec3 vDir; out vec4 color;
void main() {
  vec3 d = normalize(vDir), c = skyGlow(d);
  float s = dot(d, uSunDir);
  c += uSunCol * smoothstep(.9988, .9993, s) * 14. * uSun;
  float moon = smoothstep(.99885, .9991, -s);
  if (uNight > 0.01) {
    float axis = uDay * 6.283; mat2 r = mat2(cos(axis), sin(axis), -sin(axis), cos(axis));
    vec3 e = d; e.xy = r * e.xy;
    vec3 a = abs(e); vec2 f = a.x > a.y && a.x > a.z ? e.yz / a.x : a.y > a.z ? e.xz / a.y : e.xy / a.z;
    vec2 cell = floor(f * 70.); float pick = hash12(cell + 7.);
    float star = pick > .955 ? smoothstep(.32, .0, length(fract(f * 70.) - .5)) : 0.;
    c += star * (.6 + .4 * sin(uTime * 2. + pick * 900.)) * uNight * smoothstep(-.02, .3, d.y) * vec3(.9, .95, 1.2) * 1.6;
    float milk = texture(uNoise, f * .23).r * exp(-pow((f.x + f.y * .5) * 1.7, 2.));
    c += milk * uNight * vec3(.10, .09, .22) * smoothstep(0., .4, d.y);
    // A quiet aurora, low in the north.
    float band = texture(uNoise, vec2(d.x * .35 + uTime * .004, .3)).r, h = d.y - .12 - band * .38;
    float curtain = smoothstep(0., .03, h) * exp(-h * 9.) * smoothstep(.1, -.7, d.z);
    c += curtain * mix(vec3(.12, .85, .55), vec3(.5, .25, .9), smoothstep(0., .22, h)) * uNight * (.35 + .65 * texture(uNoise, vec2(d.x * 1.9 + uTime * .01, .7)).g) * .5;
    c = mix(c, vec3(.9, .95, 1.1) * (1.5 - .5 * texture(uNoise, d.xy * 3.).r), moon * uNight);
  }
  if (d.y < .02) {
    // A sea of cloud far below the island.
    float t = (-58. - uEye.y) / min(d.y, -.002); vec2 p = uEye.xz + d.xz * t;
    float n = texture(uNoise, p * .0011 + uTime * .0006).r * .62 + texture(uNoise, p * .0043 - uTime * .0009).g * .38;
    vec3 lit = mix(uHorizon * .8 + uLightCol * .10, uZenith * .55 + uGround * .3, smoothstep(.62, .32, n));
    c = mix(c, lit, smoothstep(.02, -.16, d.y) * smoothstep(1700., 200., t));
  }
  color = vec4(c, 1.);
}`],

  clouds: [`${COMMON}
layout(location = 0) in vec3 aPos; layout(location = 1) in vec4 aFace; layout(location = 2) in vec4 aBox; layout(location = 3) in vec4 aSize;
out vec3 vPos; flat out int vN; out float vH;
void main() {
  vec3 p = aPos * aSize.xyz + aBox.xyz; p.x = mod(p.x + uTime * aBox.w + 260. - aPos.x * aSize.x, 520.) - 260. + aPos.x * aSize.x;
  p.xz += uWorld.xz * .5; vPos = p; vN = int(aFace.z); vH = aPos.y + .5; gl_Position = uView * vec4(p, 1.);
}`, `${COMMON}
in vec3 vPos; flat in int vN; in float vH; out vec4 color;
const vec3 N[6] = vec3[6](vec3(1,0,0), vec3(-1,0,0), vec3(0,1,0), vec3(0,-1,0), vec3(0,0,1), vec3(0,0,-1));
void main() {
  vec3 n = N[vN]; float sun = max(dot(n, uLightDir), 0.) * .8 + .2;
  vec3 c = uLightCol * sun * .34 + mix(uHorizon, uZenith, .3) * (.5 + .3 * vH);
  vec3 d = vPos - uEye; float far = length(d);
  color = vec4(mix(c, skyGlow(d / far), smoothstep(60., 270., far) * .75), .82 * smoothstep(290., 190., far) * smoothstep(30., 90., far));
}`],

  water: [`${COMMON}${TERRAIN_IN}
void main() {
  unpackTerrain();
  if (vNormal == 2) vPos.y += (sin(uTime * 1.4 + vPos.x * .9) + cos(uTime * 1.1 + vPos.z * .8)) * .025 - .03;
  gl_Position = uView * vec4(vPos, 1.);
}`, `${COMMON}${LIGHT}
in vec3 vPos; in vec3 vUv; in float vShade; flat in int vNormal; flat in int vFlags;
uniform sampler2D uScene, uDepth; uniform mat4 uInverse;
const vec3 N[6] = vec3[6](vec3(1,0,0), vec3(-1,0,0), vec3(0,1,0), vec3(0,-1,0), vec3(0,0,1), vec3(0,0,-1));
out vec4 color;
vec3 place(vec2 uv) { vec4 p = uInverse * vec4(vec3(uv, texture(uDepth, uv).r) * 2. - 1., 1.); return p.xyz / p.w; }
void main() {
  vec2 screen = vec2(textureSize(uScene, 0)), uv = gl_FragCoord.xy / screen;
  vec3 d = normalize(vPos - uEye), n = N[vNormal];
  if (vNormal == 2) {
    vec2 q = floor(vPos.xz * 16.) / 16.;
    vec2 w = texture(uNoise, q * .045 + uTime * .012).rg + texture(uNoise, q.yx * .09 - uTime * .017).gr - 1.;
    n = normalize(vec3(w.x * .28, 1., w.y * .28));
  }
  float deep = distance(place(uv), uEye) - distance(vPos, uEye);
  vec2 bent = uv + n.xz * .035 * clamp(deep, 0., 1.);
  vec3 below = place(bent); if (distance(below, uEye) < distance(vPos, uEye)) { bent = uv; below = place(uv); }
  float thick = max(0., distance(below, vPos));
  Lit l = lightAt(vPos + N[vNormal] * .5);
  float shade = shadowAt(vPos, N[vNormal], 1.5);
  vec3 clear = exp(-thick * vec3(.62, .2, .13));
  vec3 body = vec3(.03, .23, .27) * (ambient(vec3(0., 1., 0.), l.sky) + uLightCol * .35 * shade + l.lamp);
  vec3 c = texture(uScene, bent).rgb * clear + body * (1. - clear);
  vec3 r = reflect(d, n); r.y = abs(r.y); vec3 mirror = skyGlow(r) * l.sky;
  if (vNormal == 2) {
    float step = .5; vec3 p = vPos;
    for (int i = 0; i < 18; i++) {
      p += r * step; step *= 1.18;
      vec4 q = uView * vec4(p, 1.); vec2 s = q.xy / q.w * .5 + .5;
      if (q.w < 0. || any(lessThan(s, vec2(0.))) || any(greaterThan(s, vec2(1.)))) break;
      float behind = distance(p, uEye) - distance(place(s), uEye);
      if (behind > 0. && behind < step * 2.2) {
        vec2 rim = smoothstep(vec2(0.), vec2(.12), s) * smoothstep(vec2(1.), vec2(.88), s);
        mirror = mix(mirror, texture(uScene, s).rgb, rim.x * rim.y); break;
      }
    }
  }
  float fresnel = .03 + .97 * pow(1. - max(dot(-d, n), 0.), 5.);
  c = mix(c, mirror, fresnel * .9);
  c += uLightCol * pow(max(dot(r, uLightDir), 0.), 240.) * 5. * shade;
  if (vNormal == 2) {
    float edge = thick * max(.2, -d.y), lap = .2 + .16 * sin(uTime * 1.3 + texture(uNoise, vPos.xz * .06).r * 12.);
    c += step(edge, lap) * .32 * (ambient(vec3(0., 1., 0.), l.sky) + uLightCol * .5 * shade + l.lamp);
  }
  color = vec4(fog(grade(c, vPos), vPos, l.sky), 1.);
}`],
};

const SCREEN = `#version 300 es
precision highp float;
out vec2 uv; void main() { uv = vec2(gl_VertexID == 1 ? 2. : 0., gl_VertexID == 2 ? 2. : 0.); gl_Position = vec4(uv * 2. - 1., 0., 1.); }`;
const PIXEL = `#version 300 es
precision highp float; in vec2 uv; out vec4 color; uniform sampler2D uA, uB, uC; uniform vec2 uPixel;`;

Object.assign(SHADERS, {
  bright: [SCREEN, `${PIXEL}
void main() {
  vec3 c = vec3(0.);
  for (int i = 0; i < 4; i++) c += min(texture(uA, uv + uPixel * (vec2(i & 1, i >> 1) * 2. - 1.)).rgb, vec3(12.)) * .25;
  float l = max(c.r, max(c.g, c.b)); color = vec4(c * smoothstep(1.1, 3., l), 1.);
}`],
  down: [SCREEN, `${PIXEL}
void main() {
  vec3 c = texture(uA, uv).rgb * 4.;
  for (int i = 0; i < 4; i++) c += texture(uA, uv + uPixel * (vec2(i & 1, i >> 1) * 2. - 1.)).rgb;
  color = vec4(c / 8., 1.);
}`],
  up: [SCREEN, `${PIXEL}
void main() {
  vec3 c = vec3(0.);
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) c += texture(uA, uv + vec2(x, y) * uPixel).rgb * float((2 - abs(x)) * (2 - abs(y)));
  color = vec4(c / 16., 1.);
}`],
  // Light that streaks past whatever stands in front of the sun.
  rays: [SCREEN, `${PIXEL}
uniform vec3 uSunAt;
void main() {
  vec2 q = uv, d = (uSunAt.xy - uv) / 26.; float sum = 0., w = 1.;
  for (int i = 0; i < 26; i++) { q += d; sum += step(1., texture(uB, q).r) * w * smoothstep(.75, .0, distance(q, uSunAt.xy)); w *= .955; }
  color = vec4(vec3(sum / 26. * uSunAt.z), 1.);
}`],
  finish: [SCREEN, `${PIXEL}
uniform vec3 uRay; uniform float uExposure, uTime, uFade;
vec3 film(vec3 x) { return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main() {
  vec3 c = texture(uA, uv).rgb + texture(uB, uv).rgb * .55 + texture(uC, uv).r * uRay;
  c = film(c * uExposure);
  c = pow(c, vec3(1. / 2.2));
  c = mix(c, c * c * (3. - 2. * c), .28);
  float l = dot(c, vec3(.3, .6, .1));
  c = mix(vec3(l), c, 1.1); c += (vec3(.03, .0, .05) * (1. - l) + vec3(.02, .01, -.02) * l) * .6;
  vec2 v = uv - .5; c *= 1. - dot(v, v) * .55;
  c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233)) + fract(uTime)) * 43758.5) - .5) / 110.;
  color = vec4(c * uFade, dot(c, vec3(.3, .6, .1)));
}`],
  // Smooths edges after everything else (a short form of FXAA, written for this player).
  edges: [SCREEN, `${PIXEL}
void main() {
  vec4 m = texture(uA, uv);
  float nw = texture(uA, uv + vec2(-1, -1) * uPixel).a, ne = texture(uA, uv + vec2(1, -1) * uPixel).a;
  float sw = texture(uA, uv + vec2(-1, 1) * uPixel).a, se = texture(uA, uv + vec2(1, 1) * uPixel).a;
  float lo = min(m.a, min(min(nw, ne), min(sw, se))), hi = max(m.a, max(max(nw, ne), max(sw, se)));
  if (hi - lo < max(.04, hi * .14)) { color = vec4(m.rgb, 1.); return; }
  vec2 d = vec2((sw + se) - (nw + ne), (nw + sw) - (ne + se));
  d = clamp(d / (min(abs(d.x), abs(d.y)) + .03), -6., 6.) * uPixel;
  vec3 a = .5 * (texture(uA, uv - d / 6.).rgb + texture(uA, uv + d / 6.).rgb);
  vec3 b = a * .5 + .25 * (texture(uA, uv - d * .5).rgb + texture(uA, uv + d * .5).rgb);
  float l = dot(b, vec3(.3, .6, .1)); color = vec4(l < lo || l > hi ? a : b, 1.);
}`],
});
