"use strict";
// What an attempt at a task of this game achieved: every graded walk as a thread, beside those of a player that everybody can
// compare with. A walk whose picks are known plays when it is picked.

const told = JSON.parse($("told").textContent), { top: summit, mark } = told;
const fallen = (walk) => (walk.by ? `fell on floor ${walk.lanes.length} to the ${told.foes[walk.by].replace(/^The /, "")}` : `fell on floor ${walk.lanes.length}`);
const fate = (walk) => (walk.there ? told.there : walk.cut === "it stopped" ? `stopped on floor ${walk.lanes.length || 1}` : walk.cut ? `was cut short on floor ${walk.lanes.length || 1}: ${walk.cut}` : fallen(walk));

// The walk's film goes into the game's own page. That has the controls, and starts by itself, four times as fast.
function watch(side, walk) {
  $("film-title").textContent = `${side.title}${side.walks.length > 1 ? `, ${told.unit} ${walk.place + 1}` : ""}: it ${fate(walk)}`;
  const who = (side.who || side.title).replace(/&/g, "&amp;").replace(/"/g, "&quot;");
  $("frame").srcdoc = new TextDecoder().decode(Uint8Array.from(atob($("walk-page").textContent), (c) => c.charCodeAt(0))).replace("WALK-GOES-HERE", () => $(walk.film).textContent).replace("WHO-WALKED", () => who);
  $("film").showModal();
}
$("frame").addEventListener("load", () => {
  const inside = $("frame").contentDocument;
  const begin = (tries) => { if (!$("film").open || !inside?.body) return; if (inside.documentElement.dataset.ready !== "yes") { if (tries) setTimeout(begin, 100, tries - 1); return; } if (calm) return; const pace = inside.getElementById("pace"); pace.click(); pace.click(); inside.getElementById("play").click(); };
  begin(50);
});
$("film").addEventListener("close", () => { $("frame").srcdoc = ""; });

function show(side) {
  // `by` is empty for a walk that got there, so that its thread leaves the picture at the top.
  const walks = side.walks.map((w, place) => ({ ...w, place, by: w.there ? "" : w.by || "?" })), told_ = (w) => fate({ ...w, by: w.by === "?" ? "" : w.by }), there = walks.filter((w) => w.there).length;
  const box = el("div", { className: "wood" }, el("canvas"), el("ol"), summit === 20 && el("div", { className: "lost" }), !walks.length && el("p", { className: "empty", textContent: side.empty })), note = el("p", { className: "note", textContent: side.note });
  const climb = new Climb(box, { floors: summit, shown: () => walks, first: walks.length > 1 ? 0 : 0.5 }), best = walks.find((w) => w.best);
  climb.canvas.setAttribute("role", "img"); climb.canvas.setAttribute("aria-label", `${there} of ${walks.length} walks ${told.there.replace(/^it /, "")}`);
  const bar = walks.length > 1 && el("div", { className: `bar ${mark && there >= mark ? "there" : ""}` }, el("i", { style: `width:${(there / walks.length) * 100}%` }), mark && el("u", { style: `left:${(mark / walks.length) * 100}%` }), mark && el("small", { style: `left:${(mark / walks.length) * 100}%`, textContent: `${mark} to pass` }));
  const button = best?.film && el("button", { type: "button", className: "best", textContent: walks.length > 1 ? "Watch its best walk" : "Watch the walk" });
  if (button) button.addEventListener("click", () => watch(side, best));
  climb.canvas.addEventListener("click", (e) => { const walk = climb.near(e); if (walk?.film) watch(side, { ...walk, by: walk.by === "?" ? "" : walk.by }); });
  climb.canvas.addEventListener("pointermove", (e) => { const walk = climb.near(e); climb.canvas.style.cursor = walk?.film ? "pointer" : ""; const words = walk ? `${walks.length > 1 ? `${told.unit[0].toUpperCase()}${told.unit.slice(1)} ${walk.place + 1}: it` : "It"} ${told_(walk)}.${walk.film ? " Click to watch." : ""}` : side.note; if (note.textContent !== words) note.textContent = words; });
  climb.canvas.addEventListener("pointerleave", () => { note.textContent = side.note; });
  $("sides").append(el("section", {}, el("h2", { textContent: side.title }), walks.length > 1 && el("p", { className: "count" }, el("b", { textContent: there }), `of ${many(walks.length)} ${told.counted}`), bar, box, button, note));
  climb.size(); new ResizeObserver(() => climb.size()).observe(box);
  // Once, everybody climbs. Whoever wants less motion sees where they ended.
  if (!calm) { climb.clear(); for (const walk of walks) climb.send(walk, true); }
}

$("patterns").innerHTML = patterns(); $("title").innerHTML = title();
$("result").textContent = told.result; $("who").textContent = told.who; $("kept").textContent = told.kept; $("kept").hidden = !told.kept;
$("passed").textContent = told.passed ? "Passed" : "Not passed"; $("passed").classList.toggle("yes", told.passed);
told.sides.forEach(show);
document.documentElement.dataset.ready = "yes";
