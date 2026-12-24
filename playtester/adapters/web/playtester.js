/* Lets `playtester` play a game in a web page: canvas, Phaser, three.js, plain HTML. One file, no build step, no dependencies.

`playtester` puts it into your page by itself while it plays, so there is nothing to copy. To tell the player more than the
picture shows, add this to your game. The `?.` makes it do nothing for your players:

    window.playtester?.connect({
      about: "Catch ten stars before three fall down.",
      observe: () => ({ text: `Score ${score}`, status: score >= 10 ? "won" : "playing" }),
      reset: (seed) => startAgain(seed),
      state: () => ({ stars }),
      actions: [
        { name: "jump", description: "Jump up", press: ["space"], seconds: 0.3 },
        { name: "buy", description: "Buy an item", arguments: { ...JSON Schema... }, do: ({ item }) => shop.buy(item) },
      ],
      controls: false,        // only your actions, no raw keys and mouse
    });

It takes the place of the page's clock (requestAnimationFrame, timers, Date, performance), its random numbers, and its
keyboard and mouse. So the game stands still while the player thinks, and the same actions lead to the same game.

You can also load it yourself, as the first script of the page, and open the page in any browser with
?playtester=ws://127.0.0.1:<port>/<token>. Without that, it does nothing. */
(() => {
  "use strict";
  const given = window.__playtester ?? {};
  const address = given.address ?? new URLSearchParams(location.search).get("playtester");
  if (window.playtester || (!address && !given.driven) || window.top !== window) return;

  const FRAME = 1000 / 60;
  const LARGEST_SIDE = 1280;
  const SETTLE_FRAMES = 2;
  const FIRST_FRAMES = 3;
  const ROUNDING = 1e-3;
  const QUIET = 300; // milliseconds without a new download before the page counts as loaded
  const PATIENCE = 30000;

  // ---------------------------------------------------------------- time

  const real = {
    setTimeout: window.setTimeout.bind(window),
    now: performance.now.bind(performance),
    Date: window.Date,
  };
  const realStart = real.Date.now();
  let now = 0; // milliseconds of game time since the page began
  let nextId = 1;
  const timers = new Map();
  let frameCallbacks = new Map();

  const setTimer = (work, delay, args, repeats) => {
    const wait = Math.max(repeats ? 1 : 0, Number(delay) || 0);
    timers.set(nextId, { work, args, due: now + wait, every: repeats ? wait : null });
    return nextId++;
  };
  const call = (work, ...args) => {
    try {
      if (typeof work === "function") work.apply(window, args);
      else (0, eval)(String(work));
    } catch (error) {
      window.reportError(error);
    }
  };

  window.setTimeout = (work, delay, ...args) => setTimer(work, delay, args, false);
  window.setInterval = (work, delay, ...args) => setTimer(work, delay, args, true);
  window.clearTimeout = window.clearInterval = (id) => void timers.delete(id);
  window.requestAnimationFrame = (work) => (frameCallbacks.set(nextId, work), nextId++);
  window.cancelAnimationFrame = (id) => void frameCallbacks.delete(id);
  window.requestIdleCallback = (work) =>
    setTimer(() => work({ didTimeout: false, timeRemaining: () => 10 }), 1, [], false);
  window.cancelIdleCallback = window.clearTimeout;
  performance.now = () => now;
  window.Date = class Date extends real.Date {
    constructor(...args) {
      if (args.length) super(...args);
      else super(realStart + now);
    }
    static now() {
      return Math.floor(realStart + now);
    }
  };

  // lets promises, pictures and network answers of the page come in between
  const channel = new MessageChannel();
  const waiting = [];
  channel.port1.onmessage = () => waiting.shift()();
  const breathe = () => new Promise((done) => (waiting.push(done), channel.port2.postMessage(0)));

  const moveAnimations = () => {
    // CSS animations and transitions run on the browser's own clock, unless they are paused and pushed
    for (const animation of document.getAnimations?.() ?? []) {
      const end = animation.effect?.getComputedTiming().endTime ?? Infinity;
      if (animation.playState === "running") animation.pause();
      if (animation.playState !== "paused") continue;
      const time = (animation.currentTime ?? 0) + FRAME;
      if (time >= end) animation.finish();
      else animation.currentTime = time;
    }
  };

  const nextTimer = (until) => {
    let first = null;
    for (const [id, timer] of timers) if (timer.due <= until + ROUNDING && (!first || timer.due < first[1].due)) first = [id, timer];
    return first;
  };

  const step = async () => {
    const end = now + FRAME;
    for (let next, count = 0; (next = nextTimer(end)) && count < 10000; count++) {
      const [id, timer] = next;
      now = Math.max(now, timer.due);
      if (timer.every === null) timers.delete(id);
      else timer.due += timer.every;
      call(timer.work, ...timer.args);
      await null;
    }
    now = end;
    moveAnimations();
    const callbacks = frameCallbacks;
    frameCallbacks = new Map();
    for (const work of callbacks.values()) call(work, now);
    await breathe();
  };

  // ---------------------------------------------------------------- chance

  let dice = 0;
  const seedDice = (seed) => (dice = (Number(seed) || 0) >>> 0);
  seedDice(given.seed);
  Math.random = () => {
    dice = (dice + 0x6d2b79f5) >>> 0;
    let mixed = Math.imul(dice ^ (dice >>> 15), dice | 1);
    mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), mixed | 61);
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };

  // ---------------------------------------------------------------- what goes wrong, and what the page says in a window

  const problems = [];
  const news = [];
  const complain = (text) => problems.length < 50 && problems.push(String(text).slice(0, 2000));
  window.addEventListener("error", (event) => {
    if (event.error) complain(event.error.stack ?? event.error);
    else if (event.message) complain(`${event.message} (${event.filename}:${event.lineno})`);
    else if (event.target?.src || event.target?.href) complain(`cannot be loaded: ${event.target.src || event.target.href}`);
  }, true);
  window.addEventListener("unhandledrejection", (event) => complain(event.reason?.stack ?? event.reason));
  const realConsoleError = console.error.bind(console);
  console.error = (...words) => {
    complain(words.map((word) => word?.stack ?? String(word)).join(" "));
    realConsoleError(...words);
  };
  window.alert = (text = "") => void news.push(`The page says: ${text}`);
  window.confirm = (text = "") => (news.push(`The page asks: ${text} (answered with OK)`), true);
  window.prompt = (text = "", answer = "") => (news.push(`The page asks: ${text} (answered with "${answer}")`), answer);

  // ---------------------------------------------------------------- the picture

  const getContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind, options, ...more) {
    // without this, a WebGL picture is gone as soon as it was shown
    if (/webgl/i.test(kind)) options = { ...options, preserveDrawingBuffer: true };
    return getContext.call(this, kind, options, ...more);
  };

  const mainCanvas = () => {
    let largest = null, most = 0;
    for (const canvas of document.querySelectorAll("canvas")) {
      const box = canvas.getBoundingClientRect();
      if (box.width * box.height > most) [largest, most] = [canvas, box.width * box.height];
    }
    return largest;
  };
  const pictureSize = (canvas) => {
    const scale = Math.min(1, LARGEST_SIDE / Math.max(canvas.width, canvas.height));
    return [Math.max(1, Math.round(canvas.width * scale)), Math.max(1, Math.round(canvas.height * scale))];
  };
  /** A picture in base64, or nothing. Whoever drives the browser can take one of the whole page. */
  const picture = async () => {
    if (given.capture) return given.capture();
    const canvas = mainCanvas();
    if (!canvas) return undefined;
    const copy = document.createElement("canvas");
    [copy.width, copy.height] = pictureSize(canvas);
    const context = getContext.call(copy, "2d");
    context.fillStyle = getComputedStyle(document.body).backgroundColor;
    context.fillRect(0, 0, copy.width, copy.height);
    context.drawImage(canvas, 0, 0, copy.width, copy.height);
    try {
      return copy.toDataURL("image/png").split(",")[1];
    } catch {
      return undefined; // pictures from another address close a canvas to its own page
    }
  };
  /** From pixels of the picture to the page. */
  const place = (x, y) => {
    const canvas = given.capture ? null : mainCanvas();
    if (!canvas) return [x, y];
    const box = canvas.getBoundingClientRect(), [width, height] = pictureSize(canvas);
    return [box.left + (x * box.width) / width, box.top + (y * box.height) / height];
  };

  // ---------------------------------------------------------------- the player's hands

  // name: [key, code, keyCode]
  const KEYS = {
    up: ["ArrowUp", "ArrowUp", 38], down: ["ArrowDown", "ArrowDown", 40],
    left: ["ArrowLeft", "ArrowLeft", 37], right: ["ArrowRight", "ArrowRight", 39],
    space: [" ", "Space", 32], enter: ["Enter", "Enter", 13], escape: ["Escape", "Escape", 27],
    tab: ["Tab", "Tab", 9], backspace: ["Backspace", "Backspace", 8], delete: ["Delete", "Delete", 46],
    insert: ["Insert", "Insert", 45], home: ["Home", "Home", 36], end: ["End", "End", 35],
    page_up: ["PageUp", "PageUp", 33], page_down: ["PageDown", "PageDown", 34],
    shift: ["Shift", "ShiftLeft", 16], ctrl: ["Control", "ControlLeft", 17], alt: ["Alt", "AltLeft", 18],
    right_shift: ["Shift", "ShiftRight", 16], right_ctrl: ["Control", "ControlRight", 17],
    right_alt: ["Alt", "AltRight", 18],
  };
  const MARKS = {
    "-": ["Minus", 189], "=": ["Equal", 187], ",": ["Comma", 188], ".": ["Period", 190], "/": ["Slash", 191],
    ";": ["Semicolon", 186], "'": ["Quote", 222], "[": ["BracketLeft", 219], "]": ["BracketRight", 221],
    "\\": ["Backslash", 220], "`": ["Backquote", 192],
  };
  for (let i = 1; i <= 12; i++) KEYS[`f${i}`] = [`F${i}`, `F${i}`, 111 + i];
  const BUTTONS = { left: 0, middle: 1, right: 2 };
  const PAD = ["a", "b", "x", "y", "lb", "rb", "lt", "rt", "back", "start", "left_stick", "right_stick",
    "dpad_up", "dpad_down", "dpad_left", "dpad_right"];

  const held = new Set(); // codes of keys
  const mouse = { x: 0, y: 0, buttons: 0, over: null };
  let pad = null;
  navigator.getGamepads = () => [pad, null, null, null];
  document.hasFocus = () => true;

  const modifiers = () => ({
    shiftKey: held.has("ShiftLeft") || held.has("ShiftRight"),
    ctrlKey: held.has("ControlLeft") || held.has("ControlRight"),
    altKey: held.has("AltLeft") || held.has("AltRight"),
  });
  const keyOf = (name) => {
    if (KEYS[name]) return KEYS[name];
    if ([...name].length !== 1) throw new Refused(`There is no key ${name}.`);
    if (MARKS[name]) return [name, ...MARKS[name]];
    const upper = name.toUpperCase();
    if (/[A-Z]/.test(upper)) return [name, `Key${upper}`, upper.charCodeAt(0)];
    if (/[0-9]/.test(name)) return [name, `Digit${name}`, name.charCodeAt(0)];
    return [name, "", 0];
  };
  const sendKey = (type, [key, code, keyCode]) => {
    const { shiftKey } = modifiers();
    const shown = shiftKey && /^[a-z]$/.test(key) ? key.toUpperCase() : key;
    const old = type === "keypress" ? shown.charCodeAt(0) : keyCode;
    const event = new KeyboardEvent(type, {
      key: shown, code, bubbles: true, cancelable: true, composed: true, view: window, ...modifiers(),
      location: /Right$/.test(code) && !code.startsWith("Arrow") && !code.startsWith("Bracket") ? 2 : /Left$/.test(code) && !code.startsWith("Arrow") && !code.startsWith("Bracket") ? 1 : 0,
    });
    // what older games read, and a script cannot set in any other way
    for (const field of ["keyCode", "which"]) Object.defineProperty(event, field, { get: () => old });
    return (document.activeElement ?? document.body ?? document).dispatchEvent(event);
  };
  const field = () => {
    const at = document.activeElement;
    return at?.matches?.("input:not([type=button],[type=submit],[type=checkbox],[type=radio]), textarea") ? at : null;
  };
  const write = (at, value) => {
    // through the browser's own setter, so that React and its relatives notice
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(at), "value").set.call(at, value);
    at.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText" }));
  };
  const keyDown = (key) => {
    held.add(key[1]);
    const goesOn = sendKey("keydown", key);
    const letter = key[0].length === 1;
    if (!goesOn || !(letter || key[0] === "Enter")) {
      if (goesOn && key[0] === "Backspace" && field()) write(field(), field().value.slice(0, -1));
      return;
    }
    sendKey("keypress", letter ? key : ["\r", key[1], 13]);
    const at = field(), pressed = document.activeElement;
    if (at && letter) write(at, at.value + (modifiers().shiftKey ? key[0].toUpperCase() : key[0]));
    else if (at?.form && key[0] === "Enter") at.form.requestSubmit();
    else if (pressed?.matches?.("button, a[href]") && key[0] === "Enter") pressed.click();
  };
  const keyUp = (key) => {
    held.delete(key[1]);
    const goesOn = sendKey("keyup", key);
    if (goesOn && key[0] === " " && document.activeElement?.matches?.("button")) document.activeElement.click();
  };

  const pointer = (kind, more = {}) => {
    const target = document.elementFromPoint(mouse.x, mouse.y) ?? document.body ?? document.documentElement;
    const fields = {
      clientX: mouse.x, clientY: mouse.y, screenX: mouse.x, screenY: mouse.y, buttons: mouse.buttons,
      bubbles: true, cancelable: true, composed: true, view: window, ...modifiers(), ...more,
    };
    const Kind = kind.startsWith("pointer") ? PointerEvent : kind === "wheel" ? WheelEvent : MouseEvent;
    if (Kind === PointerEvent) Object.assign(fields, { pointerId: 1, pointerType: "mouse", isPrimary: true });
    target.dispatchEvent(new Kind(kind, fields));
    return target;
  };
  const moveTo = (x, y) => {
    const more = { movementX: x - mouse.x, movementY: y - mouse.y };
    [mouse.x, mouse.y] = [x, y];
    const over = document.elementFromPoint(x, y);
    if (over !== mouse.over) {
      if (mouse.over?.isConnected) {
        for (const kind of ["pointerout", "mouseout"]) mouse.over.dispatchEvent(new MouseEvent(kind, { bubbles: true, relatedTarget: over }));
        mouse.over.dispatchEvent(new MouseEvent("mouseleave", { relatedTarget: over }));
      }
      mouse.over = over;
      pointer("pointerover");
      pointer("mouseover");
      over?.dispatchEvent(new PointerEvent("pointerenter", { clientX: x, clientY: y, pointerId: 1 }));
      over?.dispatchEvent(new MouseEvent("mouseenter", { clientX: x, clientY: y }));
    }
    pointer("pointermove", more);
    pointer("mousemove", more);
  };
  const buttonDown = (button, detail = 1) => {
    mouse.buttons |= [1, 4, 2][button];
    pointer("pointerdown", { button });
    const target = pointer("mousedown", { button, detail });
    const wants = target.closest?.("input, textarea, select, button, a[href], [tabindex], canvas[tabindex]");
    if (wants) wants.focus({ preventScroll: true });
    else document.activeElement?.blur?.();
    mouse.pressed = target;
  };
  const buttonUp = (button, detail = 1) => {
    mouse.buttons &= ~[1, 4, 2][button];
    pointer("pointerup", { button });
    const target = pointer("mouseup", { button, detail });
    if (target === mouse.pressed) pointer(["click", "auxclick", "contextmenu"][button], { button, detail });
    if (detail === 2) pointer("dblclick", { button, detail });
  };

  // ---------------------------------------------------------------- actions

  class Refused extends Error {}

  const NUMBER = { type: "number" };
  const SECONDS = { type: "number", minimum: 0, maximum: 10 };
  const BUTTON = { type: "string", enum: ["left", "right", "middle"] };
  const STICK = { type: "array", items: { type: "number", minimum: -1, maximum: 1 }, minItems: 2, maxItems: 2 };
  const control = (name, description, required, properties, begin) => ({
    name, description, arguments: { type: "object", properties, required }, begin,
  });
  const CONTROLS = [
    control("press", "Hold keys down together for some seconds (0.1 if left out), then release them", ["keys"], {
      keys: { type: "array", items: { type: "string" }, minItems: 1, description: "Such as a, 1, up, space, enter, escape, shift, f1" },
      seconds: SECONDS,
    }, (act, { keys, seconds = 0.1 }) => pressKeys(act, keys, seconds)),
    control("click", "Click at a place, in pixels from the top left corner of the picture", ["x", "y"],
      { x: NUMBER, y: NUMBER, button: BUTTON, double: { type: "boolean" }, seconds: SECONDS },
      (act, { x, y, button = "left", double = false, seconds = 0.1 }) => {
        const which = BUTTONS[button];
        moveTo(...place(x, y));
        act.at(0, () => buttonDown(which));
        act.at(seconds, () => buttonUp(which));
        if (!double) return;
        act.at(seconds + 0.05, () => buttonDown(which, 2));
        act.at(seconds + 0.1, () => buttonUp(which, 2));
      }),
    control("move_mouse", "Move the mouse pointer without a click", ["x", "y"], { x: NUMBER, y: NUMBER },
      (act, { x, y }) => moveTo(...place(x, y))),
    control("drag", "Press the mouse button at one place, move, and release it at another", ["x", "y", "to_x", "to_y"],
      { x: NUMBER, y: NUMBER, to_x: NUMBER, to_y: NUMBER, button: BUTTON, seconds: SECONDS },
      (act, { x, y, to_x, to_y, button = "left", seconds = 0.3 }) => {
        const from = place(x, y), to = place(to_x, to_y), parts = Math.max(2, Math.round((seconds * 1000) / FRAME));
        moveTo(...from);
        act.at(0, () => buttonDown(BUTTONS[button]));
        for (let part = 1; part <= parts; part++) {
          const share = part / parts;
          act.at(seconds * share, () => moveTo(from[0] + (to[0] - from[0]) * share, from[1] + (to[1] - from[1]) * share));
        }
        act.at(seconds + FRAME / 1000, () => buttonUp(BUTTONS[button]));
      }),
    control("scroll", "Turn the mouse wheel over a place", ["x", "y"], { x: NUMBER, y: NUMBER, down: NUMBER, right: NUMBER },
      (act, { x, y, down = 0, right = 0 }) => {
        moveTo(...place(x, y));
        const target = pointer("wheel", { deltaX: right * 100, deltaY: down * 100 });
        target.closest?.("*") && (document.scrollingElement ?? document.body).scrollBy(right * 100, down * 100);
      }),
    control("type_text", "Type text on the keyboard", ["text"], { text: { type: "string", maxLength: 200 } },
      (act, { text }) => [...text].forEach((letter, i) => {
        const key = letter === "\n" ? KEYS.enter : letter === " " ? KEYS.space : keyOf(letter);
        act.at((i * FRAME) / 1000, () => (keyDown(key), keyUp(key)));
      })),
    control("gamepad", "Hold gamepad buttons and sticks for some seconds (0.1 if left out), then release them", [],
      { buttons: { type: "array", items: { type: "string", enum: PAD } }, left: STICK, right: STICK, seconds: SECONDS },
      (act, { buttons = [], left = [0, 0], right = [0, 0], seconds = 0.1 }) => {
        const isNew = !pad;
        setPad(buttons, left, right);
        if (isNew) window.dispatchEvent(Object.assign(new Event("gamepadconnected"), { gamepad: pad }));
        act.at(seconds, () => setPad([], [0, 0], [0, 0]));
      }),
    control("wait", "Let time pass without doing anything", ["seconds"], { seconds: { type: "number", minimum: 0, maximum: 60 } },
      (act, { seconds }) => act.at(seconds, () => {})),
  ];
  const pressKeys = (act, names, seconds) => {
    const keys = names.map(keyOf);
    for (const key of keys) act.at(0, () => keyDown(key));
    for (const key of keys.reverse()) act.at(seconds, () => keyUp(key));
  };
  const setPad = (buttons, left, right) => {
    pad = {
      id: "playtester (STANDARD GAMEPAD)", index: 0, connected: true, mapping: "standard", timestamp: now,
      axes: [left[0], -left[1], right[0], -right[1]],
      buttons: PAD.map((name) => ({ pressed: buttons.includes(name), touched: buttons.includes(name), value: +buttons.includes(name) })),
    };
  };

  // ---------------------------------------------------------------- what the page says about itself

  const options = {};
  let status = "playing";
  let begun = 0;
  let later = {};
  const describe = ({ name, description = "", arguments: schema }) =>
    ({ name, description, arguments: schema ?? { type: "object", properties: {} } });
  const actions = () => {
    const all = options.controls === false ? [] : CONTROLS;
    const own = options.actions ?? [];
    return [...all.filter((one) => !own.some((mine) => mine.name === one.name)), ...own];
  };

  const hello = async () => {
    const can = ["frames", "screenshot"].filter(() => true);
    if (!(await picture())) can.length = 0;
    if (options.reset || given.driven) can.push("reset", "seed");
    if (options.state) can.push("state");
    return {
      op: "hello", protocol: "playtester/1",
      game: options.name || document.title.trim() || location.pathname.split("/").filter(Boolean).pop() || "A web game",
      version: String(options.version ?? ""), engine: options.engine ?? "web",
      about: options.about ?? document.querySelector("meta[name=description]")?.content ?? "",
      actions: actions().map(describe), can,
    };
  };

  const observation = async (request, frames) => {
    const answer = { status: "playing", events: [] };
    try {
      const seen = (await options.observe?.()) ?? {};
      Object.assign(answer, typeof seen === "string" ? { text: seen } : seen);
      if (options.state) answer.state = await options.state();
    } catch (error) {
      complain(error.stack ?? error);
    }
    later = Object.fromEntries((answer.actions ?? []).filter((one) => one.name).map((one) => [one.name, one]));
    if (answer.actions) answer.actions = answer.actions.map((one) => (one.name ? describe(one) : one));
    status = answer.status;
    answer.events = [...answer.events, ...news.splice(0)];
    answer.problems = [...(answer.problems ?? []), ...problems.splice(0)];
    answer.time = Math.round(now - begun) / 1000;
    if (frames?.length) answer.frames = frames;
    if (request.screenshot) answer.screenshot = await picture();
    return answer;
  };

  const act = async (request) => {
    const action = later[request.name] ?? actions().find((one) => one.name === request.name);
    if (!action) throw new Refused(`There is no action ${request.name}. The actions are: ${actions().map((one) => one.name).join(", ")}.`);
    if (status !== "playing") throw new Refused("The game has ended.");
    const values = request.arguments ?? {}, schema = action.arguments ?? {};
    for (const name of schema.required ?? []) if (!(name in values)) throw new Refused(`${action.name} needs the argument ${name}.`);
    for (const [name, value] of Object.entries(values)) {
      const choices = schema.properties?.[name]?.enum;
      if (choices && !choices.includes(value)) throw new Refused(`${name} must be one of: ${choices.join(", ")}.`);
    }
    const start = now;
    let steps = [], end = start;
    const plan = { at: (seconds, work) => (steps.push([start + seconds * 1000, work]), (end = Math.max(end, start + seconds * 1000))) };
    if (action.begin) action.begin(plan, values);
    else if (action.press) pressKeys(plan, action.press, action.seconds ?? 0.1);
    else if (action.do) {
      const said = await action.do(values);
      if (typeof said === "string") throw new Refused(said);
      plan.at(action.seconds ?? 0, () => {});
    } else throw new Error(`the action ${action.name} has neither \`press\` nor \`do\``);
    steps.sort((one, two) => one[0] - two[0]); // keeps the order of what comes at the same time
    const wanted = request.frames ?? 0, frames = [], length = Math.max(end - start, FRAME);
    for (let settle = SETTLE_FRAMES; settle > 0; ) {
      while (steps.length && steps[0][0] <= now + ROUNDING) call(steps.shift()[1]);
      if (frames.length < wanted && now + ROUNDING >= start + (length * frames.length) / wanted) {
        const shot = await picture();
        if (shot) frames.push(shot);
      }
      if (!steps.length && now + ROUNDING >= end) settle--;
      await step();
    }
    return observation(request, frames);
  };

  const reset = async (request) => {
    if (!options.reset) throw new Refused("This page cannot start again by itself.");
    seedDice(request.seed);
    await options.reset(request.seed ?? 0);
    status = "playing";
    begun = now;
    news.length = 0;
    for (let i = 0; i < SETTLE_FRAMES; i++) await step();
    begun = now;
    return observation(request);
  };

  /** One answer of the protocol for one request. */
  const answer = async (request) => {
    try {
      const work = { act, reset, observe: observation, quit: () => ({}) }[request.op];
      if (!work) throw new Refused(`Unknown op: ${request.op}`);
      return { id: request.id, ok: true, ...(await work(request)) };
    } catch (error) {
      if (error instanceof Refused) return { id: request.id, ok: false, error: error.message };
      complain(error.stack ?? error);
      return { id: request.id, ok: true, ...(await observation(request)) };
    }
  };

  /** Resolves when the page has loaded and drawn its first frames. Time runs as usual until then. */
  const ready = (async () => {
    const started = real.now();
    let frames = 0, files = -1, since = started;
    for (;;) {
      await new Promise((done) => real.setTimeout(done, FRAME));
      await step();
      frames++;
      const loaded = performance.getEntriesByType("resource").length;
      if (loaded !== files) [files, since] = [loaded, real.now()];
      const quiet = real.now() - since > QUIET && document.readyState === "complete" && frames >= FIRST_FRAMES;
      const done = options.ready ? await options.ready() : quiet;
      if (done || real.now() - started > PATIENCE) break;
    }
    await document.fonts?.ready;
    begun = now;
  })();

  window.playtester = {
    /** Says more about the game: see the top of this file. */
    connect: (more = {}) => void Object.assign(options, more),
    Refused,
  };
  Object.defineProperty(window, "__playtester", { value: { ready, hello, answer }, configurable: true });

  if (address) {
    const url = new URL(address);
    const socket = new WebSocket(url);
    const send = (message) => socket.send(JSON.stringify(message));
    let turn = new Promise((done) => (socket.onopen = done)).then(() => ready).then(hello).then(send);
    socket.onmessage = ({ data }) => {
      const request = JSON.parse(data);
      if (request.op === "refused") return realConsoleError(`playtester refused this page: ${request.error}`);
      turn = turn.then(() => answer(request)).then(send).then(() => {
        if (request.op === "quit") socket.close();
      });
    };
    // a page cannot always close itself, but it can stop
    socket.onclose = () => window.close();
  }
})();
