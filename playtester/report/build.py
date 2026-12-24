"""Turns the record of a run into findings. Everything here is counted or quoted, and nothing is made up.

A finding is either `measured`, which this program saw happen, or `said`, which is the opinion of a player.
The two are never mixed.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playtester.agents.confirm import Replayed
from playtester.agents.interface import JsonObject
from playtester.agents.scripted import lines_of
from playtester.agents.session import AGAIN, LOOK
from playtester.controls import STANDARD_ACTIONS

SCHEMA = "playtester-report/1"
QUIET = 12  # actions without anything new, before we call it a finding
TRIED = 3  # times that an action must have been tried before we say that it does nothing
HAVE_OPINIONS = ("model", "outside")
AGAIN_FIELDS = ("tries", "happened", "shortened", "file", "seed")
# Controls that every engine offers. That a game does not use the mouse wheel is no news.
GENERIC = frozenset({*STANDARD_ACTIONS, "wait", "input", "look", "do", "talk"})
TROUBLE, FUN, BUG, IDEA = "confusing", "fun", "bug", "idea"
FAMILY = {"confusing": TROUBLE, "stuck": TROUBLE, "fun": FUN, "bug": BUG, "idea": IDEA}
NUMBERS = re.compile(r"0x[0-9a-fA-F]+|\d+")
PYTHON_LINE = re.compile(r'File "([^"]+)", line (\d+)')
LONGEST_TITLE = 140
FAULTS = ("no_start", "crash", "hang", "problem")
WORDS = re.compile(r"[^\W_]{3,}")
ENDINGS = ("ings", "ing", "ies", "ed", "es", "s")
SMALL_WORDS = frozenset(
    """the and but for not was were are with that this from into have has had did does its it's you your they
    them then than when what which who why how all any can could would should there here very too just only
    after before again about nothing something thing things didn don game player play played""".split()
)


@dataclass(frozen=True, slots=True)
class Report:
    """The report of one run. `data` is what report.json holds."""

    path: Path
    data: JsonObject

    @property
    def headline(self) -> str:
        return str(self.data["headline"])

    @property
    def crashed(self) -> bool:
        """The game crashed or stopped answering at least once."""
        return any(f["kind"] in ("crash", "hang") for f in self.data["findings"])

    @property
    def errors(self) -> list[str]:
        """The game's own errors, one short line for each: `KeyError: 'plank 3' (raft.py, line 9)`."""
        return [str(f["title"]).replace("`", "") for f in self.data["findings"] if f["kind"] in FAULTS]

    @property
    def status(self) -> str:
        """The best that a player reached: `won`, `lost`, `over` or `playing`."""
        reached = {o["status"] for p in self.data["players"] for o in p["outcomes"]}
        return next((s for s in ("won", "lost", "over") if s in reached), "playing")

    @property
    def replay(self) -> str:
        """What came of the rule `replay`: `confirmed`, `differs at action 7: state` or `not checked: why`.
        Empty without the rule."""
        return replay_in_words(self.data.get("replay"))

    @property
    def differs(self) -> bool:
        """The game promised to be the same again, and was not. Only the rule `replay` finds that out."""
        return bool(self.data.get("replay")) and self.data["replay"]["result"] == "differs"

    @property
    def actions(self) -> int:
        return sum(p["actions"] for p in self.data["players"])

    @property
    def cost(self) -> float | None:
        """Dollars that were spent, at the API's prices. None if that is not known."""
        cost: float | None = self.data["cost"]
        return cost

    @property
    def feelings(self) -> list[JsonObject]:
        """What the players said they felt, from 0 to 1, in order. Empty without a model."""
        return list(self.data["feelings"])

    @property
    def enjoyment(self) -> float | None:
        """The mean over the session. With several players, the mean of their means. None if nobody said."""
        return self._felt("enjoyment")

    @property
    def confusion(self) -> float | None:
        return self._felt("confusion")

    def _felt(self, scale: str) -> float | None:
        value: float | None = self.data["felt"].get(scale)
        return value

    @property
    def findings(self) -> list[JsonObject]:
        return list(self.data["findings"])


def words(text: str) -> frozenset[str]:
    """The words that carry meaning, without their endings, so that `doors` is `door`."""
    found = set()
    for word in WORDS.findall(text.lower()):
        if word in SMALL_WORDS:
            continue
        for ending in ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[: -len(ending)]
                break
        found.add(word)
    return frozenset(found)


def same_topic(a: JsonObject, b: JsonObject) -> bool:
    """Whether two notes speak of the same thing, by the words they share. Simple, and the report says so."""
    about_a, about_b = words(a["about"]), words(b["about"])
    if about_a and about_b and len(about_a & about_b) >= max(1, 0.6 * min(len(about_a), len(about_b))):
        return True
    all_a, all_b = about_a | words(a["text"]), about_b | words(b["text"])
    common = len(all_a & all_b)
    return common >= 4 and common >= 0.5 * min(len(all_a), len(all_b))


def _replay(line: JsonObject) -> JsonObject:
    return {name: line[name] for name in ("result", "actions", "action", "fields", "why")}


def replay_in_words(found: JsonObject | None) -> str:
    return "" if found is None else str(Replayed(**{**found, "fields": tuple(found["fields"])}))


def build(folder: Path) -> JsonObject:
    lines = list(lines_of(folder))
    run = next((line for line in lines if line["type"] == "run"), {})
    ids = [line["player"] for line in lines if line["type"] == "player"]
    by_player = {i: [line for line in lines if line.get("player") == i] for i in ids}
    players = [_player(i, mine) for i, mine in by_player.items()]
    findings = [
        *_failures(by_player),
        *_problems(by_player),
        *_idle_actions(by_player),
        *_quiet(players),
        *_opinions(by_player),
    ]
    for number, finding in enumerate(findings, 1):
        finding["id"] = f"f{number}"
    scales = list(run.get("feelings") or ())
    talkers = [p["id"] for p in players if p["kind"] in HAVE_OPINIONS]
    data: JsonObject = {
        "schema": SCHEMA,
        "run": run.get("run", folder.name),
        "began": run.get("began", ""),
        "complete": any(line["type"] == "done" and not line.get("interrupted") for line in lines),
        "headline": "",
        "game": run.get("game") or {"name": "", "version": "", "engine": "", "about": ""},
        "seed": run.get("seed"),
        "limits": run.get("limits") or {},
        "players_saw_state": bool(run.get("show_state")),
        "question": run.get("question") or "",
        "goal": {"name": run.get("goal_name") or "", "text": run.get("goal") or ""},
        "answers": [
            {"player": p["id"], "text": p["review"]["answer"]} for p in players if p["review"].get("answer")
        ],
        "mode": run.get("mode", "single"),
        "replay": next((_replay(line) for line in lines if line["type"] == "replay"), None),
        "scales": scales,
        "feelings_when": run.get("feelings_when") or "during",
        "feelings": _feelings(by_player),
        "felt": {scale: _mean([p["felt"].get(scale) for p in players]) for scale in scales},
        "players": players,
        "with_opinions": len(talkers),
        "findings": findings,
        "cost": _sum(p["cost"] for p in players),
    }
    data["headline"] = _headline(data)
    return data


def _mean(values: Iterable[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return round(sum(known) / len(known), 3) if known else None


def _feelings(by_player: dict[str, list[JsonObject]]) -> list[JsonObject]:
    return [
        {
            "player": player,
            "action": line["step"],
            "time": line["time"],
            **line["values"],
            "note": line["note"],
        }
        for player, mine in by_player.items()
        for line in mine
        if line["type"] == "feel"
    ]


def _felt(mine: list[JsonObject]) -> JsonObject:
    """The mean of each scale, over what this player said."""
    said = [line["values"] for line in mine if line["type"] == "feel"]
    return {scale: _mean([values.get(scale) for values in said]) for scale in (said[0] if said else ())}


def _sum(costs: Iterable[float | None]) -> float | None:
    """None if the cost of anybody is unknown."""
    known = list(costs)
    return None if None in known else round(sum(c for c in known if c is not None), 4)


def _steps(mine: list[JsonObject]) -> list[JsonObject]:
    return [line for line in mine if line["type"] == "step"]


def _player(player: str, mine: list[JsonObject]) -> JsonObject:
    first = next(line for line in mine if line["type"] == "player")
    end: JsonObject = next((line for line in mine if line["type"] == "end"), {})
    review: JsonObject = next((line for line in mine if line["type"] == "review"), {})
    steps = _steps(mine)
    acted = [s for s in steps if s["action"] not in ("start", LOOK, AGAIN)]
    outcomes = []
    before = "playing"
    for step in steps:
        if step["status"] != "playing" and step["status"] != before:
            outcomes.append({"status": step["status"], "step": step["step"]})
        before = step["status"]
    spent = end.get("spent") or {}
    paid = first["kind"] == "model"
    failed = sum(line["type"] in ("crash", "hang") for line in mine)
    return {
        "id": player,
        "persona": first["persona"],
        "title": first["title"],
        "agent": first["agent"],
        "answered_by": list(dict.fromkeys(line["model"] for line in mine if line["type"] == "model")),
        "kind": first["kind"],
        "ended": end.get("reason") or "the record breaks off here",
        "problem": end.get("problem"),
        "outcomes": outcomes,
        "claims_a_win": review.get("ending") == "won" and all(o["status"] != "won" for o in outcomes),
        "actions": end.get("actions", max((s["step"] for s in steps), default=0)),
        "refused": sum(not s["ok"] for s in acted),
        "restarts": sum(s["action"] == AGAIN for s in steps) + failed,
        "places": len({s["place"] for s in steps}),
        "longest_quiet": _longest_quiet(steps),
        "seconds": round(mine[-1]["at"] - mine[0]["at"], 1),
        "input_tokens": spent.get("input_tokens", 0),
        "output_tokens": spent.get("output_tokens", 0),
        "cost": spent.get("cost") if paid else 0.0,
        "felt": _felt(mine),
        "feelings_missed": sum(line["type"] in ("feel_missed", "feel_wrong") for line in mine),
        "review": {k: v for k, v in review.items() if k not in ("type", "player", "at", "step")},
    }


def _longest_quiet(steps: list[JsonObject]) -> JsonObject:
    """The longest stretch in which the player saw only what it had seen before."""
    known: set[str] = set()
    best = {"actions": 0, "from": 0, "to": 0}
    began: int | None = None
    for step in steps:
        if step["place"] not in known or step["status"] != "playing":
            known.add(step["place"])
            began = None
            continue
        began = step["step"] if began is None else began
        length = step["step"] - began + 1
        if length > best["actions"]:
            best = {"actions": length, "from": began, "to": step["step"]}
    return best


def _moment(mine: list[JsonObject], player: str, number: int) -> JsonObject:
    """Where in a session something was, and the last picture up to then."""
    frame = None
    for step in _steps(mine):
        if step["step"] > number:
            break
        frame = step.get("frame") or frame
    return {"player": player, "step": number, "frame": frame}


def _finding(
    kind: str, basis: str, title: str, detail: str, moments: list[JsonObject], **more: Any
) -> JsonObject:
    players = list(dict.fromkeys(m["player"] for m in moments))
    return {"id": "", "kind": kind, "basis": basis, "title": title, "detail": detail, "players": players,
            "moments": moments, **more}  # fmt: skip


def _failures(by_player: dict[str, list[JsonObject]]) -> Iterator[JsonObject]:
    groups: dict[tuple[str, str, str], list[tuple[str, JsonObject]]] = {}
    for player, mine in by_player.items():
        for line in mine:
            if line["type"] in ("crash", "hang"):
                key = (line["type"], NUMBERS.sub("#", line["message"]), line["action"])
                groups.setdefault(key, []).append((player, line))
            elif line["type"] == "no_start":
                yield _finding(
                    "no_start", "measured", "The game did not start", line["message"],
                    [_moment(mine, player, 0)], log=line.get("log", ""),
                )  # fmt: skip
    for (kind, _, action), group in groups.items():
        player, line = group[0]
        # Any of them can be the one that was tried again.
        again = next(
            (
                c
                for who, crash in group
                for c in by_player[who]
                if c["type"] == "confirmed" and c["step"] == crash["step"]
            ),
            None,
        )
        what = "crashed" if kind == "crash" else "stopped answering"
        code = f" (exit code {line['exit_code']})" if line.get("exit_code") is not None else ""
        if "exit code" in line["message"]:
            code = ""
        moments = [_moment(by_player[who], who, each["step"]) for who, each in group]
        yield _finding(
            kind, "measured", f"The game {what} on `{action}`", f"{line['message']}{code}", moments,
            log=line.get("log", ""),
            steps=again["steps"] if again else line["steps"],
            again={k: again.get(k) for k in AGAIN_FIELDS} if again else None,
        )  # fmt: skip


def _problems(by_player: dict[str, list[JsonObject]]) -> Iterator[JsonObject]:
    """Errors that the engine or the game's own code reported."""
    groups: dict[str, list[tuple[str, JsonObject, str]]] = {}
    for player, mine in by_player.items():
        for step in _steps(mine):
            for problem in step["problems"]:
                groups.setdefault(NUMBERS.sub("#", problem), []).append((player, step, problem))
    for group in sorted(groups.values(), key=len, reverse=True):
        player, step, problem = group[0]
        firsts = {who: each["step"] for who, each, _ in reversed(group)}
        moments = [_moment(by_player[who], who, number) for who, number in firsts.items()]
        times = f"{len(group)} times, first" if len(group) > 1 else "Once,"
        after = "at the start" if step["action"] == "start" else f"after `{step['action']}`"
        yield _finding(
            "problem",
            "measured",
            _short_error(problem),
            f"{times} {after}.\n{problem}",
            moments,
            times=len(group),
        )


def _short_error(problem: str) -> str:
    """One line that names the error: `KeyError: 'plank 3' (crash.py, line 9)`.

    Python says the error last, after the lines that led to it. Others say it first.
    """
    lines = [line.strip() for line in problem.splitlines() if line.strip()]
    if not lines:
        return "an error without a text"
    places = PYTHON_LINE.findall(problem)
    if not places:
        return lines[0][:LONGEST_TITLE]
    # The last place in the maker's own files. What lies behind it is a library's, or ours.
    own = [
        p for p in places if not re.search(r"site-packages|[\\/]playtester[\\/]|[\\/]lib[\\/]python", p[0])
    ]
    file, line = (own or places)[-1]
    name = re.split(r"[\\/]", file)[-1]
    where = f" ({name}, line {line})"
    return lines[-1][: LONGEST_TITLE - len(where)] + where


def _idle_actions(by_player: dict[str, list[JsonObject]]) -> Iterator[JsonObject]:
    """Actions that were tried several times and never changed anything that can be seen."""
    tried: Counter[str] = Counter()
    worked: set[str] = set()
    moments: dict[str, dict[str, JsonObject]] = {}
    for player, mine in by_player.items():
        before = None
        for step in _steps(mine):
            action = step["action"]
            if action not in ("start", LOOK, AGAIN) and action not in GENERIC:
                tried[action] += 1
                moments.setdefault(action, {}).setdefault(player, _moment(mine, player, step["step"]))
                if step["place"] != before or step["events"]:
                    worked.add(action)
            before = step["place"]
        worked |= {line["action"] for line in mine if line["type"] in ("crash", "hang")}
    for action, times in tried.items():
        if times >= TRIED and action not in worked:
            text = f"It was tried {times} times, and nothing that a player can see changed."
            yield _finding(
                "no_effect", "measured", f"`{action}` never did anything", text, [*moments[action].values()]
            )


def _quiet(players: list[JsonObject]) -> Iterator[JsonObject]:
    for p in players:
        quiet = p["longest_quiet"]
        # Dice go in circles all the time. That says nothing about the game.
        if p["kind"] in HAVE_OPINIONS and quiet["actions"] >= QUIET:
            text = f"From action {quiet['from']} to {quiet['to']}, everything looked as it had looked before."
            moment = {"player": p["id"], "step": quiet["from"], "frame": None}
            title = f"{quiet['actions']} actions in a row brought nothing new"
            yield _finding("stuck", "measured", title, text, [moment])


def _opinions(by_player: dict[str, list[JsonObject]]) -> Iterator[JsonObject]:
    groups: list[list[tuple[str, JsonObject]]] = []
    for player, mine in by_player.items():
        for note in (line for line in mine if line["type"] == "note"):
            family = FAMILY.get(note["kind"], IDEA)
            for group in groups:
                if FAMILY.get(group[0][1]["kind"], IDEA) == family and same_topic(group[0][1], note):
                    group.append((player, note))
                    break
            else:
                groups.append([(player, note)])
    order = (BUG, TROUBLE, FUN, IDEA)
    groups.sort(
        key=lambda g: (order.index(FAMILY.get(g[0][1]["kind"], IDEA)), -len({w for w, _ in g}), g[0][1]["at"])
    )
    for group in groups:
        first = group[0][1]
        moments = [_moment(by_player[who], who, note["step"]) for who, note in group]
        quotes = [
            {
                "player": who,
                "step": note["step"],
                "kind": note["kind"],
                "about": note["about"],
                "text": note["text"],
            }
            for who, note in group
        ]
        title = first["about"][:1].upper() + first["about"][1:]
        kind = FAMILY.get(first["kind"], IDEA)
        yield _finding(kind, "said", title or kind, first["text"], moments, quotes=quotes)


def count(number: int, one: str, many: str = "") -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"


def _headline(data: JsonObject) -> str:
    """The result in one or two sentences, with the worst first."""
    players, findings = data["players"], data["findings"]
    kinds = Counter(f["kind"] for f in findings)
    names = {"no_start": ("failed start", "different failed starts"),
             "crash": ("crash", "different crashes"), "hang": ("hang", "different hangs")}  # fmt: skip
    parts = [count(kinds[kind], *name) for kind, name in names.items() if kinds[kind]]
    worst = f"{' and '.join(parts)} found. " if parts else "No crash. "
    if kinds["problem"]:
        worst += f"{count(kinds['problem'], 'error')} in the engine's log. "
    actions = sum(p["actions"] for p in players)
    if data["complete"] and players and not actions and not parts and all(p["problem"] for p in players):
        return f"There was no playtest: {players[0]['problem'].rstrip('.')}."
    winners = sum(any(o["status"] == "won" for o in p["outcomes"]) for p in players)
    if not _told_result(data):
        result = f"The game reported neither a win nor a loss in {count(actions, 'action')}."
        if len(players) == 1 and players[0]["review"].get("ending") == "gave_up":
            result += " The player gave up."
    elif len(players) == 1:
        result = f"The player {_result(players[0])}."
    elif data["mode"] == "single":
        result = f"{winners} of {len(players)} players won, with {count(actions, 'action')} in all."
    else:
        result = f"{_shared_result(data)}, with {count(actions, 'action')} in all."
    return worst + result + _claims(players)


def _told_result(data: JsonObject) -> bool:
    """Whether the game said even once that somebody has won or lost. One that is only watched never can."""
    return any(o["status"] in ("won", "lost") for p in data["players"] for o in p["outcomes"])


def _claims(players: list[JsonObject]) -> str:
    """What players say about their end, where the game itself said nothing of the kind."""
    said = ""
    for ending in ("won", "lost"):
        number = sum(
            1
            for p in players
            if p["review"].get("ending") == ending and all(o["status"] != ending for o in p["outcomes"])
        )
        if not number:
            continue
        if len(players) == 1:
            said += f" The player says that it {ending}."
        elif number == len(players):
            said += f" {'Both' if number == 2 else f'All {number}'} players say that they {ending}."
        elif number == 1:
            said += f" 1 of {len(players)} players says that it {ending}."
        else:
            said += f" {number} of {len(players)} players say that they {ending}."
    return said


def _shared_result(data: JsonObject) -> str:
    """How it went in one game with several players."""
    names = {s: [p["id"] for p in data["players"] if any(o["status"] == s for o in p["outcomes"])] for s in
             ("won", "lost", "over")}  # fmt: skip
    everybody = len(data["players"])
    if data["mode"] == "co-op":
        for status, words in (("won", "won together"), ("lost", "lost together"), ("over", "reached an end")):
            if len(names[status]) == everybody:
                return f"The {everybody} players {words}"
    if names["won"]:
        return f"{' and '.join(names['won'])} won at least once"
    return f"None of the {everybody} players won"


def _result(player: JsonObject) -> str:
    """How it went for one player, after "The player"."""
    actions = count(player["actions"], "action")
    won = [o["step"] for o in player["outcomes"] if o["status"] == "won"]
    lost = sum(o["status"] == "lost" for o in player["outcomes"])
    if won:
        return f"won after {count(won[0], 'action')}"
    if player["review"].get("ending") == "gave_up":
        return f"gave up after {actions}"
    if lost > 1:
        return f"lost {lost} times and never won, in {actions}"
    if lost:
        return f"lost after {actions}"
    return f"{'reached an end' if player['outcomes'] else 'did not finish'} after {actions}"
