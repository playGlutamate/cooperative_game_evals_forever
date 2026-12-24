// What a page shows without having been asked: its text and buttons in words, so that the agent need not guess them
// from the picture, and what three.js draws, for the maker's report. words.js comes first: there a game speaks for itself.
//
//   window.playtester?.connect({
//     name: "Starfall",                                      // the page's title if left out
//     about: "Catch ten stars before three fall down.",
//     observe: () => `Score ${score}`,                       // or { text, status: "won", events: [...] }
//     state: () => ({ stars }),                              // for you and the report. The agent never sees it
//     actions: [
//       { name: "jump", description: "Jump up", press: ["space"], seconds: 0.3 },
//       { name: "buy", description: "Buy an item", arguments: { item: ["hat", "boat"] }, do: ({ item }) => shop.buy(item) },
//     ],
//     controls: ["wait"],                                    // general controls to keep beside your own actions, or true
//   });
//   window.playtester?.won("You did it.");                   // or lost(), over(), event("The bell rings.")
//
//   window.playtester?.won("You gathered every comet.");    // or lost(), over()
//   window.playtester?.event("The bell rings.");
//   window.playtester?.playing();                           // a new round has begun in the same page
(() => {
  "use strict";
  const MOST_LINES = 60;
  let connected = false;
  const own = { name: "", about: "", observe: null, state: null, actions: [], controls: null };
  const events = [];
  let status = "playing";
  let ending = "";
  const finish = (how) => (text = "") => {
    if (status === "playing") [status, ending] = [how, String(text)];
  };
  class Refusal {
    constructor(reason) {
      this.reason = String(reason);
    }
  }
  const api = {
    /** Everything is optional, and a later call adds to an earlier one. */
    connect(more = {}) {
      connected = true;
      Object.assign(own, more);
    },
    /** Offers one action, or replaces the one of that name. */
    action(name, description, run, args = {}) {
      connected = true;
      own.actions = [...own.actions.filter((one) => one.name !== name), { name, description, arguments: args, do: run }];
    },
    event: (text) => void (events.length < 100 && events.push(String(text))),
    won: finish("won"),
    lost: finish("lost"),
    over: finish("over"),
    /** After a new round has begun in the same page. */
    playing() {
      [status, ending] = ["playing", ""];
    },
    /** Return it from an action, or throw it: `return playtester.refuse("There is a wall.")` */
    refuse: (reason) => new Refusal(reason),
  };
  Object.defineProperty(window, "playtester", { value: api, configurable: true, writable: true });

  // ---- what stands on the page ----

  const PRESSABLE = "button, a[href], select, summary, [role=button], [role=tab], [role=menuitem], [onclick], label";
  const FIELD = "input:not([type=hidden]), textarea";
  const SILENT = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "CANVAS", "SVG", "OPTION"]);
  const oneLine = (text) => String(text).replace(/\s+/g, " ").trim().slice(0, 200);

  function place(element) {
    const box = element.getBoundingClientRect();
    const [x, y] = [box.left + box.width / 2, box.top + box.height / 2];
    if (box.width < 1 || box.height < 1 || x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return null;
    const top = document.elementFromPoint(x, y);
    // Something else lies over it, such as the curtain of a menu. A page may also let the mouse through its texts.
    const covered = top && !element.contains(top) && !top.contains(element) && top.tagName !== "CANVAS";
    return covered ? null : `${Math.round(x)}, ${Math.round(y)}`;
  }
  const isSeen = (element) =>
    element.checkVisibility?.({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true }) ?? true;

  function read() {
    const lines = [];
    const visit = (element) => {
      if (lines.length >= MOST_LINES || SILENT.has(element.tagName.toUpperCase()) || !isSeen(element)) return;
      if (element.matches(FIELD)) {
        const at = place(element);
        const off = element.disabled ? " (disabled)" : "";
        const name = oneLine(element.labels?.[0]?.innerText || element.placeholder || element.name || element.type);
        const value = /checkbox|radio/.test(element.type) ? (element.checked ? "on" : "off") : `"${oneLine(element.value)}"`;
        if (at && /button|submit/.test(element.type)) lines.push(`button "${oneLine(element.value) || name}" at ${at}${off}`);
        else if (at) lines.push(`field "${name}" with ${value} at ${at}${off}`);
        return;
      }
      if (element.matches(PRESSABLE) && !element.querySelector(FIELD)) {
        const at = place(element);
        const name = oneLine(element.innerText || element.title || element.ariaLabel || element.id || "without a name");
        if (at) lines.push(`button "${name}" at ${at}${element.disabled ? " (disabled)" : ""}`);
        return;
      }
      const inside = [...element.children];
      const simple = inside.every((one) => getComputedStyle(one).display.startsWith("inline") && !one.matches(`${PRESSABLE}, ${FIELD}`) && !one.querySelector(`${PRESSABLE}, ${FIELD}, canvas`));
      if (simple) {
        const words = oneLine(element.innerText ?? "");
        const box = element.getBoundingClientRect();
        const outside = box.bottom <= 0 || box.right <= 0 || box.top >= innerHeight || box.left >= innerWidth;
        if (words && !outside) lines.push(words);
        return;
      }
      const loose = oneLine([...element.childNodes].filter((one) => one.nodeType === Node.TEXT_NODE).map((one) => one.data).join(" "));
      if (loose) lines.push(loose);
      for (const one of inside) visit(one);
    };
    if (document.body) visit(document.body);
    return lines.join("\n");
  }

  // ---- three.js ----

  // three.js tells its own developer tools about each scene and renderer through this object.
  const seen = { revision: null, scenes: new Set(), renderers: new Set() };
  const tools = (window.__THREE_DEVTOOLS__ ??= new EventTarget());
  tools.addEventListener("register", (event) => (seen.revision = event.detail?.revision ?? null));
  tools.addEventListener("observe", ({ detail }) => {
    if (detail?.isScene) seen.scenes.add(detail);
    else if (detail?.info?.render) seen.renderers.add(detail);
  });
  const round = (vector) => [vector.x, vector.y, vector.z].map((one) => Math.round(one * 100) / 100);

  /** For the maker: numbers that grow without an end are a leak, and named things say where everything was. */
  function three() {
    if (!seen.revision && !seen.scenes.size && !seen.renderers.size) return undefined;
    const found = { revision: seen.revision, objects: 0, places: {} };
    for (const scene of seen.scenes) {
      scene.traverse((one) => {
        found.objects++;
        if (one.name && one !== scene && Object.keys(found.places).length < 30) found.places[one.name] = round(one.position);
      });
    }
    for (const { info } of seen.renderers) {
      found.draw_calls = (found.draw_calls ?? 0) + info.render.calls;
      found.triangles = (found.triangles ?? 0) + info.render.triangles;
      found.geometries = (found.geometries ?? 0) + (info.memory?.geometries ?? 0);
      found.textures = (found.textures ?? 0) + (info.memory?.textures ?? 0);
    }
    return found;
  }

  // ---- for the tester ----

  function schema(args) {
    if (args?.type === "object") return args;
    const properties = {};
    const required = [];
    for (const [name, rule] of Object.entries(args ?? {})) {
      if (Array.isArray(rule)) properties[name] = { type: typeof rule[0] === "number" ? "number" : "string", enum: rule };
      else properties[name] = typeof rule === "string" ? { type: rule } : rule;
      if (properties[name].default === undefined) required.push(name);
    }
    return { type: "object", properties, required };
  }
  const plain = (value) => {
    try {
      return JSON.parse(JSON.stringify(value ?? null));
    } catch (error) {
      return `cannot be shown: ${error}`;
    }
  };
  // The game's clock stands still now, so an answer that waits for it would never come.
  const soon = async (told) => {
    if (typeof told?.then !== "function") return told;
    const late = {};
    const first = await Promise.race([told, newTasks(20).then(() => late)]);
    if (first === late) throw new Error("playtester: `observe` and `state` must answer without waiting for time to pass");
    return first;
  };
  const newTasks = async (count) => {
    const channel = new MessageChannel();
    for (let i = 0; i < count; i++) {
      await new Promise((go) => {
        channel.port1.onmessage = go;
        channel.port2.postMessage(0);
      });
    }
    channel.port1.close();
  };
  const failed = (error) => window.reportError(error); // as if it had happened in the game
  /** Copies what the maker's code returned, if it is an object that can be sent. */
  const add = (answer, what, value) => {
    const sent = plain(value);
    if (sent && typeof sent === "object") Object.assign(answer, sent);
    else if (sent !== null) failed(new Error(`playtester: ${what} ${sent}`));
  };

  const page = {
    isConnected: () => connected,
    async look() {
      const answer = { name: String(own.name || (window.top === window ? document.title : "")), about: String(own.about ?? ""), text: "", status, events: [], state: {} };
      try {
        const told = await soon(own.observe?.());
        if (typeof told === "string") answer.text = told;
        else if (told) add(answer, "observe", told);
        if (!answer.text) answer.text = read();
      } catch (error) {
        failed(error);
      }
      if (status !== "playing") answer.status = status;
      if (ending) answer.text = [answer.text, ending].filter(Boolean).join("\n");
      answer.events = [...(answer.events ?? []), ...events.splice(0)];
      const facts = three();
      if (facts) answer.state.three = facts;
      try {
        if (own.state) add(answer.state, "state", await soon(own.state()));
      } catch (error) {
        failed(error);
      }
      answer.actions = own.actions.map(({ name, description = "", arguments: args, press, seconds }) => ({
        name, description, arguments: schema(args), press, seconds,
      }));
      answer.controls = own.controls === false ? [] : own.controls;
      return answer;
    },
    /** Begins one of the maker's actions. It may take game time, so ask `progress` until it is done. */
    async act(name, args) {
      const chosen = own.actions.find((one) => one.name === name);
      if (!chosen?.do) return { done: true, refused: `There is no action ${name} now.` };
      const mine = (running = { done: false });
      (async () => {
        const said = await chosen.do(args);
        if (said instanceof Refusal) mine.refused = said.reason;
        else if (said === false) mine.refused = `${name} cannot be done now.`;
        else if (typeof said === "string" && said) events.push(said);
      })()
        .catch((error) => (error instanceof Refusal ? (mine.refused = error.reason) : failed(error)))
        .finally(() => (mine.done = true));
      for (let i = 0; i < 5 && !mine.done; i++) await newTasks(1); // most are done at once
      return plain(mine);
    },
    progress: () => plain(running),
  };
  Object.defineProperty(window, Symbol.for("playtester.page"), { value: page });
})();
