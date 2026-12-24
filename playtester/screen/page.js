// What a page shows without having been asked: its text and buttons in words, so that the agent need not guess them
// from the picture, and what three.js draws, for the maker's report. words.js comes first: there a game speaks for itself.
//
// Here are also the short ways to say one thing at the moment when it happens:
//
//   window.playtester?.won("You gathered every comet.");    // or lost(), over()
//   window.playtester?.event("The bell rings.");
//   window.playtester?.playing();                           // a new round has begun in the same page
(() => {
  "use strict";
  const MOST_LINES = 60;
  const events = [];
  let status = "playing";
  let ending = "";
  const finish = (how) => (text = "") => {
    if (status === "playing") [status, ending] = [how, String(text)];
  };
  Object.assign(window.playtester, {
    won: finish("won"),
    lost: finish("lost"),
    over: finish("over"),
    playing: () => void ([status, ending] = ["playing", ""]),
    event: (text) => void (events.length < 100 && events.push(String(text))),
  });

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

  Object.defineProperty(window, Symbol.for("playtester.page"), {
    value: {
      look() {
        const isTop = window.top === window; // the places of a page within the page would be wrong
        const found = { status, ending, events: events.splice(0), text: isTop ? read() : "" };
        const facts = three();
        return facts ? { ...found, three: facts } : found;
      },
    },
  });
})();
