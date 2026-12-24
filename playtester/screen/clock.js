// The clock of a web page, so that a real-time game can stand still while an agent thinks.
//
// It runs in every frame of the page before the game's own code. Time moves only while the tester lets it: one sixtieth of a
// second for each picture that is really drawn, however long the drawing took, and at most one twentieth on a very slow
// machine. So a slow machine plays the same game as a fast one. Not covered: workers, and sound, which is only silenced and paused.
(() => {
  "use strict";
  let step = 1000 / 60; // of game time for each picture. The tester makes it longer on a slow machine
  const LEAK = 0.05; // time creeps on a little within one task, so that a loop that waits for the clock comes to an end
  const real = {
    now: performance.now.bind(performance),
    raf: window.requestAnimationFrame.bind(window),
    setTimeout: window.setTimeout.bind(window),
    clearTimeout: window.clearTimeout.bind(window),
    Date: window.Date,
  };
  const wallAtStart = real.Date.now() - real.now();

  let clock = real.now(); // the game's time, in the milliseconds of performance.now
  let shown = clock; // the latest time that anybody was told: it never goes back
  let touched = real.now();
  let budget = Infinity; // how much time may still pass. Infinite while the page loads
  let finished = [];
  let pumping = false;

  function now() {
    const crept = clock + (real.now() - touched) * LEAK;
    shown = Math.max(shown, budget > 0 ? crept : Math.min(crept, clock + step / 2));
    return shown;
  }
  function advance(to) {
    clock = Math.max(clock, to, shown);
    touched = real.now();
  }

  // ---- timers and pictures ----

  const timers = new Map(); // id: {due, order, call, every}
  const pictures = new Map(); // id: callback
  let nextId = 1;

  function addTimer(handler, delay, args, repeats) {
    const id = nextId++;
    const wait = Math.max(Number(delay) || 0, repeats ? 4 : 1);
    const call = typeof handler === "function" ? () => handler.apply(window, args) : () => (0, eval)(String(handler));
    timers.set(id, { due: now() + wait, order: id, call, every: repeats ? wait : 0 });
    return id;
  }
  window.setTimeout = function setTimeout(handler, delay, ...args) {
    return addTimer(handler, delay, args, false);
  };
  window.setInterval = function setInterval(handler, delay, ...args) {
    return addTimer(handler, delay, args, true);
  };
  window.clearTimeout = window.clearInterval = function clearTimeout(id) {
    timers.delete(Number(id));
  };
  window.requestAnimationFrame = function requestAnimationFrame(callback) {
    if (typeof callback !== "function") throw new TypeError("The callback is not a function.");
    const id = nextId++;
    pictures.set(id, callback);
    return id;
  };
  window.cancelAnimationFrame = function cancelAnimationFrame(id) {
    pictures.delete(Number(id));
  };

  const channel = new MessageChannel(); // a new task for each timer, as in a real browser, so that promises run in between
  const tasks = [];
  channel.port1.onmessage = () => tasks.shift()();
  const newTask = () =>
    new Promise((go) => {
      tasks.push(go);
      channel.port2.postMessage(0);
    });

  function nextDue(limit) {
    let best = null;
    for (const [id, timer] of timers) {
      if (timer.due > limit) continue;
      if (!best || timer.due < best[1].due || (timer.due === best[1].due && timer.order < best[1].order)) best = [id, timer];
    }
    return best;
  }

  // An error in the game's code must reach the page's own error handling, and must not stop the clock.
  function guarded(call) {
    try {
      call();
    } catch (error) {
      if (window.reportError) window.reportError(error);
      else console.error(error);
    }
  }

  // The real moment of drawing. In a frame that is hidden the browser gives none, so there is a limit.
  const drawing = () =>
    new Promise((go) => {
      const late = real.setTimeout(go, 250);
      real.raf(() => {
        real.clearTimeout(late);
        go();
      });
    });

  async function pump() {
    if (pumping) return;
    pumping = true;
    while (budget > 0) {
      const target = Math.max(clock, shown) + step;
      for (let due = nextDue(target), count = 0; due && count < 2000; due = nextDue(target), count++) {
        const [id, timer] = due;
        await newTask();
        if (!timers.has(id)) continue; // stopped by somebody else in the meantime
        advance(timer.due);
        if (timer.every) timer.due = Math.max(timer.due + timer.every, clock);
        else timers.delete(id);
        guarded(timer.call);
      }
      await drawing();
      advance(target);
      const at = clock;
      const batch = [...pictures.keys()];
      for (const id of batch) {
        const callback = pictures.get(id);
        if (!callback) continue;
        pictures.delete(id);
        guarded(() => callback(at));
      }
      budget -= step;
    }
    pumping = false;
    budget = 0;
    for (const done of finished.splice(0)) done();
  }

  // ---- reading the time ----

  performance.now = now;
  const wall = () => Math.floor(wallAtStart + now());
  window.Date = new Proxy(real.Date, {
    construct: (target, args, self) => Reflect.construct(target, args.length ? args : [wall()], self),
    apply: () => new real.Date(wall()).toString(),
    get: (target, name) => (name === "now" ? wall : Reflect.get(target, name)),
  });
  real.Date.prototype.constructor = window.Date;
  Object.defineProperty(Event.prototype, "timeStamp", { get: now, configurable: true });

  // ---- sound and film ----

  const sounds = new Set();
  const films = new Set();
  const silenced = new Set();
  for (const name of ["AudioContext", "webkitAudioContext"]) {
    if (!window[name]) continue;
    window[name] = new Proxy(window[name], {
      construct: (target, args, self) => {
        const made = Reflect.construct(target, args, self);
        sounds.add(made);
        return made;
      },
    });
  }
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function (...args) {
    films.add(this);
    return play.apply(this, args);
  };
  function hush() {
    for (const sound of sounds) {
      if (sound.state === "running") {
        silenced.add(sound);
        sound.suspend();
      }
    }
    for (const film of films) {
      if (!film.paused) {
        silenced.add(film);
        film.pause();
      }
    }
  }
  function unhush() {
    for (const one of silenced) (one.resume ? one.resume() : play.call(one)).catch(() => {});
    silenced.clear();
  }

  // ---- a mouse that is pushed ----

  const push = { movementX: 0, movementY: 0 };
  for (const name of ["movementX", "movementY"]) {
    const own = Object.getOwnPropertyDescriptor(MouseEvent.prototype, name).get;
    Object.defineProperty(MouseEvent.prototype, name, {
      configurable: true,
      get() {
        const pushed = this.isTrusted && (push.movementX || push.movementY);
        return pushed ? push[name] : own.call(this);
      },
    });
  }

  // ---- a gamepad ----

  let pad = null;
  const pads = navigator.getGamepads ? navigator.getGamepads.bind(navigator) : () => [];
  navigator.getGamepads = () => (pad ? [pad, null, null, null] : pads());
  function setPad(buttons, axes) {
    const first = !pad;
    pad = {
      id: "Standard gamepad (playtester)",
      index: 0,
      connected: true,
      mapping: "standard",
      timestamp: now(),
      axes,
      buttons: buttons.map((value) => ({ pressed: value > 0, touched: value > 0, value })),
      vibrationActuator: null,
    };
    if (first) {
      const event = new Event("gamepadconnected");
      Object.defineProperty(event, "gamepad", { value: pad });
      window.dispatchEvent(event);
    }
  }

  // ---- for the tester ----

  const controls = {
    run(milliseconds, newStep) {
      if (budget === Infinity) return Promise.resolve();
      step = newStep;
      budget = milliseconds;
      const done = new Promise((go) => finished.push(go));
      pump();
      return done;
    },
    thaw: unhush,
    // Ends the time of loading, in which the clock runs freely.
    hold() {
      return new Promise((go) => {
        hush();
        if (!pumping) return go();
        finished.push(go);
        budget = Math.min(budget, step / 2);
      });
    },
    hush,
    now,
    setPad,
    push(right, down) {
      push.movementX = right;
      push.movementY = down;
    },
  };
  Object.defineProperty(window, Symbol.for("playtester"), { value: controls });
  pump();
})();
