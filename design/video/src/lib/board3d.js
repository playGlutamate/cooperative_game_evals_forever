// Level 1 as a real 3D scene. Geometry, colours and camera poses come from derived_tasks/multi_view/render,
// so what the trailer shows is the scene the ten task pictures were taken of. `fold` 0 is the flat 2D board.
import * as THREE from "three";
import { outlinePen } from "./chapter.js";
import { clamp, inOut, lerp, outBack, ramp } from "./ease.js";

const CELL = 128;
const FLAT_GRASS = [58, 122, 62];
const GRASS = [[92, 160, 84], [84, 150, 77]];
const FLAT_WATER = [70, 130, 200];
const WATER = [[70, 130, 200], [64, 122, 190]];
const GRASS_SIDE = [120, 92, 62];
const WATER_SIDE = [45, 88, 140];
const WALL_TOP = [232, 246, 212];
const GRID_LINE = "rgb(38,60,50)";
const WATER_LEVEL = -0.12;
const SLAB = 0.4;
// Light on the faces of a three.js box, in its own order: east, west, top, bottom, south, north.
const SHADE = [0.9, 0.72, 1, 0.5, 1, 0.8];
const HALF = 4;

// eye, target, horizontal field of view: VIEWS in render_views.py.
export const VIEWS = [
  [[0.5, 5.4, 1.3], [2.4, 2.2, 0.35], 50],
  [[7.0, 4.62, 1.15], [3.4, 4.75, 0.2], 48],
  [[7.3, 0.9, 1.5], [5.3, 3.4, 0.15], 48],
  [[0.3, 1.5, 1.15], [3.2, 3.5, 0.2], 48],
  [[4.3, 8.8, 2.6], [6.0, 4.0, 0.2], 44],
  [[3.2, -1.2, 2.6], [1.9, 3.0, 0.2], 42],
  [[4.9, 6.4, 2.8], [4.6, 4.3, 0.1], 52],
  [[-1.5, 5.6, 2.2], [2.2, 7.0, 0.0], 50],
  [[9.6, 5.0, 2.4], [6.0, 6.6, 0.0], 50],
  [[9.0, 2.6, 2.2], [4.8, 0.8, 0.2], 46],
];

const place = ([x, y, z]) => new THREE.Vector3(x - HALF, z, y - HALF);
const paint = (material, rgb, k = 1) =>
  material.color.setRGB((rgb[0] * k) / 255, (rgb[1] * k) / 255, (rgb[2] * k) / 255, THREE.SRGBColorSpace);
const mix = (a, b, k) => a.map((v, i) => lerp(v, b[i], k));

function sheet(draw, size = CELL) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingEnabled = false;
  draw(ctx);
  return canvas;
}

function texture(canvas, smooth = false) {
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.magFilter = smooth ? THREE.LinearFilter : THREE.NearestFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.anisotropy = 16;
  return map;
}

const flat = (options) => new THREE.MeshBasicMaterial({ toneMapped: false, ...options });
const decal = (map) => flat({ map, transparent: true, depthWrite: false });

function floorQuad(material, width = 1, depth = 1) {
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(width, depth), material);
  quad.rotation.x = -Math.PI / 2;
  return quad;
}

/** `_outline` in scene.py: the edge steps of the silhouette, coloured from just inside the ink line. */
function sides(canvas, top, middle, foot) {
  const { data } = canvas.getContext("2d").getImageData(0, 0, CELL, CELL);
  const pixel = (x, y) => {
    const i = (y * CELL + x) * 4;
    return x >= 0 && y >= 0 && x < CELL && y < CELL ? [data[i], data[i + 1], data[i + 2], data[i + 3]] : [0, 0, 0, 0];
  };
  const step = 4;
  const points = [];
  const colours = [];
  const colour = new THREE.Color();
  for (let y = top; y < CELL; y += step) {
    for (let x = 0; x < CELL; x += step) {
      const cx = x + 2;
      const cy = y + 2;
      if (pixel(cx, cy)[3] < 128) continue;
      for (const [nx, ny] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        if (pixel(cx + nx * step, cy + ny * step)[3] >= 128) continue;
        let best = [0, 0, 0];
        for (let n = 0; n < 24; n += 2) {
          const p = pixel(cx - nx * n, cy - ny * n);
          if (p[3] >= 128 && p[0] + p[1] + p[2] > best[0] + best[1] + best[2]) best = p;
        }
        const light = ny < 0 ? 1 : ny > 0 ? 0.55 : nx > 0 ? 0.9 : 0.72;
        colour.setRGB((best[0] * light) / 255, (best[1] * light) / 255, (best[2] * light) / 255, THREE.SRGBColorSpace);
        const x0 = nx === 1 ? x + step : x;
        const y0 = ny === 1 ? y + step : y;
        const [x1, y1] = nx ? [x0, y0 + step] : [x0 + step, y0];
        const a = [(x0 - middle) / CELL, (foot - y0) / CELL];
        const b = [(x1 - middle) / CELL, (foot - y1) / CELL];
        for (const [[px, py], z] of [[a, -0.5], [b, -0.5], [b, 0.5], [a, -0.5], [b, 0.5], [a, 0.5]]) {
          points.push(px, py, z);
          colours.push(colour.r, colour.g, colour.b);
        }
      }
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  geometry.setAttribute("color", new THREE.Float32BufferAttribute(colours, 3));
  return new THREE.Mesh(geometry, flat({ vertexColors: true, side: THREE.DoubleSide }));
}

function opaqueBox(canvas) {
  const { data } = canvas.getContext("2d").getImageData(0, 0, CELL, CELL);
  let [left, top, right, bottom] = [CELL, CELL, 0, 0];
  for (let i = 3; i < data.length; i += 4) {
    if (!data[i]) continue;
    const p = (i - 3) / 4;
    const x = p % CELL;
    const y = Math.floor(p / CELL);
    left = Math.min(left, x);
    right = Math.max(right, x + 1);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y + 1);
  }
  return [left, top, right, bottom];
}

/** A sprite with thickness. Its origin is the middle of its feet. */
function solid(body, digit, depth, top) {
  const [left, , right, foot] = opaqueBox(body);
  const middle = (left + right) / 2;
  const south = sheet((ctx) => {
    ctx.drawImage(body, 0, 0);
    if (digit) ctx.drawImage(digit, 0, 0);
  });
  const north = sheet((ctx) => {
    ctx.save();
    ctx.translate(CELL, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(body, 0, 0);
    ctx.restore();
    if (!digit) return;
    const [a, b, c, d] = opaqueBox(digit);
    ctx.drawImage(digit, a, b, c - a, d - b, CELL - c, b, c - a, d - b);
  });
  const group = new THREE.Group();
  for (const [canvas, side] of [[south, 1], [north, -1]]) {
    const face = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), flat({ map: texture(canvas), alphaTest: 0.5 }));
    face.position.set((CELL / 2 - middle) / CELL, (foot - CELL / 2) / CELL, side * 0.5);
    if (side < 0) face.rotation.y = Math.PI;
    group.add(face);
  }
  group.add(sides(body, top, middle, foot));
  group.userData = { middle: middle / CELL, foot: foot / CELL, depth };
  return group;
}

function rod(a, b, radius, material) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, a.distanceTo(b), 6), material);
  mesh.position.lerpVectors(a, b, 0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
  return mesh;
}

/** A camera body that looks along +z, with the cone it sees. */
function cameraRig([eye, target, fov]) {
  const rig = new THREE.Group();
  const body = new THREE.Group();
  const box = (w, h, d, rgb, z = 0, y = 0) => {
    const materials = SHADE.map((k) => {
      const m = flat({});
      paint(m, rgb, k);
      return m;
    });
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), materials);
    mesh.position.set(0, y, z);
    body.add(mesh);
  };
  box(0.62, 0.42, 0.42, [255, 90, 31], -0.3);
  box(0.24, 0.12, 0.24, [255, 210, 63], -0.3, 0.27);
  box(0.34, 0.34, 0.16, [24, 27, 36], -0.02);
  const glass = new THREE.Mesh(new THREE.CircleGeometry(0.13, 24), flat({ color: "#bfe6ff" }));
  glass.position.z = 0.065;
  body.add(glass);
  rig.add(body);

  const cone = new THREE.Group();
  const reach = 1.7;
  const w = Math.tan(THREE.MathUtils.degToRad(fov) / 2) * reach;
  const h = (w * 2) / 3;
  const tip = new THREE.Vector3(0, 0, 0.05);
  const corners = [[-w, -h], [w, -h], [w, h], [-w, h]].map(([x, y]) => new THREE.Vector3(x, y, reach));
  const glow = flat({ color: "#ffd23f", transparent: true, opacity: 0.2, side: THREE.DoubleSide, depthWrite: false });
  const edge = flat({ color: "#ffd23f", transparent: true });
  const faces = corners.flatMap((c, i) => [tip, c, corners[(i + 1) % 4]]);
  cone.add(new THREE.Mesh(new THREE.BufferGeometry().setFromPoints(faces), glow));
  corners.forEach((c, i) => cone.add(rod(tip, c, 0.016, edge), rod(c, corners[(i + 1) % 4], 0.022, edge)));
  rig.add(cone);
  rig.position.copy(place(eye));
  rig.lookAt(place(target));
  rig.userData = { body, cone, glow, edge };
  return rig;
}

/** Is the middle of this tile inside the picture that camera `index` took? */
export function inPicture(index, x, y) {
  const [eye, target, fov] = VIEWS[index];
  const forward = place(target).sub(place(eye)).normalize();
  const right = forward.clone().cross(new THREE.Vector3(0, 1, 0)).normalize();
  const up = right.clone().cross(forward);
  const ray = place([x + 0.5, y + 0.5, 0]).sub(place(eye));
  const depth = ray.dot(forward);
  const wide = Math.tan(THREE.MathUtils.degToRad(fov) / 2);
  return depth > 0.05 && Math.abs(ray.dot(right) / depth) < wide && Math.abs(ray.dot(up) / depth) < (wide * 2) / 3;
}

export function createBoard3d(state, sprites) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(2880, 1620, false);
  renderer.setClearColor(0, 0);
  const scene = new THREE.Scene();
  const lens = new THREE.PerspectiveCamera(35, 16 / 9, 0.5, 80);

  const crop = (image, column, row, cell = CELL) =>
    sheet((ctx) => ctx.drawImage(image, column * cell, row * cell, cell, cell, 0, 0, CELL, CELL));
  const brick = crop(sprites.wall, 0, 0);
  const brickSide = texture(sheet((ctx) => {
    ctx.fillStyle = GRID_LINE;
    ctx.fillRect(0, 0, CELL, CELL);
    ctx.drawImage(brick, 0, 0);
  }));
  const brickTop = texture(brick);
  const line = texture(sheet((ctx) => {
    ctx.strokeStyle = GRID_LINE;
    ctx.lineWidth = 3;
    ctx.strokeRect(0, 0, 256, 256);
  }, 256), true);
  const shade = texture(sheet((ctx) => {
    ctx.fillStyle = "rgba(30,50,35,.36)";
    ctx.beginPath();
    ctx.ellipse(64, 64, 62, 62, 0, 0, 7);
    ctx.fill();
  }), true);

  const cells = [];
  state.grid.forEach((row, y) =>
    [...row].forEach((kind, x) => {
      const group = new THREE.Group();
      group.position.set(x + 0.5 - HALF, 0, y + 0.5 - HALF);
      const water = kind === "~";
      const ground = SHADE.map((k) => {
        const m = flat({});
        paint(m, water ? WATER_SIDE : GRASS_SIDE, k);
        return m;
      });
      const slab = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), ground);
      const grid = floorQuad(decal(line));
      group.add(slab, grid);
      const cell = { x, y, kind, group, slab, grid };
      if (kind === "#") {
        const faces = SHADE.map((k) => {
          const m = flat({ map: brickSide });
          m.color.setRGB(k, k, k, THREE.SRGBColorSpace);
          return m;
        });
        faces[2] = flat({});
        cell.wall = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), faces);
        cell.brick = floorQuad(decal(brickTop));
        group.add(cell.wall, cell.brick);
      }
      if (kind === "P") {
        const sign = floorQuad(decal(texture(crop(sprites.pen, 0, 0))));
        sign.position.y = 0.012;
        const frame = floorQuad(decal(texture(sheet((ctx) => outlinePen(ctx, 0, 0, 256), 256), true)));
        frame.position.y = 0.014;
        group.add(sign, frame);
      }
      scene.add(group);
      cells.push(cell);
    }),
  );

  const actors = [];
  const stand = (x, y, body, digit, depth, top) => {
    const figure = solid(body, digit, depth, top);
    const shadow = floorQuad(decal(shade), 0.92, 0.68);
    shadow.position.set(x + 0.5 - HALF, 0.016, y + 0.5 - HALF);
    scene.add(figure, shadow);
    actors.push({ x, y, figure, shadow });
  };
  const wool = crop(sprites.sheep, 0, 0);
  for (const [x, y, value] of state.sheep) {
    const cell = 2 * value - 1;
    stand(x, y, wool, crop(sprites.digits, cell % 4, Math.floor(cell / 4)), 0.42, 0);
  }
  for (const [x, y] of state.players) stand(x, y, crop(sprites.carrots[0], 0, 0, 64), null, 0.34, 36);

  const rigs = VIEWS.map(cameraRig);
  scene.add(...rigs);

  function pose(fold, time) {
    for (const cell of cells) {
      const { x, y, kind, slab, grid } = cell;
      const wave = clamp(Math.hypot(x - 3.5, y - 3.5) / 5) * 0.35;
      const k = ramp(fold, wave, wave + 0.6);
      const water = kind === "~";
      const swell = water ? 0.025 * Math.sin(time * 5 + x * 1.3 + y * 0.9) * k : 0;
      const top = water ? WATER_LEVEL * inOut(k) + swell : 0;
      const depth = Math.max(0.001, SLAB * inOut(k) + top);
      slab.scale.y = depth;
      slab.position.y = top - depth / 2;
      const odd = (x + y) % 2;
      paint(slab.material[2], water ? mix(FLAT_WATER, WATER[odd], k) : mix(FLAT_GRASS, GRASS[odd], k));
      grid.material.opacity = k * 0.8;
      grid.position.y = top + 0.006;
      if (kind !== "#") continue;
      const height = Math.max(0.002, outBack(k));
      cell.wall.scale.y = height;
      cell.wall.position.y = height / 2;
      paint(cell.wall.material[2], mix(FLAT_GRASS, WALL_TOP, ramp(k, 0, 0.25)));
      cell.brick.position.y = height + 0.004;
      cell.brick.material.opacity = 1 - ramp(k, 0.3, 0.9);
      grid.position.y = height + 0.008;
    }
    actors.forEach(({ x, y, figure, shadow }, i) => {
      const k = ramp(fold, 0.2 + i * 0.09, 0.72 + i * 0.09);
      const { middle, foot, depth } = figure.userData;
      const up = outBack(k);
      const size = lerp(1, 0.94, k) * (1 + 0.35 * Math.sin(k * Math.PI));
      figure.rotation.x = -(Math.PI / 2) * (1 - up);
      figure.scale.set(size, size, Math.max(0.004, depth * inOut(ramp(k, 0.15, 0.85))));
      figure.position.set(
        lerp(x + middle, x + 0.5, k) - HALF,
        0.02 * (1 - k) + 1.1 * Math.sin(k * Math.PI),
        lerp(y + foot, y + 0.5, k) - HALF,
      );
      shadow.material.opacity = k;
    });
  }

  /** `view` is { pitch, turn, distance, fov, shiftX, shiftY, height }. Pitch 90 looks straight down with north up. */
  function aim({ pitch, turn = 0, distance, fov = 35, shiftX = 0, shiftY = 0, height = 0 }) {
    const p = THREE.MathUtils.degToRad(pitch);
    const a = THREE.MathUtils.degToRad(turn);
    lens.fov = fov;
    lens.position.set(Math.cos(p) * Math.sin(a), Math.sin(p), Math.cos(p) * Math.cos(a)).multiplyScalar(distance);
    lens.position.y += height;
    lens.up.set(-Math.sin(p) * Math.sin(a), Math.cos(p), -Math.sin(p) * Math.cos(a));
    lens.lookAt(0, height, 0);
    lens.setViewOffset(1920, 1080, -shiftX, -shiftY, 1920, 1080);
    lens.updateMatrixWorld(true);
  }

  return {
    canvas: renderer.domElement,
    /** Draw one frame. `rigState(i)` gives { pop, flash } for each camera. */
    render(fold, time, view, rigState) {
      pose(fold, time);
      aim(view);
      rigs.forEach((rig, i) => {
        const { pop, flash } = rigState(i);
        rig.visible = pop > 0.001;
        const { body, cone, glow, edge } = rig.userData;
        body.scale.setScalar(Math.max(0.001, pop * (1 + flash * 0.45)));
        cone.scale.setScalar(Math.max(0.001, clamp(pop) * (1 + flash * 0.25)));
        glow.opacity = 0.1 + flash * 0.65;
        edge.opacity = 0.55 + flash * 0.45;
      });
      renderer.render(scene, lens);
      return renderer.domElement;
    },
    /** Where camera `i` is on the 1920x1080 frame, for the view last rendered. */
    spot(i) {
      const p = rigs[i].position.clone().project(lens);
      return [((p.x + 1) / 2) * 1920, ((1 - p.y) / 2) * 1080];
    },
  };
}
