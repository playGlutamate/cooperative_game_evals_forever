"use strict";
// What the agent did, beside its film: each call with its answer, or the results of all games of its bot.
// `attempt_page.py` puts the data into the page. It only ever reaches the page through textContent.

const attempt = $("attempt") && JSON.parse($("attempt").textContent);

function besideTheFilm(player) {
  const make = (tag, props = {}, ...children) => { const node = Object.assign(document.createElement(tag), props); node.append(...children.filter(Boolean)); return node; };
  const { calls, games } = attempt, goals = make("ul", { className: "goals" }, ...attempt.checks.map(({ name, passed, detail }) => make("li", { className: passed ? "yes" : "no" }, make("b", { textContent: name.replaceAll("_", " ") }), detail && ` ${detail}`)));
  const head = make("header", {}, make("h1", { textContent: attempt.task.replaceAll("_", " ") }), make("p", { className: attempt.passed ? "passed" : "failed", textContent: `${attempt.passed ? "Passed" : "Not passed"}: ${attempt.summary}` }), goals);
  const list = make("ol", { className: "calls" }), side = make("aside", { id: "beside", ariaLabel: "What the agent did" }, head, list);
  const jump = (frame) => { $("opening").hidden = true; player.seek(player.timeline.second(Math.min(frame, player.film.count - 1)), 0.5); player.stir(); };

  if (attempt.parts) {
    const parts = new Parts(player, attempt.parts, make), moments = make("ol", { className: "moments" }, ...parts.moments().map(([step, text]) => {
      const go = make("button", { type: "button" }, make("small", { textContent: `Step ${step}` }), text); go.addEventListener("click", () => { player.play(false); jump(step); });
      return make("li", {}, go);
    }));
    head.append(make("p", { className: "rule", textContent: `${attempt.parts.equal ? "At the end of the game both have to beat a worm." : "Two fight a worm."} Its shell opens only while one of them holds the root, and only to the sword of the other.` }));
    if (attempt.habit) head.append(make("p", { className: "rule" }, make("b", { textContent: `This stranger: ${attempt.habit[0]}. ` }), attempt.habit[1]));
    side.insertBefore(make("section", { ariaLabel: "The fight in a few steps" }, make("h2", { textContent: "The fight, step by step" }), moments, make("p", { className: "fine", textContent: "Read from what both did and said. What a bot thought is not recorded." })), list);
  }
  let before = 0;
  const rows = calls.map((call, n) => {
    const from = before; before = call.frame;
    const title = make("button", { type: "button", className: "call" }, make("small", { textContent: n + 1 }), make("b", { textContent: call.tool }), ` ${call.with}`);
    const row = make("li", { className: call.refused ? "refused" : "" }, call.said && make("p", { className: "thought", textContent: call.said }), title, make("pre", { textContent: call.answer }));
    title.addEventListener("click", () => { player.play(false); jump(from); mark(n); });
    list.append(row);
    return { row, from, to: call.frame };
  });
  // Many fights beside a few strangers: one row for each stranger, a square for each fight.
  if (attempt.beside) {
    list.className = "beside-whom"; goals.classList.add("many");
    list.append(make("li", { className: "title", textContent: "All fights, one square each" }), ...attempt.beside.map(({ name, habit, fights }) => make("li", { title: habit, className: fights.some(({ shown }) => shown) ? "now" : "" }, make("span", { textContent: name }), make("div", {}, ...fights.map((f) => make("i", { className: `${f.won ? "won" : "lost"}${f.shown ? " shown" : ""}`, title: `${f.won ? "Won" : "Lost"} in step ${f.steps}${f.problem ? `. ${f.problem}` : ""}` }))), make("b", { textContent: `${fights.filter((f) => f.won).length} of ${fights.length}` }))));
  } else if (games.length) {
    list.className = "games"; goals.classList.add("many");
    if (games.length > 1) head.append(make("p", { textContent: `The film shows world ${attempt.shown + 1}, the best of ${games.length} hidden ones.` }));
    games.forEach((game, n) => {
      const bar = make("i"); bar.style.width = `${(game.milestones / 9) * 100}%`;
      list.append(make("li", { className: `${game.status}${n === attempt.shown ? " now" : ""}` }, make("span", { textContent: `World ${n + 1}` }), make("div", {}, bar), make("b", { textContent: game.status === "won" ? "won" : `${game.milestones} of 9` }), game.problem && make("small", { textContent: game.problem })));
    });
  }
  // Beside the body and not in it, because the body becomes the frame of the film.
  document.documentElement.append(side);
  document.body.classList.add("beside");

  if (!rows.length) return;
  let now = -1;
  const mark = (n) => {
    if (n === now) return;
    rows[now]?.row.classList.remove("now"); rows[n].row.classList.add("now"); now = n;
    list.scrollTo({ top: rows[n].row.offsetTop - list.offsetTop - 60, behavior: player.calm || player.playing ? "auto" : "smooth" });
  };
  const step = (by) => { const to = clamp(now + by, 0, rows.length - 1); player.play(false); jump(rows[to].from); mark(to); };
  addEventListener("keydown", (e) => { const by = { n: 1, p: -1 }[e.key]; if (by && !e.ctrlKey && !e.metaKey && !e.altKey) step(by); });
  const [back, next] = [["Call before", -1], ["Next call", 1]].map(([text, by]) => { const button = make("button", { type: "button", textContent: text }); button.addEventListener("click", () => step(by)); return button; });
  $("where").after(back, next);
  const follow = () => {
    // The call whose steps are being played. A call that takes no step stays marked only while the film rests.
    const f = Math.floor(player.timeline.frame(player.second)), chosen = rows[now];
    const rests = chosen && !player.playing && f >= chosen.from && f <= chosen.to;
    if (!rests) { const n = rows.findIndex(({ from, to }) => f >= from && f < to); mark(n < 0 ? rows.length - 1 : n); }
    requestAnimationFrame(follow);
  };
  follow();
}
