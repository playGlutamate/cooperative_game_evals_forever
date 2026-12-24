"use strict";
// The bot beside you in a live game: what it is doing, where it is, what it says, and a few words to say back.
// The words travel inside the next action, as the game's own `say`. `reference_bot/partner.py` listens to them.

// What you can say, by where the two of you are. The key is a shortcut, and "hold" is said with your hands.
const ORDERS = { come: ["Come here", "z"], stay: ["Wait here", "n"], "go on": ["Go on", "m"] };
const TALK = {
  way: Object.keys(ORDERS), home: Object.keys(ORDERS), lair: Object.keys(ORDERS), fight: ["yours", "mine", "now"],
};
const SAID = {
  ...WORDS, come: "Come here.", stay: "Wait here.", "go on": "Go on.", yours: "You hold the root, I strike.", mine: "I hold the root, you strike.",
  take: "My hands slipped. Take over!",
};
const TOGETHER = {
  workbench: "One workbench is enough for both.",
  armour: "You both need an iron helm, plate and boots. Neither can give the other anything.",
  rootworld: "With an iron pick, dig through the dark rock at the bottom. Wait for the bot if it has no armour yet.",
  boss_down: "Cut the galls, the last one when the bot waits at the heartroot. Then hold the root whenever it calls.",
  bloom: "Whoever has the heartseed plants it at the sapling.",
};

// What the help card says first when you play together.
const DUTIES = [
  ["The bot", "Gathers, digs and fights near you, and says what it is doing. It leaves the first of everything to you"], ["Its work", "It only moves when you do. Let time pass if it needs a while"],
  ["Armour", "Each of you needs your own. You cannot hand anything over"], ["The worm", "Its shell opens only while one of you holds the glowing root. Hold it when the bot calls, and it strikes. You may also swap"],
  ["A fall", "Ends the game for both, so look after each other"], 
  // A phone has no keys.
  ...(matchMedia("(pointer: coarse)").matches ? [["Say", "The buttons Come here, Wait here and Go on"], ["Hold the root", "In the fight. Keep the yellow button pressed"]]
    : [["Say", "Come here: Z. Wait here: N. Go on: M"], ["Hold the root", "G, near the glowing root"]]),
];

class Company {
  constructor(live) {
    this.live = live; this.last = ""; this.words = [null, null];
    const { make } = live, chip = (text, run, title = "") => { const b = make("button", { type: "button", textContent: text, title }); b.addEventListener("click", () => { run(); b.blur(); }); return b; };
    this.hearts = make("span", { className: "vitals health" }); this.doing = make("p", { id: "doing", role: "status" }); this.place = make("small");
    this.talk = make("div", { id: "talk", ariaLabel: "Say to the bot" }); this.talk.setAttribute("role", "group");
    this.chips = Object.fromEntries([...new Set(Object.values(TALK).flat())].map((word) => [word, chip(ORDERS[word]?.[0] ?? { yours: "You hold, I strike", mine: "I hold, you strike", now: "Hold it now!" }[word], () => this.tell(word), ORDERS[word] ? `Key ${ORDERS[word][1].toUpperCase()}` : "")]));
    this.pass = chip("Let time pass", () => this.passing(!live.passing), "Until something happens, or the bot says something");
    this.hold = make("button", { type: "button", id: "hold", textContent: "Hold the root", title: "Key G. Keep it pressed" });
    this.hold.addEventListener("pointerdown", (e) => { e.preventDefault(); live.keys.add("g"); live.tapped.add("g"); });
    for (const kind of ["pointerup", "pointerleave", "pointercancel"]) this.hold.addEventListener(kind, () => live.keys.delete("g"));
    this.talk.append(...Object.values(this.chips), this.hold, this.pass);
    this.box = make("section", { id: "company", ariaLabel: "The bot beside you" }, make("div", {}, make("strong", { textContent: "The bot" }), this.hearts), this.doing, this.place, this.talk);
    document.body.append(this.box);
    this.icons = Array.from({ length: 10 }, () => this.hearts.appendChild(document.createElement("i")));
  }

  // Another game: with the bot or without it.
  start() {
    const on = Boolean(this.live.film.partner);
    this.box.hidden = !on; document.body.classList.toggle("company", on);
    this.last = ""; this.words = [null, null]; this.passing(false);
    for (const id of ["say1", "say2"]) { $(id).hidden = !on; $(id).classList.remove("on"); }
  }

  // An action of yours, with the words in it. Nothing else happens in that step.
  tell(word) { this.last = word; this.news(this.live.news); this.live.once = ["wait", { say: word }]; this.mark(); }
  mark() { for (const [word, b] of Object.entries(this.chips)) b.setAttribute("aria-pressed", String(word === this.last)); }

  passing(on) { this.live.passing = on; this.pass.setAttribute("aria-pressed", String(on)); }

  // Hands on the root say who holds it, if you have not said so before.
  grip() { const say = this.last === "mine" ? {} : { say: "mine" }; this.last = "mine"; this.mark(); return ["hold", say]; }

  news({ partner, status }) {
    if (!partner) return;
    this.talk.hidden = status !== "playing";
    this.doing.textContent = partner.doing;
    // In the fight, only what would change something: to swap, and to call while the bot is at the root.
    const fight = partner.phase === "fight", holds = ["yours", "now"].includes(this.last), useless = holds ? "yours" : "mine";
    for (const [word, b] of Object.entries(this.chips)) b.hidden = !TALK[partner.phase].includes(word) || word === useless || (word === "now" && !holds);
    this.pass.hidden = fight;
    this.chips["go on"].textContent = partner.phase === "lair" ? "You cut the last gall" : ORDERS["go on"][0];
    this.box.style.top = `${$("goal").getBoundingClientRect().bottom + 10}px`; // the goal may take two lines
    this.hold.hidden = !fight || holds; this.mark();
  }

  // What was said in a new frame, and whether time should stop passing.
  hear(frame, before) {
    frame.players.forEach((p, who) => { if (p.said) this.words[who] = { text: p.said, until: performance.now() + (who ? 5200 : 2200) }; });
    if (this.live.passing && (frame.players[0].health < before.health || frame.events?.some((e) => ["dusk", "dawn", "milestone", "boss", "death"].includes(e.kind)) || Boolean(frame.players[1].said))) this.passing(false);
  }

  draw() {
    const { live } = this, { film } = live;
    if (!film.partner) return;
    const f = live.timeline.frame(live.second), you = film.playerAt(f), bot = film.partner.playerAt(f);
    this.icons.forEach((icon, i) => { icon.className = bot.health >= i * 2 + 2 ? "full" : bot.health > i * 2 ? "half" : ""; });
    this.place.textContent = this.where(you.pos, bot.pos);
    // Its call before the night is worth more than the title of a milestone.
    document.body.classList.toggle("called", ["dig", "wait"].includes(live.news.partner?.shelter.phase) && performance.now() < (this.words[1]?.until ?? 0));
    [you, bot].forEach((p, who) => this.bubble($(who ? "say2" : "say1"), this.words[who], p.pos));
  }

  // Where it is, seen from the camera, as the keys go.
  where(you, bot) {
    const [x, y, z] = sub3(bot, you), flat = Math.hypot(x, z), far = Math.round(flat);
    if (flat < 4 && Math.abs(y) < 3) return "Beside you";
    const { turn } = this.live.manual, ahead = -Math.sin(turn) * x - Math.cos(turn) * z, right = Math.cos(turn) * x - Math.sin(turn) * z;
    const side = flat < 3 ? "" : Math.abs(ahead) > Math.abs(right) ? (ahead > 0 ? " ahead" : " behind you") : right > 0 ? " to the right" : " to the left";
    return [flat < 3 ? "" : `${far} blocks${side}`, Math.abs(y) < 3 ? "" : `${Math.abs(Math.round(y))} ${y < 0 ? "below" : "above"}`].filter(Boolean).join(", ");
  }

  bubble(e, said, pos) {
    const on = Boolean(said) && performance.now() < said.until;
    e.classList.toggle("on", on);
    if (!on) return;
    const { live } = this, key = said.text.split(" ")[0], words = SAID[said.text] ?? SAID[key] ?? said.text;
    if (e.said !== said) { e.said = said; e.children[0].textContent = words; e.children[1].textContent = ""; }
    let { x, y, box } = live.onScreen(add3(pos, [0, 2.4, 0]));
    const half = e.offsetWidth / 2 + 10;
    // Out of sight: at the top, clear of the name and the goal.
    if (x < box.left || x > box.right || y < box.top || y > box.bottom) { x = box.left + box.width / 2; y = 0; }
    // What stands at the edge stays readable: beside it if there is room, or else below.
    for (const edge of [$("goal"), this.box]) {
      const { right, top, bottom } = edge.getBoundingClientRect(), left = clamp(x, box.left + half, Math.max(box.left + half, box.right - half)) - half, foot = clamp(y, box.top + e.offsetHeight + 12, box.bottom - 90);
      if (left > right || foot < top || foot - e.offsetHeight > bottom) continue;
      if (right + 2 * half <= box.right) x = right + half; else y = bottom + e.offsetHeight + 12;
    }
    e.style.left = `${clamp(x, box.left + half, Math.max(box.left + half, box.right - half))}px`;
    e.style.top = `${clamp(y, box.top + e.offsetHeight + 12, box.bottom - 90)}px`;
  }

  // What the end means for two.
  ending(status, death) {
    if (status === "won") return ["The tree blooms", "You two did it together."];
    if (!death || death.by === "time") return ["Time is up", ""];
    return [death.player ? "The bot fell" : "You fell", "With two keepers, one fall ends the game for both."];
  }
}
