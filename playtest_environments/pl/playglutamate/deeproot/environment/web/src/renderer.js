"use strict";
// WebGL2, no libraries. One frame: shadows, blocks and bodies, sky, clouds, water, then glow and film tones.

const GL_STATE = { chunkBytes: 12 };
const DETAIL = 38;

class Renderer {
  constructor(canvas, world) {
    const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, powerPreference: "high-performance", preserveDrawingBuffer: false });
    if (!gl) throw new Error("This page needs WebGL 2, which this browser does not offer or has turned off.");
    this.gl = gl; this.canvas = canvas; this.world = world;
    this.deepColour = Boolean(gl.getExtension("EXT_color_buffer_float") ?? gl.getExtension("EXT_color_buffer_half_float"));
    gl.getExtension("OES_texture_float_linear");
    this.quality = { scale: 1, shadow: 2048, shadowEvery: 1 };
    this.programs = Object.fromEntries(Object.entries(SHADERS).map(([name, source]) => [name, this.#program(name, source)]));
    this.chunks = [];
    this.actors = new Boxes(1400); this.dust = new Boxes(LIMIT + 10);
    this.#textures(); this.#geometry();
    this.empty = gl.createVertexArray();
    this.targets = null;
    this.#shadowTarget();
  }

  #program(name, [vertex, fragment]) {
    const { gl } = this, program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source); gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(`${name}: ${gl.getShaderInfoLog(shader)}`);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(`${name}: ${gl.getProgramInfoLog(program)}`);
    const uniforms = {};
    for (let i = 0; i < gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS); i++) {
      const { name: key, type } = gl.getActiveUniform(program, i);
      uniforms[key] = { at: gl.getUniformLocation(program, key), type };
    }
    return { program, uniforms };
  }

  // Sets what the program declares and ignores the rest, so every pass can share one bag of values.
  #use(name, values) {
    const { gl } = this, { program, uniforms } = this.programs[name];
    gl.useProgram(program);
    let unit = 0;
    for (const [key, { at, type }] of Object.entries(uniforms)) {
      const value = values[key];
      if (value === undefined) throw new Error(`${name} needs ${key}`);
      if (type === gl.FLOAT) gl.uniform1f(at, value);
      else if (type === gl.FLOAT_VEC2) gl.uniform2fv(at, value);
      else if (type === gl.FLOAT_VEC3) gl.uniform3fv(at, value);
      else if (type === gl.FLOAT_VEC4) gl.uniform4fv(at, value);
      else if (type === gl.FLOAT_MAT4) gl.uniformMatrix4fv(at, false, value);
      else if (type === gl.BOOL) gl.uniform1i(at, value ? 1 : 0);
      else { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(value.kind, value.texture); gl.uniform1i(at, unit++); }
    }
  }

  #texture(kind, filter, wrap) {
    const { gl } = this, texture = gl.createTexture();
    gl.bindTexture(kind, texture);
    gl.texParameteri(kind, gl.TEXTURE_MIN_FILTER, filter); gl.texParameteri(kind, gl.TEXTURE_MAG_FILTER, filter);
    for (const axis of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(kind, axis, wrap);
    return { kind, texture };
  }

  #textures() {
    const { gl, world } = this;
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    this.tiles = paintTiles();
    const array = (data, internal, format) => {
      const t = this.#texture(gl.TEXTURE_2D_ARRAY, gl.NEAREST, gl.CLAMP_TO_EDGE);
      gl.texImage3D(t.kind, 0, internal, TILE, TILE, LAYERS.length, 0, format, gl.UNSIGNED_BYTE, data);
      gl.generateMipmap(t.kind);
      gl.texParameteri(t.kind, gl.TEXTURE_MIN_FILTER, gl.NEAREST_MIPMAP_LINEAR);
      return t;
    };
    this.tileMap = array(this.tiles.colour, gl.RGBA8, gl.RGBA);
    this.glowMap = array(this.tiles.glow, gl.R8, gl.RED);
    const size = 256, noise = new Uint8Array(size * size * 4);
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) for (let c = 0; c < 2; c++) {
      let v = 0, weight = 0.5;
      for (let o = 0; o < 5; o++) { const cells = 8 << o; v += noise2((x / size) * cells, (y / size) * cells, cells, c * 50 + o) * weight; weight /= 2; }
      noise[(y * size + x) * 4 + c] = clamp((v / 0.97 - 0.5) * 1.7 + 0.5) * 255;
    }
    this.noise = this.#texture(gl.TEXTURE_2D, gl.LINEAR, gl.REPEAT);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, size, size, 0, gl.RGBA, gl.UNSIGNED_BYTE, noise);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    this.lightA = this.#texture(gl.TEXTURE_3D, gl.LINEAR, gl.CLAMP_TO_EDGE);
    gl.texStorage3D(gl.TEXTURE_3D, 1, gl.RGBA8, world.W, world.D, world.H);
    this.lightB = this.#texture(gl.TEXTURE_3D, gl.LINEAR, gl.CLAMP_TO_EDGE);
    gl.texStorage3D(gl.TEXTURE_3D, 1, gl.R8, world.W, world.D, world.H);
  }

  #geometry() {
    const { gl } = this;
    const corners = [], faces = [], index = [];
    FACES.forEach(({ u, v, o }, f) => CORNERS.forEach(([a, b], c) => {
      corners.push(...[0, 1, 2].map((k) => o[k] + u[k] * a + v[k] * b - 0.5)); faces.push(a, 1 - b, f, 0);
      if (c === 0) index.push(...[0, 1, 2, 0, 2, 3].map((i) => f * 4 + i));
    }));
    const buffer = (kind, data, use = gl.STATIC_DRAW) => { const b = gl.createBuffer(); gl.bindBuffer(kind, b); gl.bufferData(kind, data, use); return b; };
    const cubeAt = buffer(gl.ARRAY_BUFFER, new Float32Array(corners)), cubeFace = buffer(gl.ARRAY_BUFFER, new Float32Array(faces));
    const cubeIndex = buffer(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(index));
    const instanced = (data, slots, stride, use) => {
      const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, cubeAt); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, cubeFace); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 0, 0);
      const each = buffer(gl.ARRAY_BUFFER, data, use);
      for (let s = 0; s < slots; s++) { gl.enableVertexAttribArray(2 + s); gl.vertexAttribPointer(2 + s, 4, gl.FLOAT, false, stride, s * 16); gl.vertexAttribDivisor(2 + s, 1); }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, cubeIndex); gl.bindVertexArray(null);
      return { vao, each };
    };
    this.actorMesh = instanced(this.actors.data, 5, FLOATS * 4, gl.DYNAMIC_DRAW);
    this.dustMesh = instanced(this.dust.data, 5, FLOATS * 4, gl.DYNAMIC_DRAW);
    // Blocky clouds in a ring around the island: some above it, some below its feet.
    const clouds = [], random = randomFrom(this.world.film.json.seed + 5);
    for (let i = 0; i < 46; i++) {
      const low = i % 3 === 0, x = (random() - 0.5) * 520, z = (random() < 0.5 ? -1 : 1) * (62 + random() * 170) * (low ? 0.9 : 1);
      const y = low ? -34 - random() * 14 : 50 + random() * 22, speed = 0.7 + random() * 0.6, w = 14 + random() * 22, d = 9 + random() * 12;
      clouds.push(x, y, z, speed, w, 3.2, d, 0, x + w * 0.12, y + 2.7, z + d * 0.08, speed, w * 0.6, 2.6, d * 0.62, 0,
        x - w * 0.3, y + 0.7, z - d * 0.4, speed, w * 0.62, 2.8, d * 0.6, 0);
    }
    this.cloudMesh = instanced(new Float32Array(clouds), 2, 32, gl.STATIC_DRAW); this.cloudCount = clouds.length / 8;
    const quads = 1 << 17, order = new Uint32Array(quads * 6);
    for (let q = 0; q < quads; q++) order.set([0, 1, 2, 0, 2, 3].map((i) => q * 4 + i), q * 6);
    this.quadIndex = buffer(gl.ELEMENT_ARRAY_BUFFER, order);
  }

  #upload(old, quads) {
    const { gl } = this;
    const mesh = old ?? { vao: gl.createVertexArray(), buffer: gl.createBuffer(), count: 0 };
    gl.bindVertexArray(mesh.vao); gl.bindBuffer(gl.ARRAY_BUFFER, mesh.buffer);
    gl.bufferData(gl.ARRAY_BUFFER, quads.data(), gl.DYNAMIC_DRAW);
    if (!old) {
      gl.enableVertexAttribArray(0); gl.vertexAttribIPointer(0, 4, gl.SHORT, GL_STATE.chunkBytes, 0);
      gl.enableVertexAttribArray(1); gl.vertexAttribIPointer(1, 4, gl.UNSIGNED_BYTE, GL_STATE.chunkBytes, 8);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.quadIndex);
    }
    gl.bindVertexArray(null);
    mesh.count = quads.count;
    return mesh;
  }

  // Brings the graphics card up to date with the world. `most` limits the work in one frame.
  refresh(most = Infinity) {
    const { gl, world } = this;
    for (const chunk of world.dirty) {
      if (most-- <= 0) break;
      const { solid, water, sheets, parts } = world.mesh(chunk), old = this.chunks[chunk];
      this.chunks[chunk] = { solid: this.#upload(old?.solid, solid), water: this.#upload(old?.water, water), sheets: this.#upload(old?.sheets, sheets), parts };
      world.dirty.delete(chunk);
    }
    if (world.stale) {
      world.relight();
      gl.activeTexture(gl.TEXTURE0); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
      gl.bindTexture(gl.TEXTURE_3D, this.lightA.texture);
      gl.texSubImage3D(gl.TEXTURE_3D, 0, 0, 0, 0, world.W, world.D, world.H, gl.RGBA, gl.UNSIGNED_BYTE, world.lightA);
      gl.bindTexture(gl.TEXTURE_3D, this.lightB.texture);
      gl.texSubImage3D(gl.TEXTURE_3D, 0, 0, 0, 0, world.W, world.D, world.H, gl.RED, gl.UNSIGNED_BYTE, world.lightB);
    }
  }

  #target(width, height, { deep = false, colour = "half", nearest = false } = {}) {
    const { gl } = this, frame = gl.createFramebuffer(), out = { frame, width, height };
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    out.colour = this.#texture(gl.TEXTURE_2D, nearest ? gl.NEAREST : gl.LINEAR, gl.CLAMP_TO_EDGE);
    if (colour === "half" && this.deepColour) gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, width, height);
    else gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, width, height);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out.colour.texture, 0);
    if (deep) {
      out.depth = this.#texture(gl.TEXTURE_2D, gl.NEAREST, gl.CLAMP_TO_EDGE);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, width, height);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, out.depth.texture, 0);
    }
    return out;
  }

  #shadowTarget() {
    const { gl } = this, size = this.quality.shadow;
    if (this.shadow) { gl.deleteFramebuffer(this.shadow.frame); gl.deleteTexture(this.shadow.depth.texture); }
    const frame = gl.createFramebuffer(), depth = this.#texture(gl.TEXTURE_2D, gl.LINEAR, gl.CLAMP_TO_EDGE);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth.texture, 0);
    gl.drawBuffers([gl.NONE]);
    this.shadow = { frame, depth, size };
  }

  resize(width, height) {
    const w = Math.max(16, Math.round(width * this.quality.scale)), h = Math.max(16, Math.round(height * this.quality.scale));
    if (this.targets?.width === w && this.targets.height === h) return;
    const { gl } = this;
    if (this.targets) {
      for (const t of this.targets.all) { gl.deleteFramebuffer(t.frame); gl.deleteTexture(t.colour.texture); if (t.depth) gl.deleteTexture(t.depth.texture); }
    }
    this.canvas.width = w; this.canvas.height = h;
    const half = (n) => [Math.max(2, w >> n), Math.max(2, h >> n)];
    const t = { width: w, height: h, scene: this.#target(w, h, { deep: true }), copy: this.#target(w, h, { deep: true }), flat: this.#target(w, h, { colour: "bytes" }) };
    t.glow = [1, 2, 3, 4, 5].map((n) => this.#target(...half(n)));
    t.rays = this.#target(...half(2));
    t.all = [t.scene, t.copy, t.flat, t.rays, ...t.glow];
    this.targets = t;
  }

  setQuality(quality) {
    const redo = quality.shadow !== this.quality.shadow;
    this.quality = { ...quality };
    if (redo) this.#shadowTarget();
    this.shadowAge = Infinity;
  }

  // The sun crosses from east to west once a day; after dusk the moon lends its light from the other side.
  light(day, underground) {
    const angle = (day - 0.25) * Math.PI * 2, sun = unit3([Math.cos(angle), Math.sin(angle), 0.42]), up = Math.sin(angle);
    const shine = smooth(-0.04, 0.16, up), moon = smooth(-0.04, -0.22, up), dusk = smooth(-0.24, 0.0, up) * smooth(0.42, 0.04, up);
    const noon = smooth(0.02, 0.5, up);
    let zenith = mix3([0.012, 0.024, 0.085], [0.09, 0.27, 0.72], smooth(-0.22, 0.3, up));
    let horizon = mix3([0.045, 0.085, 0.2], [0.42, 0.66, 0.9], smooth(-0.24, 0.25, up));
    zenith = mix3(zenith, [0.2, 0.17, 0.46], dusk * 0.6);
    horizon = mix3(horizon, [1.0, 0.46, 0.27], dusk * 0.72);
    const colour = mix3([1.0, 0.42, 0.16], [1.0, 0.89, 0.7], noon);
    const lightDir = up > -0.04 ? sun : [-sun[0], -sun[1], -sun[2]];
    if (lightDir[1] < 0.1) lightDir[1] = 0.1;
    const strength = up > -0.04 ? colour.map((c) => c * shine * mix(2.2, 2.15, noon)) : [0.3, 0.42, 0.78].map((c) => c * moon * 0.62);
    return {
      uSunDir: sun, uLightDir: unit3(lightDir), uLightCol: strength, uZenith: zenith, uHorizon: horizon, uSunCol: colour,
      uGround: mix3(horizon.map((c) => c * 0.24), [0.2, 0.17, 0.1], noon * 0.6), uNight: smooth(0.06, -0.2, up), uSun: shine, uTwilight: dusk, uDay: day,
      exposure: mix(mix(1.55, 0.84, smooth(-0.2, 0.2, up)), 1.5, underground),
    };
  }

  #shadowMatrix(dir) {
    const { X, Y, Z } = this.world, middle = [X / 2, Y / 2, Z / 2], view = M.look(add3(middle, dir, 90), middle, [0, 1, 0.01]);
    let lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (let i = 0; i < 8; i++) {
      const p = M.point(view, [i & 1 ? X : 0, i & 2 ? Y : -4, i & 4 ? Z : 0]);
      lo = lo.map((v, k) => Math.min(v, p[k])); hi = hi.map((v, k) => Math.max(v, p[k]));
    }
    return M.mul(M.ortho(lo[0], hi[0], lo[1], hi[1], -hi[2] - 1, -lo[2] + 1), view);
  }

  #inView(chunk, view) {
    const x = (chunk % this.world.across) * CHUNK, z = Math.floor(chunk / this.world.across) * CHUNK;
    const out = [0, 0, 0, 0, 0];
    for (let i = 0; i < 8; i++) {
      const p = [x + (i & 1 ? CHUNK : 0), i & 2 ? this.world.Y : -UNDER, z + (i & 4 ? CHUNK : 0)];
      const [cx, cy, cw] = [0, 1, 3].map((r) => view[r] * p[0] + view[r + 4] * p[1] + view[r + 8] * p[2] + view[r + 12]);
      if (cx < -cw) out[0]++; if (cx > cw) out[1]++; if (cy < -cw) out[2]++; if (cy > cw) out[3]++; if (cw < 0) out[4]++;
    }
    return out.every((n) => n < 8);
  }

  // Nearest first when `eye` is given, so that what is hidden costs little.
  #chunksOf(part, seen, eye) {
    const { gl } = this, far = (i) => Math.hypot((i % this.world.across + 0.5) * CHUNK - eye[0], (Math.floor(i / this.world.across) + 0.5) * CHUNK - eye[2]);
    const order = this.chunks.map((_, i) => i).filter((i) => this.chunks[i][part].count && (!seen || seen[i]));
    if (eye) order.sort((a, b) => far(a) - far(b));
    order.forEach((i) => {
      const chunk = this.chunks[i];
      gl.bindVertexArray(chunk[part].vao);
      gl.drawElements(gl.TRIANGLES, chunk[part].count * 6, gl.UNSIGNED_INT, 0);
    });
  }

  // Leaves and plants. Past `DETAIL` blocks a chunk keeps one sheet for each block of leaves, and no blades of grass.
  #sheetsOf(eye, wave, seen) {
    const { gl } = this, half = CHUNK / 2;
    gl.disable(gl.CULL_FACE);
    this.chunks.forEach(({ sheets, parts: [always, near, late] }, i) => {
      if (seen && !seen[i]) return;
      const x = (i % this.world.across) * CHUNK + half, z = Math.floor(i / this.world.across) * CHUNK + half;
      const close = eye && Math.hypot(eye[0] - x, eye[1] - this.world.film.heart[1], eye[2] - z) < DETAIL;
      gl.bindVertexArray(sheets.vao);
      if (always + near) gl.drawElements(gl.TRIANGLES, (always + (close ? near : 0)) * 6, gl.UNSIGNED_INT, 0);
      if (late && eye && wave >= 0) gl.drawElements(gl.TRIANGLES, late * 6, gl.UNSIGNED_INT, (always + near) * 24);
    });
    gl.enable(gl.CULL_FACE);
  }

  #boxesOf(mesh, count) {
    if (!count) return;
    this.gl.bindVertexArray(mesh.vao);
    this.gl.drawElementsInstanced(this.gl.TRIANGLES, 36, this.gl.UNSIGNED_SHORT, 0, count);
  }

  #screen(name, target, values) {
    const { gl } = this;
    gl.bindFramebuffer(gl.FRAMEBUFFER, target?.frame ?? null);
    gl.viewport(0, 0, target?.width ?? this.canvas.width, target?.height ?? this.canvas.height);
    this.#use(name, values);
    gl.bindVertexArray(this.empty); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  draw({ eye, target, fov, roll = 0 }, scene) {
    const { gl, world, targets: t } = this;
    const aspect = t.width / t.height, up = [Math.sin(roll), Math.cos(roll), 0];
    // Tall screens get a wider lens, so that the player does not fill the phone.
    const lens = aspect < 1 ? 2 * Math.atan(Math.tan(fov / 2) * mix(1, 1.45, clamp((1 - aspect) * 1.8))) : fov;
    const view = M.mul(M.perspective(lens, aspect, 0.08, 700), M.look(eye, target, up)), inverse = M.invert(view);
    this.lens = { eye, inverse };
    const light = this.light(scene.day, scene.underground);
    // Slow machines redraw shadows only now and then, and always after a cut.
    const cast = !(++this.shadowAge < this.quality.shadowEvery) || scene.shot !== this.lastShot;
    if (cast) { this.shadowAge = 0; this.lastShot = scene.shot; this.shadowMatrix = this.#shadowMatrix(light.uLightDir); }
    const shared = {
      ...light, uView: view, uInverse: inverse, uShadowMat: this.shadowMatrix, uEye: eye, uTime: scene.time, uNoise: this.noise,
      uVolume: [world.W, world.H, world.D], uWorld: [world.X, world.Y, world.Z], uHeart: scene.heart, uWave: scene.wave, uWind: scene.wind, uTiles: this.tileMap, uGlow: this.glowMap,
      uLightA: this.lightA, uLightB: this.lightB, uShadow: this.shadow.depth, uCrack: scene.crack, uKeeper: scene.keeper, uCaveFill: scene.underground, uToShadow: false,
      uScene: t.copy.colour, uDepth: t.copy.depth,
    };
    for (const [mesh, boxes] of [[this.actorMesh, this.actors], [this.dustMesh, this.dust]]) {
      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.each); gl.bufferSubData(gl.ARRAY_BUFFER, 0, boxes.data, 0, boxes.count * FLOATS);
    }
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.depthMask(true); gl.depthFunc(gl.LEQUAL);

    if (cast) this.#castShadows(shared);

    gl.bindFramebuffer(gl.FRAMEBUFFER, t.scene.frame); gl.viewport(0, 0, t.width, t.height);
    gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const seen = this.chunks.map((_, i) => this.#inView(i, view));
    this.#use("terrain", shared); this.#chunksOf("solid", seen, eye); this.#sheetsOf(eye, scene.wave, seen);
    this.#use("boxes", shared); this.#boxesOf(this.actorMesh, this.actors.count); this.#boxesOf(this.dustMesh, this.dust.count);
    this.#use("sky", shared); gl.bindVertexArray(this.empty); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    this.#use("clouds", shared); gl.bindVertexArray(this.cloudMesh.vao); gl.drawElementsInstanced(gl.TRIANGLES, 36, gl.UNSIGNED_SHORT, 0, this.cloudCount);
    gl.disable(gl.BLEND);

    if (this.chunks.some((c, i) => seen[i] && c.water.count)) {
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, t.scene.frame); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, t.copy.frame);
      gl.blitFramebuffer(0, 0, t.width, t.height, 0, 0, t.width, t.height, gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST);
      gl.bindFramebuffer(gl.FRAMEBUFFER, t.scene.frame);
      this.#use("water", shared); this.#chunksOf("water", seen);
    }

    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);
    const pixel = (s) => [1 / s.width, 1 / s.height];
    this.#screen("bright", t.glow[0], { uA: t.scene.colour, uPixel: pixel(t.scene) });
    for (let i = 1; i < t.glow.length; i++) this.#screen("down", t.glow[i], { uA: t.glow[i - 1].colour, uPixel: pixel(t.glow[i - 1]) });
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = t.glow.length - 1; i > 0; i--) this.#screen("up", t.glow[i - 1], { uA: t.glow[i].colour, uPixel: pixel(t.glow[i]) });
    gl.disable(gl.BLEND);
    const ahead = dot3(light.uSunDir, unit3(sub3(target, eye))), at = M.point(view, add3(eye, light.uSunDir, 500));
    const off = Math.max(Math.abs(at[0]), Math.abs(at[1]));
    const rays = ahead > 0.1 ? smooth(1.6, 0.9, off) * smooth(0.1, 0.6, ahead) * light.uSun * mix(1, 0.35, smooth(0.1, 0.7, light.uSunDir[1])) : 0;
    this.#screen("rays", t.rays, { uB: t.scene.depth, uSunAt: [at[0] * 0.5 + 0.5, at[1] * 0.5 + 0.5, rays] });
    this.#screen("finish", t.flat, { uA: t.scene.colour, uB: t.glow[0].colour, uC: t.rays.colour, uRay: light.uSunCol.map((c) => c * 0.85),
      uExposure: light.exposure, uTime: scene.time, uFade: scene.fade });
    this.#screen("edges", null, { uA: t.flat.colour, uPixel: pixel(t.flat) });
  }

  #castShadows(shared) {
    const { gl } = this;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.shadow.frame); gl.viewport(0, 0, this.shadow.size, this.shadow.size);
    gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 2);
    // Textures being written must not stay bound for reading.
    this.#use("terrainShadow", shared); this.#chunksOf("solid"); this.#sheetsOf(null, -1);
    this.#use("boxes", { ...shared, uToShadow: true, uShadow: this.#blankShadow() }); this.#boxesOf(this.actorMesh, this.actors.count);
    gl.disable(gl.POLYGON_OFFSET_FILL);
  }

  #blankShadow() {
    if (!this.blank) {
      const { gl } = this;
      this.blank = this.#texture(gl.TEXTURE_2D, gl.LINEAR, gl.CLAMP_TO_EDGE);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, 1, 1);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
    }
    return this.blank;
  }
}
