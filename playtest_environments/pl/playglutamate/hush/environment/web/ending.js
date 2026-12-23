// The end of a dive, for one player and for a crew. Everything it says comes from the server's log of the dive.
const TITLES = { won: "Everybody is out!", sunk: "The beast sank you.", no_air: "The air is gone." };
const STATIONS = { sonar: "Sonar", chart: "Chart", engine: "Engine", helm: "Helm" };
const BUBBLES = 24;

const element = (name, text = "", attributes = {}) => {
  const made = document.createElement(name);
  made.textContent = text;
  Object.entries(attributes).forEach(([key, value]) => made.setAttribute(key, value));
  return made;
};

/** `who` gives the name of whoever was at a station. Names are set as text, never as HTML. */
export function showEnding(box, { outcome, cave, ending }, who) {
  const won = outcome === "won";
  box.classList.toggle("won", won);
  const parts = [element("p", `${cave.title} · ${ending.text}`, { class: "how" })];
  if (ending.why) parts.push(element("p", ending.why, { class: "why" }));
  const crew = element("ul", "", { "aria-label": "The crew" });
  for (const [station, name] of Object.entries(STATIONS)) {
    const line = element("li", "", { "data-station": station });
    line.append(element("b", name), element("span", who(station)));
    crew.append(line);
  }
  const bubbles = element("div", "", { class: "bubbles", "aria-hidden": "true" });
  for (let i = 0; won && i < BUBBLES; i++) {
    const [left, size, late] = [(i * 41 + 7) % 100, 4 + ((i * 7) % 11), ((i * 13) % 40) / 10];
    const bubble = element("i");
    Object.assign(bubble.style, { left: `${left}%`, width: `${size}px`, height: `${size}px`, animationDelay: `-${late}s` });
    bubbles.append(bubble);
  }
  box.replaceChildren(bubbles, element("h2", TITLES[outcome], { role: "status" }), ...parts, crew);
}
