"use strict";
// Every picture of Wickerwood, drawn by code. Two techniques do nearly all of it: `rod`, a single willow stick
// with bark and a light edge, and `weave`, a shape filled with basket work and bound around its rim.
// Everything here returns SVG text made only from this file's own numbers and names.

const INK = "#2a1c14";
const WILLOW = {
  gold: ["#6b4420", "#b27a36", "#e0b266"], red: ["#5a2418", "#a4482c", "#dd8457"], green: ["#34431c", "#6d8234", "#aebd62"],
  grey: ["#3b3a3e", "#77757a", "#b9b6b4"], dark: ["#241a1c", "#4a3834", "#7e6354"], pale: ["#8b7452", "#cbb589", "#f3e6c2"],
  blue: ["#27414f", "#50808f", "#9cc6c9"], plum: ["#3a2032", "#74405c", "#b27a90"], ember: ["#7a2410", "#dd5a22", "#ffb84d"],
};
const SEASON = {
  spring: { sky: "#dbe8b5", far: "#a9c27a", near: "#5c7c3a", soil: "#3f5227", leaf: "#7fb13c", ink: "#2d3a18" },
  summer: { sky: "#fbdc7d", far: "#e3ab45", near: "#86853a", soil: "#5a5524", leaf: "#f0a81e", ink: "#4a3410" },
  autumn: { sky: "#f3bd86", far: "#d47d48", near: "#9c4a2b", soil: "#5d2d20", leaf: "#d9531e", ink: "#4c1f12" },
  winter: { sky: "#d3e3ea", far: "#9dbac8", near: "#5f7f92", soil: "#38505f", leaf: "#5fa8c7", ink: "#1f3541" },
  none: { sky: "#e8dcc0", far: "#c9b68c", near: "#8d7650", soil: "#5a4931", leaf: "#8d7650", ink: "#3a2d1a" },
};

const fix = (n) => Math.round(n * 10) / 10;
const line = (points) => points.map(([x, y], i) => `${i ? "L" : "M"}${fix(x)} ${fix(y)}`).join("");
// A smooth curve through points.
function curve(points) {
  let d = `M${fix(points[0][0])} ${fix(points[0][1])}`;
  for (let i = 0; i < points.length - 1; i++) {
    const [p0, p1, p2, p3] = [points[i - 1] ?? points[i], points[i], points[i + 1], points[i + 2] ?? points[i + 1]];
    d += `C${fix(p1[0] + (p2[0] - p0[0]) / 6)} ${fix(p1[1] + (p2[1] - p0[1]) / 6)} ${fix(p2[0] - (p3[0] - p1[0]) / 6)} ${fix(p2[1] - (p3[1] - p1[1]) / 6)} ${fix(p2[0])} ${fix(p2[1])}`;
  }
  return d;
}

function rod(d, width = 6, tone = "gold") {
  const [dark, mid, light] = WILLOW[tone], s = `fill="none" stroke-linecap="round" stroke-linejoin="round"`;
  return `<path d="${d}" ${s} stroke="${INK}" stroke-width="${fix(width + 3)}"/><path d="${d}" ${s} stroke="${dark}" stroke-width="${width}"/>` +
    `<path d="${d}" ${s} stroke="${mid}" stroke-width="${fix(width * 0.72)}" transform="translate(-.4 -.8)"/>` +
    `<path d="${d}" ${s} stroke="${light}" stroke-width="${fix(width * 0.24)}" stroke-dasharray="${fix(width * 2.4)} ${fix(width * 0.9)}" transform="translate(-1 ${fix(-width * 0.2)})"/>`;
}
const stick = (points, width, tone) => rod(curve(points), width, tone);

// Basket patterns, one for each tone. They live once in the page and are used by name.
function patterns() {
  return Object.entries(WILLOW).map(([name, [dark, mid, light]]) => {
    const strand = (x, y) => `<g transform="translate(${x} ${y})"><path d="M-2 3.500C0 .2 3 -.3 8 -.3S16 .2 18 3.500C16 6.800 13 7.300 8 7.300S0 6.800 -2 3.500Z" fill="${mid}" stroke="${INK}" stroke-width=".9"/><path d="M2 2Q8 .8 13 1.800" fill="none" stroke="${light}" stroke-width="1.500" stroke-linecap="round"/></g>`;
    return `<pattern id="w-${name}" width="24" height="16" patternUnits="userSpaceOnUse"><rect width="24" height="16" fill="${dark}"/>` +
      [-2.5, 9.5, 21.5].map((x) => `<rect x="${x}" width="5" height="16" fill="${mid}" stroke="${INK}" stroke-width=".9"/><rect x="${x + 1}" width="1.400" height="16" fill="${light}" opacity=".6"/>`).join("") +
      `${strand(4, 0.5)}${strand(-8, 8.5)}${strand(16, 8.5)}</pattern>`;
  }).join("");
}

let clips = 0;
// Basket work inside a closed path: the weave, a shadow on the side away from the light, and a bound rim.
function weave(d, tone = "gold", rim = 5) {
  const id = `c${++clips}`;
  return `<clipPath id="${id}"><path d="${d}"/></clipPath><g clip-path="url(#${id})"><path d="${d}" fill="url(#w-${tone})"/>` +
    `<path d="${d}" fill="none" stroke="${INK}" stroke-opacity=".42" stroke-width="26" transform="translate(9 11)"/></g>${rod(d, rim, tone)}`;
}
const oval = (x, y, a, b) => `M${x - a} ${y}A${a} ${b} 0 1 1 ${x + a} ${y}A${a} ${b} 0 1 1 ${x - a} ${y}Z`;
const glow = (x, y, r, tone = "#ffd35a") => `<circle cx="${x}" cy="${y}" r="${r * 1.9}" fill="${tone}" opacity=".28"/><circle cx="${x}" cy="${y}" r="${r}" fill="${tone}" stroke="${INK}" stroke-width="2.4"/><circle cx="${x - r * 0.25}" cy="${y - r * 0.3}" r="${fix(r * 0.35)}" fill="#fff8dc"/>`;
const leaf = (x, y, size, turn, colour) => `<g transform="translate(${fix(x)} ${fix(y)}) rotate(${fix(turn)}) scale(${size})"><path d="M0 0C5 -9 17 -10 26 0C17 9 5 8 0 0Z" fill="${colour}" stroke="${INK}" stroke-width="${fix(1.8 / size)}"/><path d="M2 0H21" stroke="${INK}" stroke-opacity=".5" stroke-width="${fix(1.1 / size)}"/></g>`;
const fan = (x, y, count, from, to, long, width, tone) => Array.from({ length: count }, (_, i) => {
  const a = ((from + ((to - from) * i) / (count - 1)) * Math.PI) / 180;
  return stick([[x, y], [x + Math.cos(a + 0.12) * long * 0.55, y + Math.sin(a + 0.12) * long * 0.55], [x + Math.cos(a) * long, y + Math.sin(a) * long]], width, tone);
}).join("");

// Bodies stand on y = 200 in a box 240 wide. Foes look to the left, the walker to the right.
const BODIES = {
  walker: () => stick([[104, 150], [96, 176], [92, 200]], 9) + stick([[128, 150], [136, 176], [142, 200]], 9) +
    weave("M88 92C84 124 90 150 116 156C142 150 148 124 144 92C130 82 102 82 88 92Z") + stick([[92, 98], [70, 118], [64, 142]], 8) +
    stick([[142, 98], [168, 108], [186, 92]], 8) + stick([[186, 142], [188, 92], [184, 30]], 6, "pale") + leaf(184, 34, 0.9, -60, "#8fbf46") + leaf(185, 42, 0.8, -140, "#6fa036") +
    weave(oval(116, 58, 27, 25), "pale", 5) + fan(112, 36, 5, 200, 320, 26, 3.4, "gold") + `<ellipse cx="126" cy="58" rx="4.6" ry="6.4" fill="${INK}"/><ellipse cx="108" cy="58" rx="4.2" ry="6" fill="${INK}"/><circle cx="127.500" cy="56" r="1.600" fill="#fff"/><circle cx="109.500" cy="56" r="1.500" fill="#fff"/>` +
    `<path d="M110 71Q118 77 126 70" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round"/>` + stick([[92, 88], [116, 98], [142, 87]], 7, "green") + leaf(98, 92, 0.9, 120, "#8fbf46"),
  bogling: () => stick([[92, 170], [84, 188], [74, 200]], 9, "green") + stick([[150, 170], [156, 188], [168, 200]], 9, "green") +
    weave("M62 140C58 94 92 74 122 76C158 78 184 104 180 142C176 176 142 184 118 184C92 184 66 172 62 140Z", "green", 6) + stick([[68, 134], [44, 146], [32, 130]], 7, "green") + stick([[176, 134], [198, 150], [206, 172]], 7, "green") +
    glow(94, 116, 12, "#f5e663") + glow(128, 112, 15, "#f5e663") + `<circle cx="91" cy="117" r="4.500" fill="${INK}"/><circle cx="124" cy="114" r="5.500" fill="${INK}"/>` +
    `<path d="M80 148Q110 170 146 146L138 158L130 152L122 162L112 155L102 161L95 153Z" fill="${INK}"/>` + fan(120, 80, 4, 235, 310, 30, 4, "green") + leaf(100, 58, 0.8, -110, "#7fa33c"),
  gloomcap: () => weave("M104 118C100 150 96 178 92 196H152C146 178 142 150 140 118Z", "pale", 5) + weave("M44 116C48 66 88 40 124 40C164 42 198 72 202 118C172 134 74 134 44 116Z", "plum", 6) +
    [[88, 78, 9], [128, 62, 11], [166, 88, 8], [118, 100, 6]].map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#efd7c8" stroke="${INK}" stroke-width="2.400"/>`).join("") +
    `<path d="M102 146l14 6M138 146l-10 6" stroke="${INK}" stroke-width="5" stroke-linecap="round"/><ellipse cx="121" cy="174" rx="7" ry="9" fill="${INK}"/>` + [[52, 146], [70, 168], [186, 150], [174, 176]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="5" fill="#b27a90" opacity=".75"/>`).join(""),
  ember_vole: () => stick([[176, 172], [204, 176], [214, 150], [204, 134]], 5, "dark") + weave("M56 166C62 128 106 116 140 124C172 130 188 152 184 176C178 194 92 198 70 188C58 184 50 178 56 166Z", "red", 5) +
    stick([[88, 188], [82, 200]], 7, "dark") + stick([[156, 188], [162, 200]], 7, "dark") + weave(oval(84, 130, 14, 15), "red", 4) + glow(76, 158, 6.5, "#ffdf6a") + `<circle cx="50" cy="170" r="6" fill="${INK}"/>` +
    `<path d="M118 126C112 104 130 100 124 78C146 92 142 108 150 104C152 92 160 92 160 84C176 104 168 124 160 130Z" fill="#dd5a22" stroke="${INK}" stroke-width="3"/><path d="M130 124C128 112 138 108 136 98C148 108 150 118 148 126Z" fill="#ffcf57"/>` + fan(56, 172, 3, 160, 200, 24, 1.6, "dark"),
  mudlark: () => stick([[112, 164], [108, 184], [96, 200]], 5, "ember") + stick([[134, 164], [136, 184], [128, 200]], 5, "ember") +
    weave("M66 120C80 90 128 84 154 108C178 124 206 124 218 112C212 148 168 172 126 170C90 168 66 150 66 120Z", "dark", 5) + weave("M112 116C136 108 164 124 176 140C152 152 122 148 112 116Z", "blue", 4) +
    weave(oval(78, 92, 25, 23), "dark", 5) + `<path d="M56 88L22 98L56 102Z" fill="#e39a35" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>` + glow(72, 86, 7) + `<circle cx="70" cy="86" r="2.800" fill="${INK}"/>` + fan(86, 70, 3, 270, 320, 22, 3, "dark") +
    [[36, 124], [48, 146]].map(([x, y]) => `<path d="M${x} ${y}q7 12 0 17q-8 -5 0 -17Z" fill="#6b4a30" stroke="${INK}" stroke-width="2"/>`).join(""),
  bramble_hog: () => fan(136, 132, 13, 188, 352, 92, 4.4, "dark") + stick([[88, 178], [84, 200]], 11, "dark") + stick([[160, 180], [166, 200]], 11, "dark") + weave("M46 150C52 104 108 84 152 92C196 100 216 136 206 170C196 194 92 196 66 184C52 178 44 166 46 150Z", "plum", 6) +
    weave(oval(54, 156, 22, 19), "red", 5) + `<circle cx="46" cy="156" r="3.600" fill="${INK}"/><circle cx="60" cy="156" r="3.600" fill="${INK}"/>` + glow(84, 132, 7.5, "#ff9a4d") + `<path d="M72 118l22 8" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>` +
    stick([[62, 172], [46, 182], [42, 164]], 5, "pale") + [[120, 74], [164, 66], [196, 92]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="7" fill="#8e2f5a" stroke="${INK}" stroke-width="2.400"/>`).join(""),
  fog_weasel: () => stick([[184, 176], [214, 160], [218, 116], [196, 92]], 13, "grey") + weave("M64 92C88 74 110 92 112 118C116 142 158 134 182 152C200 168 192 192 172 194H108C84 192 78 160 74 134C72 122 58 116 64 92Z", "grey", 5) +
    weave("M34 92C40 66 74 56 94 70C106 84 98 106 80 110C62 112 42 108 34 92Z", "grey", 5) + stick([[76, 66], [72, 46], [84, 58]], 5, "grey") + glow(66, 82, 6, "#bff0ea") + `<circle cx="36" cy="93" r="4.500" fill="${INK}"/><path d="M42 102L70 104" stroke="${INK}" stroke-width="3"/>` + stick([[104, 188], [92, 200]], 8, "grey") + stick([[168, 190], [180, 200]], 8, "grey") +
    `<g fill="none" stroke="#eef6f4" stroke-linecap="round" stroke-width="7" opacity=".72"><path d="M16 178Q48 162 78 176T140 172"/><path d="M96 198Q130 184 160 198T226 190"/><path d="M8 140Q26 130 44 140"/></g>`,
  stump: () => stick([[72, 176], [56, 190], [38, 200]], 12, "dark") + stick([[166, 176], [184, 190], [204, 200]], 12, "dark") + stick([[116, 184], [116, 200]], 12, "dark") + weave("M66 82C72 118 70 150 60 186H180C168 150 168 118 174 82Z", "dark", 6) +
    `<ellipse cx="120" cy="82" rx="55" ry="20" fill="#d6b27a" stroke="${INK}" stroke-width="4"/><g fill="none" stroke="#8d6034" stroke-width="2.600"><ellipse cx="120" cy="82" rx="41" ry="14"/><ellipse cx="119" cy="82" rx="26" ry="9"/><ellipse cx="118" cy="82" rx="11" ry="4"/></g>` +
    stick([[66, 120], [36, 110], [24, 84]], 9, "dark") + stick([[174, 120], [204, 112], [218, 134]], 9, "dark") + leaf(24, 84, 0.9, -70, "#7fa33c") + glow(100, 128, 8, "#f1b13c") + glow(138, 128, 8, "#f1b13c") + `<path d="M92 160Q120 146 148 160L140 168H100Z" fill="${INK}"/><path d="M160 78L176 40L188 46L170 82Z" fill="#a9adb0" stroke="${INK}" stroke-width="3"/>` + stick([[180, 44], [204, 18]], 6, "pale"),
  wasp_lantern: () => stick([[120, 48], [120, 22]], 5, "dark") + `<g fill="#e9f3ef" fill-opacity=".8" stroke="${INK}" stroke-width="2.600"><path d="M144 82C172 36 222 44 214 74C206 98 166 98 144 92Z"/><path d="M96 82C68 36 18 44 26 74C34 98 74 98 96 92Z"/></g>` +
    `<circle cx="120" cy="112" r="62" fill="#ffd35a" opacity=".25"/>` + weave("M88 66H152C174 96 170 140 148 158H92C70 140 66 96 88 66Z", "gold", 6) + `<path d="M98 92H142C152 108 150 126 140 138H100C90 126 88 108 98 92Z" fill="#ffd35a" stroke="${INK}" stroke-width="3"/><path d="M106 108l12 5M136 108l-12 5" stroke="${INK}" stroke-width="5" stroke-linecap="round"/><path d="M110 126h22" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>` +
    stick([[80, 78], [160, 78]], 7, "dark") + stick([[82, 148], [158, 148]], 7, "dark") + `<path d="M108 162L120 200L132 162Z" fill="${INK}"/>` + fan(120, 52, 2, 235, 305, 34, 3, "dark"),
  hollow_stag: () => ["M86 58", "M100 58"].map((_, i) => { const s = i ? 1 : -1, x = i ? 98 : 74; return stick([[x, 60], [x + s * 14, 34], [x + s * 30, 8]], 6, "pale") + stick([[x + s * 12, 36], [x + s * 34, 34]], 4.5, "pale") + stick([[x + s * 6, 48], [x - s * 8, 24]], 4.5, "pale"); }).join("") +
    stick([[112, 150], [108, 176], [104, 200]], 8) + stick([[132, 152], [136, 178], [130, 200]], 8) + stick([[178, 148], [186, 174], [180, 200]], 8) + stick([[194, 142], [206, 170], [204, 200]], 8) +
    weave("M96 104C124 96 180 92 204 112C216 134 204 158 180 160C148 164 118 160 104 146C94 134 88 116 96 104Z", "gold", 6) + `<path d="M130 112C150 104 178 108 186 122C188 140 168 148 150 146C132 142 122 126 130 112Z" fill="${INK}"/>` + glow(156, 128, 7, "#8fe0c4") + weave("M70 70C82 56 104 60 108 76L118 116L98 122L90 96L62 104C50 100 50 88 58 82Z", "gold", 5) + glow(82, 80, 5.5, "#8fe0c4") + `<circle cx="56" cy="94" r="4" fill="${INK}"/>`,
  mire_mother: () => `<ellipse cx="120" cy="196" rx="112" ry="14" fill="#4a3a26" stroke="${INK}" stroke-width="3"/>` + weave("M54 194C40 150 58 104 84 88C100 62 146 62 160 90C190 108 202 152 188 194Z", "blue", 6) + fan(122, 74, 9, 160, 380, 58, 4, "green") + [[58, 74], [84, 40], [160, 38], [184, 72]].map(([x, y], i) => leaf(x, y, 0.8, i * 50 - 130, "#6d8234")).join("") +
    stick([[62, 132], [28, 144], [18, 178]], 9, "blue") + stick([[184, 132], [214, 146], [224, 178]], 9, "blue") + weave(oval(122, 100, 34, 30), "blue", 5) + glow(108, 96, 8, "#d8ec7a") + glow(136, 96, 8, "#d8ec7a") + `<path d="M102 116Q122 128 142 116" fill="none" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>` +
    [[92, 156], [122, 164], [152, 156]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="10" fill="#d8ec7a" fill-opacity=".85" stroke="${INK}" stroke-width="2.600"/><circle cx="${x - 1}" cy="${y + 1}" r="4" fill="${INK}"/>`).join(""),
  feller: () => stick([[92, 160], [84, 182], [76, 200]], 14, "dark") + stick([[148, 160], [158, 182], [166, 200]], 14, "dark") + weave("M66 78C60 120 70 158 92 170H150C174 158 184 120 176 78C150 64 92 64 66 78Z", "red", 7) + stick([[72, 86], [48, 112], [58, 142]], 12, "red") + stick([[172, 86], [200, 104], [184, 136]], 12, "red") +
    stick([[36, 176], [62, 120], [88, 20]], 8, "pale") + `<path d="M74 34C50 22 34 28 20 6C14 40 30 72 66 78Z" fill="#b9bfc2" stroke="${INK}" stroke-width="4" stroke-linejoin="round"/><path d="M20 6C14 40 30 72 66 78" fill="none" stroke="#f4f7f7" stroke-width="4"/>` +
    weave("M92 46C92 22 152 22 152 46V74C140 88 104 88 92 74Z", "dark", 5) + `<path d="M78 40C96 26 150 26 166 40L160 48H84Z" fill="#54281d" stroke="${INK}" stroke-width="4"/>` + glow(110, 58, 6.5, "#ff7a3c") + glow(134, 58, 6.5, "#ff7a3c") + fan(122, 72, 7, 45, 135, 34, 4, "gold") + stick([[74, 138], [122, 150], [170, 138]], 8, "dark") + `<rect x="112" y="138" width="20" height="18" rx="3" fill="#d9a441" stroke="${INK}" stroke-width="3"/>`,
};

// Card pictures: 160 by 96, over a ground in the card's season.
const drop = (x, y, s, colour) => `<path d="M${x} ${y - 9 * s}C${x + 8 * s} ${y + 2 * s} ${x + 6 * s} ${y + 9 * s} ${x} ${y + 9 * s}C${x - 6 * s} ${y + 9 * s} ${x - 8 * s} ${y + 2 * s} ${x} ${y - 9 * s}Z" fill="${colour}" stroke="${INK}" stroke-width="2.200"/>`;
const slash = (x, y, long, turn, colour = "#fff") => `<path transform="translate(${x} ${y}) rotate(${turn})" d="M0 0Q${long / 2} -9 ${long} 0Q${long / 2} -2 0 0Z" fill="${colour}" opacity=".9"/>`;
const burr = (x, y, r) => Array.from({ length: 9 }, (_, i) => { const a = (i * Math.PI * 2) / 9; return `<path d="M${fix(x)} ${fix(y)}L${fix(x + Math.cos(a) * r * 1.7)} ${fix(y + Math.sin(a) * r * 1.7)}" stroke="${INK}" stroke-width="2.600" stroke-linecap="round"/>`; }).join("") + `<circle cx="${x}" cy="${y}" r="${r}" fill="#9a7b35" stroke="${INK}" stroke-width="2.200"/>`;
const flake = (x, y, r) => [0, 60, 120].map((a) => `<path transform="translate(${x} ${y}) rotate(${a})" d="M${-r} 0H${r}M${-r * 0.6} ${-r * 0.3}L${-r * 0.75} 0L${-r * 0.6} ${r * 0.3}M${r * 0.6} ${-r * 0.3}L${r * 0.75} 0L${r * 0.6} ${r * 0.3}" fill="none" stroke="#f7fcff" stroke-width="2.800" stroke-linecap="round"/>`).join("");
const shield = (tone) => weave("M56 22C70 28 90 28 104 22C108 52 98 76 80 86C62 76 52 52 56 22Z", tone, 5);
const PICTURES = {
  twig_jab: () => stick([[26, 74], [70, 54], [122, 28]], 8) + stick([[84, 48], [92, 30]], 4) + leaf(92, 32, 0.6, -70, "#8fbf46") + slash(100, 24, 48, -24) + slash(104, 44, 40, -10),
  bark_up: () => shield("dark") + stick([[62, 40], [98, 40]], 4, "gold") + stick([[62, 58], [96, 58]], 4, "gold"),
  turn_the_leaf: () => leaf(44, 58, 1.7, -28, "#8fbf46") + leaf(82, 60, 1.7, 14, "#d9531e") + `<path d="M46 30Q80 4 114 28" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/><path d="M120 18L118 38L100 32Z" fill="${INK}"/>`,
  sapling_shove: () => stick([[40, 90], [58, 60], [92, 44]], 9, "green") + leaf(90, 44, 1.2, -10, "#a4cf55") + leaf(82, 46, 1, -70, "#7fb13c") + leaf(60, 60, 0.9, -110, "#a4cf55") + slash(112, 30, 34, 10) + slash(116, 52, 30, 26),
  green_tangle: () => [[20, 1], [40, -1], [60, 1], [76, -1]].map(([y, s]) => stick([[18, y], [50, y + s * 16], [84, y - s * 14], [142, y + s * 10]], 5, "green")).join("") + leaf(52, 30, 0.8, -40, "#a4cf55") + leaf(100, 62, 0.8, 30, "#a4cf55"),
  fresh_shoots: () => [44, 66, 88, 112].map((x, i) => stick([[x, 92], [x + 3, 66], [x - 2, 46 - (i % 2) * 14]], 5, "green") + leaf(x - 2, 48 - (i % 2) * 14, 0.8, -50, "#b8dd68") + leaf(x - 2, 50 - (i % 2) * 14, 0.7, -140, "#8fbf46")).join(""),
  nest: () => [62, 82, 100].map((x, i) => `<ellipse cx="${x}" cy="${50 - (i % 2) * 5}" rx="11" ry="14" fill="#bfe0dc" stroke="${INK}" stroke-width="2.600"/>`).join("") + weave("M30 54C46 62 114 62 130 54C126 80 102 88 80 88C58 88 34 80 30 54Z", "gold", 6) + stick([[24, 60], [44, 50]], 3) + stick([[118, 52], [140, 60]], 3),
  sunlash: () => `<circle cx="46" cy="40" r="22" fill="#fff0a8" stroke="${INK}" stroke-width="3"/>` + Array.from({ length: 9 }, (_, i) => `<path transform="translate(46 40) rotate(${i * 40})" d="M27 0H37" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`).join("") + stick([[60, 50], [88, 74], [112, 40], [142, 64]], 7, "ember"),
  swarm: () => [[40, 34], [74, 22], [106, 40], [60, 62], [94, 70], [126, 64]].map(([x, y]) => `<g transform="translate(${x} ${y})"><ellipse cx="-2" cy="-9" rx="6" ry="8" fill="#eef6f1" stroke="${INK}" stroke-width="1.800"/><ellipse rx="11" ry="7" fill="#f2b526" stroke="${INK}" stroke-width="2.400"/><path d="M-3 -7V7M4 -6V6" stroke="${INK}" stroke-width="3"/></g>`).join(""),
  smoulder: () => stick([[34, 82], [82, 76], [128, 84]], 9, "dark") + stick([[42, 70], [84, 84], [122, 70]], 9, "dark") + `<path d="M56 74C46 50 70 44 66 20C90 36 86 50 94 44C98 36 104 34 104 28C120 48 114 66 104 76Z" fill="#dd5a22" stroke="${INK}" stroke-width="3"/><path d="M72 74C68 60 82 54 80 42C94 54 96 66 92 74Z" fill="#ffcf57"/>`,
  long_day: () => `<path d="M34 70A46 46 0 0 1 126 70Z" fill="#fff0a8" stroke="${INK}" stroke-width="3"/>` + Array.from({ length: 7 }, (_, i) => { const a = Math.PI + (i * Math.PI) / 6; return `<path d="M${fix(80 + Math.cos(a) * 52)} ${fix(70 + Math.sin(a) * 52)}L${fix(80 + Math.cos(a) * 64)} ${fix(70 + Math.sin(a) * 64)}" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`; }).join("") + stick([[14, 74], [80, 70], [146, 74]], 7),
  leafstorm: () => [[24, 30, 20], [58, 20, -20], [98, 26, 30], [40, 58, -30], [80, 54, 10], [116, 58, -40], [62, 82, 24], [104, 82, -14]].map(([x, y, t], i) => leaf(x, y, 0.95, t, ["#d9531e", "#f0a81e", "#a4482c"][i % 3])).join("") + slash(12, 44, 130, -8, "#fff4dc"),
  conkers: () => [[54, 56], [104, 46]].map(([x, y]) => `<path d="M${x} ${y}L${x + 10} 6" stroke="${INK}" stroke-width="3"/><circle cx="${x}" cy="${y}" r="20" fill="#8c3a1c" stroke="${INK}" stroke-width="3"/><ellipse cx="${x - 5}" cy="${y - 8}" rx="8" ry="6" fill="#ecca94"/>`).join("") + slash(72, 74, 30, -30),
  husk: () => shield("red") + fan(80, 54, 8, 0, 315, 30, 3, "pale"),
  windfall: () => [[50, 62, "#c9402a"], [84, 68, "#e0a02e"], [112, 58, "#c9402a"]].map(([x, y, c]) => `<circle cx="${x}" cy="${y}" r="17" fill="${c}" stroke="${INK}" stroke-width="3"/><path d="M${x} ${y - 16}q2 -8 7 -11" fill="none" stroke="${INK}" stroke-width="3"/><circle cx="${x - 6}" cy="${y - 6}" r="4" fill="#fff" opacity=".6"/>`).join("") + leaf(56, 36, 0.7, -30, "#8fbf46") + slash(18, 24, 60, 8),
  icicle: () => [[46, 60], [68, 84], [92, 66], [114, 48]].map(([x, y], i) => `<path d="M${x - 11} 10H${x + 11}L${x + (i % 2) * 2} ${y}Z" fill="#c4e8f2" stroke="${INK}" stroke-width="2.800" stroke-linejoin="round"/><path d="M${x - 5} 14L${x - 1} ${y - 18}" stroke="#fff" stroke-width="3" stroke-linecap="round"/>`).join("") + stick([[20, 10], [80, 8], [140, 10]], 8, "grey"),
  frostbite: () => `<path d="M34 24Q80 44 126 24L116 46L104 36L94 50L80 40L66 50L56 36L44 46Z" fill="#e6f6fb" stroke="${INK}" stroke-width="2.800" stroke-linejoin="round"/><path d="M40 84Q80 64 120 84L110 62L98 72L88 58L80 68L70 58L60 72L50 62Z" fill="#e6f6fb" stroke="${INK}" stroke-width="2.800" stroke-linejoin="round"/>` + flake(80, 54, 11),
  snowdrift: () => `<path d="M8 92C20 58 48 60 60 70C72 40 110 40 120 66C136 60 150 74 154 92Z" fill="#f4fbfd" stroke="${INK}" stroke-width="3"/><path d="M30 80Q44 70 56 82M84 62Q98 54 108 66" fill="none" stroke="#a5c6d3" stroke-width="4" stroke-linecap="round"/>` + flake(34, 30, 10) + flake(78, 24, 8) + flake(126, 32, 10),
  deep_roots: () => `<rect y="38" width="160" height="58" fill="#3a2a1c"/>` + stick([[80, 4], [80, 40]], 13) + stick([[80, 38], [50, 56], [40, 90]], 7) + stick([[80, 38], [76, 64], [84, 92]], 7) + stick([[80, 38], [110, 54], [122, 88]], 7) + stick([[52, 58], [28, 62]], 4) + stick([[108, 56], [138, 60]], 4),
  lean_in: () => weave("M34 16C50 22 66 22 80 16C84 48 74 74 57 84C40 74 30 48 34 16Z", "gold", 5) + slash(88, 28, 48, 0) + slash(92, 48, 54, 0) + slash(86, 68, 44, 0),
  pull_the_burrs: () => burr(52, 60, 12) + burr(84, 72, 9) + burr(112, 34, 12) + `<path d="M62 50Q80 24 98 32" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="7 6" stroke-linecap="round"/>`,
  old_growth: () => weave("M58 96C66 60 62 30 54 2H108C100 30 98 60 108 96Z", "dark", 6) + stick([[62, 34], [36, 18], [18, 22]], 6, "dark") + stick([[102, 28], [126, 14], [146, 20]], 6, "dark") + `<ellipse cx="81" cy="48" rx="8" ry="11" fill="${INK}"/>` + leaf(18, 24, 0.7, -160, "#7fa33c") + leaf(142, 20, 0.7, -20, "#7fa33c"),
  whole_year: () => ["spring", "summer", "autumn", "winter"].map((s, i) => `<path transform="translate(80 48) rotate(${i * 90 - 45})" d="M0 0L36 0A36 36 0 0 1 0 36Z" fill="${SEASON[s].leaf}" stroke="${INK}" stroke-width="2.600"/>`).join("") + rod(oval(80, 48, 38, 38), 6),
  mud: () => `<path d="M14 84C20 56 48 62 58 48C70 30 100 38 108 56C132 54 150 68 148 86Z" fill="#5d4029" stroke="${INK}" stroke-width="3"/><ellipse cx="70" cy="62" rx="10" ry="5" fill="#8a6442"/>` + drop(40, 34, 0.9, "#5d4029") + drop(118, 30, 0.7, "#5d4029"),
};

// Charms and places: 64 by 64.
const SIGNS = {
  moss_coat: () => weave("M20 14L28 10H36L44 14L56 28L48 34V56H16V34L8 28Z", "green", 4),
  crow_feather: () => `<path d="M14 56C18 30 32 12 52 6C54 26 42 46 22 52Z" fill="#2d2b3a" stroke="${INK}" stroke-width="3"/><path d="M12 58L46 14" stroke="#8d8aa6" stroke-width="2.600"/>`,
  queen_bee: () => `<ellipse cx="24" cy="22" rx="11" ry="15" fill="#eef6f1" stroke="${INK}" stroke-width="2.400" transform="rotate(-30 24 22)"/><ellipse cx="34" cy="38" rx="21" ry="13" fill="#f2b526" stroke="${INK}" stroke-width="3"/><path d="M28 26V50M37 25V51M46 29V46" stroke="${INK}" stroke-width="4"/><path d="M8 26l3 -9l5 5l4 -7l3 9Z" fill="#ffdf6a" stroke="${INK}" stroke-width="2"/>`,
  knotted_rope: () => stick([[6, 32], [22, 32], [40, 20], [44, 34], [30, 44], [24, 30], [42, 32], [58, 32]], 8, "pale"),
  clay_cup: () => `<path d="M14 18H46L42 52C36 58 24 58 18 52Z" fill="#c26b3c" stroke="${INK}" stroke-width="3"/><path d="M46 24C60 24 58 42 44 42" fill="none" stroke="${INK}" stroke-width="8"/><path d="M46 24C60 24 58 42 44 42" fill="none" stroke="#c26b3c" stroke-width="3.500"/><ellipse cx="30" cy="18" rx="16" ry="5" fill="#8fd0c9" stroke="${INK}" stroke-width="2.600"/>`,
  sundial: () => `<ellipse cx="32" cy="42" rx="27" ry="14" fill="#c9c3b4" stroke="${INK}" stroke-width="3"/><path d="M32 42L32 12L48 44Z" fill="#e0b266" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/><path d="M12 42h6M46 50l5 3M20 51l-4 3" stroke="${INK}" stroke-width="3"/>`,
  growth_ring: () => `<circle cx="32" cy="32" r="26" fill="#d6b27a" stroke="${INK}" stroke-width="4"/><g fill="none" stroke="#8d6034" stroke-width="3"><circle cx="32" cy="32" r="18"/><circle cx="31" cy="32" r="11"/><circle cx="30" cy="32" r="4"/></g>`,
  rain_barrel: () => weave("M14 16H50C56 28 56 42 50 56H14C8 42 8 28 14 16Z", "gold", 4) + `<ellipse cx="32" cy="16" rx="18" ry="6" fill="#6fb3c4" stroke="${INK}" stroke-width="3"/>`,
  fight: () => stick([[12, 52], [50, 12]], 6) + stick([[52, 52], [14, 12]], 6, "red"),
  elite: () => stick([[26, 46], [12, 30], [14, 8]], 5, "pale") + stick([[38, 46], [52, 30], [50, 8]], 5, "pale") + weave(oval(32, 46, 12, 12), "gold", 4) + `<circle cx="28" cy="46" r="2.400" fill="${INK}"/><circle cx="36" cy="46" r="2.400" fill="${INK}"/>`,
  rest: () => stick([[12, 54], [52, 50]], 6, "dark") + stick([[12, 48], [52, 55]], 6, "dark") + `<path d="M22 48C14 32 30 28 28 10C46 22 50 38 42 48Z" fill="#dd5a22" stroke="${INK}" stroke-width="3"/><path d="M29 48C26 40 33 36 33 28C40 36 40 42 37 48Z" fill="#ffcf57"/>`,
  market: () => weave("M8 30H56L50 56H14Z", "gold", 4) + stick([[12, 30], [32, 6], [52, 30]], 5) + `<circle cx="26" cy="28" r="6" fill="#c9402a" stroke="${INK}" stroke-width="2.200"/><circle cx="39" cy="28" r="6" fill="#8fbf46" stroke="${INK}" stroke-width="2.200"/>`,
  charm: () => stick([[32, 4], [32, 20]], 3.5, "pale") + rod(oval(32, 38, 18, 18), 5) + `<path d="M32 26L36 35L46 38L36 41L32 50L28 41L18 38L28 35Z" fill="#ffd35a" stroke="${INK}" stroke-width="2.200" stroke-linejoin="round"/>`,
  boss: () => stick([[20, 60], [40, 10]], 6, "pale") + `<path d="M36 14C24 8 14 12 6 2C2 24 14 38 30 38Z" fill="#b9bfc2" stroke="${INK}" stroke-width="3" stroke-linejoin="round" transform="translate(6 6)"/>`,
  acorn: () => `<path d="M16 28C16 48 26 58 32 60C38 58 48 48 48 28Z" fill="#c98a3c" stroke="${INK}" stroke-width="3"/>` + weave("M10 28C10 12 54 12 54 28C44 34 20 34 10 28Z", "dark", 3) + `<path d="M32 14V5" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`,
  sap: () => `<path d="M32 4C48 26 54 36 50 46C44 62 20 62 14 46C10 36 16 26 32 4Z" fill="#f0a81e" stroke="${INK}" stroke-width="3.400"/><path d="M22 42C20 34 26 26 30 20" fill="none" stroke="#fff2c0" stroke-width="5" stroke-linecap="round"/>`,
  guard: () => weave("M10 8C22 13 42 13 54 8C57 34 48 52 32 60C16 52 7 34 10 8Z", "gold", 4),
};
const MARKS = { vigour: "#c9402a", roots: "#7d5a34", thorns: "#4f6b2a", damp: "#4a86a8", cracked: "#8a4a2c", burrs: "#9a7b35", brittle: "#b0607c", chilled: "#5fa8c7" };

const svg = (box, inside, label = "") => `<svg viewBox="0 0 ${box}" ${label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"'}>${inside}</svg>`;
const base = (key) => key.replace(/\+$/, "");
const body = (kind) => svg("240 206", (BODIES[kind] ?? BODIES.bogling)());
const sign = (key) => svg("64 64", (SIGNS[key] ?? SIGNS.charm)());
function picture(key, season) {
  const s = SEASON[season || "none"];
  return svg("160 96", `<rect width="160" height="96" fill="${s.sky}"/><path d="M0 60Q40 40 84 58T160 50V96H0Z" fill="${s.far}"/><path d="M0 80Q50 66 100 80T160 76V96H0Z" fill="${s.near}"/>${(PICTURES[base(key)] ?? PICTURES.twig_jab)()}`);
}

// The wheel of the year: a wreath of willow with a leaf for each season. It turns so that the present is on top.
function wheel() {
  const names = ["spring", "summer", "autumn", "winter"], parts = names.map((name, i) => {
    const s = SEASON[name], a = i * 90;
    return `<g transform="rotate(${a} 100 100)"><path d="M100 100L${fix(100 - 70 * Math.SQRT1_2)} ${fix(100 - 70 * Math.SQRT1_2)}A70 70 0 0 1 ${fix(100 + 70 * Math.SQRT1_2)} ${fix(100 - 70 * Math.SQRT1_2)}Z" fill="${s.sky}" stroke="${INK}" stroke-width="3"/><path d="M100 100L${fix(100 - 34 * Math.SQRT1_2)} ${fix(100 - 34 * Math.SQRT1_2)}A34 34 0 0 1 ${fix(100 + 34 * Math.SQRT1_2)} ${fix(100 - 34 * Math.SQRT1_2)}Z" fill="${s.far}"/>` +
      `<g transform="translate(70 34) scale(.38)">${{ spring: leaf(80, 100, 2.6, -120, s.leaf) + leaf(80, 100, 2.6, -60, "#a4cf55"), summer: `<circle cx="80" cy="60" r="34" fill="#f0a81e" stroke="${INK}" stroke-width="6"/>`, autumn: leaf(46, 62, 2.6, 0, s.leaf), winter: flake(80, 62, 42).replaceAll("#f7fcff", "#2f6b88") }[name]}</g></g>`;
  }).join("");
  const wreath = [0, 1].map((k) => rod(Array.from({ length: 73 }, (_, i) => { const a = (i * Math.PI) / 36, r = 82 + Math.sin(i * 0.98 + k * Math.PI) * 4; return `${i ? "L" : "M"}${fix(100 + Math.cos(a) * r)} ${fix(100 + Math.sin(a) * r)}`; }).join(""), 7, k ? "red" : "gold")).join("");
  return svg("200 200", `<g id="turning">${parts}</g>${wreath}<circle cx="100" cy="100" r="12" fill="#e0b266" stroke="${INK}" stroke-width="4"/>`);
}

// The name, bent from sticks.
function title() {
  const L = {
    W: [30, [[2, 6], [8, 38], [15, 16], [22, 38], [28, 6]]], I: [8, [[4, 6], [4, 38]]], C: [24, [[21, 11], [12, 6], [3, 21], [11, 38], [22, 33]]],
    K: [24, [[4, 6], [4, 38]], [[21, 6], [5, 23], [21, 38]]], E: [20, [[18, 7], [4, 7], [4, 37], [18, 37]], [[5, 21], [15, 21]]], R: [23, [[4, 38], [4, 7], [18, 9], [17, 21], [5, 23], [20, 38]]],
    O: [26, [[13, 6], [23, 21], [13, 38], [3, 21], [13, 6]]], D: [24, [[4, 7], [4, 37], [17, 33], [20, 18], [4, 7]]],
  };
  let x = 6, out = "";
  [..."WICKERWOOD"].forEach((c, i) => {
    const [wide, ...strokes] = L[c];
    out += `<g transform="translate(${x} ${4 + (i % 2) * 2}) rotate(${(i % 3) - 1} 12 20)">${strokes.map((p) => rod(c === "O" || c === "C" ? curve(p) : line(p), 5, i === 5 ? "red" : "gold")).join("")}</g>`;
    x += wide + 7;
  });
  return svg(`${x + 4} 60`, `<g transform="translate(0 9)">${out}` + leaf(48, 8, 0.6, -50, "#8fbf46") + "</g>", "Wickerwood");
}

// The wood behind a fight: hanging withies and trunks, three layers deep.
function wood(season, night) {
  const s = SEASON[season], trunk = (x, w, colour) => `<path d="M${x} 0Q${x + w * 0.3} 190 ${x - w * 0.5} 330H${x + w * 1.6}Q${x + w * 0.9} 190 ${x + w} 0Z" fill="${colour}"/>`;
  const withy = (x, long, colour) => `<path d="M${x} -4Q${x + 12} ${long * 0.6} ${x - 6} ${long}" fill="none" stroke="${colour}" stroke-width="3"/>` + (season === "winter" ? "" : Array.from({ length: 6 }, (_, i) => `<ellipse cx="${fix(x + 4 + (i % 2 ? 7 : -7))}" cy="${fix((long * (i + 1)) / 7)}" rx="9" ry="3.400" fill="${i % 2 ? s.leaf : s.near}" transform="rotate(${i % 2 ? 40 : -40} ${fix(x + 4 + (i % 2 ? 7 : -7))} ${fix((long * (i + 1)) / 7)})"/>`).join(""));
  return `<svg viewBox="0 0 1200 400" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><rect width="1200" height="400" fill="${s.sky}"/><circle cx="610" cy="120" r="${night ? 46 : 74}" fill="${night ? "#f3f0d6" : "#fff"}" opacity="${night ? 1 : 0.5}"/>` +
    [70, 210, 330, 470, 720, 850, 990, 1120].map((x) => trunk(x, 22, s.far)).join("") + `<path d="M0 262Q300 222 620 256T1200 240V400H0Z" fill="${s.far}"/>` + [20, 400, 790, 1090].map((x) => trunk(x, 52, s.near)).join("") +
    [120, 180, 262, 310, 540, 660, 742, 900, 962, 1040, 1160].map((x, i) => withy(x, 90 + ((i * 47) % 90), s.near)).join("") + `<path d="M0 318Q280 286 600 312T1200 300V400H0Z" fill="${s.near}"/><path d="M0 352Q360 332 700 350T1200 344V400H0Z" fill="${s.soil}"/>` +
    (season === "winter" ? `<path d="M0 318Q280 286 600 312T1200 300V312Q900 312 600 326T0 330Z" fill="#f4fbfd"/>` : "") + (night ? `<rect width="1200" height="400" fill="#1b1a3a" opacity=".62"/>` : "") + `</svg>`;
}
