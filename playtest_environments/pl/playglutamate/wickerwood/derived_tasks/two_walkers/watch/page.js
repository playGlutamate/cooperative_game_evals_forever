// Shows one moment at a time. All words from players go in as text, never as markup.
const { moments, note, limits, most_bark: mostBark } = JSON.parse(document.getElementById("data").textContent);
const ROLES = ["Lookout", "Keeper"], SPEED = 1500;
const $ = (id) => document.getElementById(id);
let at = 0, timer = 0;

function make(tag, name = "", text = "") {
  const element = document.createElement(tag);
  if (name) element.className = name;
  if (text) element.textContent = text;
  return element;
}
function drawn(markup, name) {
  const element = make("div", name);
  element.innerHTML = markup; // only from art.js, with names of our own
  return element;
}
function bar(value, most, text, name = "") {
  const element = make("div", `bar ${name}`), fill = make("i");
  fill.style.width = `${(100 * value) / most}%`;
  element.append(fill, make("span", "", text));
  return element;
}

// What each of them has said in this round, up to now.
function said(index) {
  const words = [null, null];
  for (let i = index; i >= 0 && moments[i].round === moments[index].round; i--) {
    if (moments[i].moment === "speak") words[0] = moments[i].said;
    if (moments[i].moment === "keeper") words[1] = moments[i].said;
  }
  return words;
}

function caption(now) {
  const name = (place) => now.foes[place].name;
  const quote = (text, who) => (text ? `The ${who} says “${text}”.` : `The ${who} says nothing.`);
  switch (now.moment) {
    case "start": return `Two walkers set out with ${now.bark} bark. Each can say ${limits.talk} characters in all.`;
    case "speak": return `The Lookout sees the blows coming. ${quote(now.said, "Lookout")}`;
    case "keeper": {
      const wards = now.cards.map((c) => `ward ${c.ward} in front of the ${name(c.foe)}`);
      return `The Keeper puts ${wards.join(" and ") || "up no ward"}. ${quote(now.said, "Keeper")}`;
    }
    case "lookout": {
      const hits = now.cards.map((c) => `the ${name(c.foe)} for ${c.hit}${c.season === now.season ? " (in season)" : ""}`);
      return hits.length ? `The Lookout hits ${hits.join(" and ")}.` : "The Lookout hits nobody.";
    }
    case "blows": {
      const blows = now.foes.filter((f) => f.bark).map((f) =>
        f.blow ? `The ${f.name} strikes for ${f.blow}: ${f.through ? `${f.through} comes through` : "all of it is stopped"}.` : `The ${f.name} holds still.`);
      return blows.join(" ") || "No foe is left to strike.";
    }
    case "won": return `All ${limits.fights} fights are won.`;
    case "lost": return now.bark ? "Night falls before they are through." : `Their bark is gone in fight ${now.fight}.`;
    default: return "The attempt stops here.";
  }
}

function foe(now, one, place) {
  const element = make("div", `foe${one.bark ? "" : " down"}`);
  if (one.bark) element.append(make("span", "tag", one.blow ? `strikes for ${one.blow}` : "holds still"));
  element.append(drawn(body(one.kind), "body"));
  if (one.ward) {
    const ward = drawn(sign("guard"), "ward");
    ward.append(make("b", "", String(one.ward)));
    element.append(ward);
  }
  const hits = now.cards.filter((card) => card.foe === place && card.hit).map((card) => card.hit);
  if (hits.length) element.append(make("span", "hit", `−${hits.reduce((a, b) => a + b)}`));
  element.append(make("strong", "", one.name), bar(one.bark, one.most, `${one.bark}/${one.most}`));
  return element;
}

function card(one) {
  const element = make("li");
  if (one.ward) {
    element.append(drawn(sign("guard"), "shield"), make("b", "", String(one.ward)), make("div", "", "ward"));
  } else {
    element.append(drawn(picture("twig_jab", one.season), "twig"), make("b", "", String(one.number)), make("div", "", one.season));
  }
  return element;
}

function pane(now, who, words) {
  const element = $(`pane-${who}`), facts = make("dl");
  const blows = now.foes.filter((f) => f.bark).map((f) => `${f.name} ${f.blow}`).join(", ") || "none";
  const rows = [
    ["Sees alone", who ? `The season is ${now.season}` : `Blows: ${blows}`, ""],
    ["Cannot see", who ? "how hard the foes will strike" : "the season", "not"],
  ];
  for (const [term, text, name] of rows) facts.append(make("dt", "", term), make("dd", name, text));
  const spoken = words[who], quiet = spoken === null ? "Has not spoken in this round" : "Says nothing";
  const hand = make("ul", "hand");
  hand.append(...now.hands[who].map(card));
  element.replaceChildren(
    make("h2", "", `The ${ROLES[who]}`), facts, make("p", `word${spoken ? "" : " none"}`, spoken || quiet),
    bar(now.left[who], limits.talk, `${now.left[who]} of ${limits.talk} characters left`, "left"), hand,
  );
  element.classList.toggle("now", now.moment === (who ? "keeper" : "speak") || (!who && now.moment === "lookout"));
}

function show(index) {
  at = Math.max(0, Math.min(moments.length - 1, index));
  const now = moments[at], words = said(at), lost = now.moment === "blows" ? now.foes.reduce((sum, f) => sum + f.through, 0) : 0;
  $("wood").innerHTML = wood(now.season, false);
  const team = $("team");
  team.replaceChildren(drawn(body("walker"), "body"), make("strong", "", `Fight ${now.fight} of ${limits.fights}, round ${now.round}`), bar(now.bark, mostBark, `${now.bark}/${mostBark} bark`));
  if (lost) team.append(make("span", "tag", `−${lost} bark`));
  team.append(make("span", "tag", `It is ${now.season}`));
  $("foes").replaceChildren(...now.foes.map((one, place) => foe(now, one, place)));
  $("told").textContent = caption(now);
  pane(now, 0, words);
  pane(now, 1, words);
  $("bar").value = at;
  $("count").textContent = `${at + 1} of ${moments.length}`;
  if (at === moments.length - 1) stop();
}
function stop() {
  clearInterval(timer);
  timer = 0;
  $("play").textContent = "Play";
}
function toggle() {
  if (timer) return stop();
  if (at === moments.length - 1) show(0);
  timer = setInterval(() => show(at + 1), SPEED);
  $("play").textContent = "Pause";
}

$("patterns").innerHTML = patterns();
$("note").textContent = note;
$("bar").max = moments.length - 1;
$("bar").oninput = (event) => { stop(); show(Number(event.target.value)); };
$("back").onclick = () => { stop(); show(at - 1); };
$("on").onclick = () => { stop(); show(at + 1); };
$("play").onclick = toggle;
addEventListener("keydown", (event) => {
  if (event.target.id === "bar" || event.ctrlKey || event.metaKey || event.altKey) return;
  const does = { ArrowLeft: "back", ArrowRight: "on", " ": "play" }[event.key];
  // A button that has the focus answers to the space bar by itself.
  if (!does || (event.key === " " && event.target.tagName === "BUTTON")) return;
  event.preventDefault();
  $(does).click();
});
show(0);
