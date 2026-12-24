"""`playtester conformance`: tries on a game all that the protocol asks of an adapter, and says what is wrong.

It is for whoever writes an adapter, for any engine. It needs no model. Each finding says what the game did
and how to mend it. Nothing here knows an engine.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import dataclasses
import io
import json
import time
from collections.abc import Callable, Generator, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any

from playtester import messages
from playtester.controls import STANDARD_ACTIONS
from playtester.errors import PlaytesterError
from playtester.game import Action, GameError
from playtester.games import start_of
from playtester.session import Running, Start
from playtester.settings import GameSettings, Settings, load_settings
from playtester.wire import BadMessage, ConnectionLost, NoAnswer

if TYPE_CHECKING:
    from playtester.commands import Commands

LARGEST_SIDE = 1280
LONG_TEXT = "ä" * 100_000
SEED = 7
EXIT_SECONDS = 12.0
STILL_SECONDS = 1.0


class Mark(StrEnum):
    OK = "ok"
    WRONG = "WRONG"
    NOTE = "note"


@dataclass(frozen=True)
class Finding:
    mark: Mark
    rule: str
    """What the protocol asks for."""
    found: str = ""
    fix: str = ""


def ok(rule: str, found: str = "") -> Finding:
    return Finding(Mark.OK, rule, found)


def wrong(rule: str, found: str, fix: str) -> Finding:
    return Finding(Mark.WRONG, rule, found, fix)


def note(rule: str, found: str, fix: str = "") -> Finding:
    return Finding(Mark.NOTE, rule, found, fix)


class _Broken(Exception):
    """The game cannot answer any more, and the finding that says so."""

    def __init__(self, found: str, fix: str) -> None:
        super().__init__(found)
        self.found, self.fix = found, fix


Answer = dict[str, Any]
Findings = Generator[Finding, None, None]


class _Probe:
    """Asks a game directly, without the checks that keep a player's mistakes away from it."""

    def __init__(self, start: Start, seconds: float) -> None:
        self._start = start
        self.seconds = seconds
        self._running: Running | None = None
        self._id = 0
        self.known: dict[str, Action] = {}

    @property
    def running(self) -> Running:
        if self._running is None:
            self._running = self._start()
        return self._running

    @property
    def hello(self) -> Mapping[str, Any]:
        return self.running.link.hello

    @property
    def can(self) -> list[str]:
        return self.hello.get("can") or []

    @property
    def names(self) -> list[str]:
        """The actions of the hello."""
        return [action["name"] for action in self.hello["actions"]]

    def ask(self, op: str, **fields: Any) -> Answer:
        self._id += 1
        players = self.hello.get("players")
        if players and op in ("act", "observe"):
            fields.setdefault("player", players[0])
        what = f"`{fields.get('name', op)}`"
        link = self.running.link
        try:
            return link.ask({"id": self._id, "op": op, **fields}, self.seconds)
        except NoAnswer:
            found = f"no answer to {what} within {self.seconds:g} seconds"
            fix = "Answer every request, even to refuse it. End each answer with a newline and flush it."
        except ConnectionLost as lost:
            found = str(lost) or f"the game closed the connection after {what}"
            fix = "Answer first, and keep the connection until `quit`."
        except BadMessage as error:
            found = str(error)
            fix = "Send one JSON object for each request, with the same `id`."
        raise self._broken(found, fix)

    def act(self, name: str) -> Answer:
        """The action with the simplest arguments that it takes."""
        return self.ask("act", name=name, arguments=sample(self.known[name].arguments))

    def _broken(self, found: str, fix: str) -> _Broken:
        box = self.running.box
        if box is not None:
            code = box.wait(1)
            if code is not None:
                found += f"; the game ended with exit code {code}"
            if log := box.log(8).strip():
                found += "\n" + log
        self.stop()
        return _Broken(found, fix)

    def begin(self) -> Answer:
        """The game at its beginning."""
        if "reset" in self.can:
            return self.ask("reset", **({"seed": SEED} if "seed" in self.can else {}))
        self.stop()
        return self.ask("observe")

    def look(self) -> Answer:
        return self.ask("observe", **({"screenshot": True} if "screenshot" in self.can else {}))

    def faults(self, answer: Answer) -> list[str]:
        faults = messages.answer_faults(answer, self.known)
        if not faults:
            new = [action for action in answer.get("actions") or [] if isinstance(action, dict)]
            self.known |= {action["name"]: messages.read_action(action) for action in new}
        return faults

    def stop(self) -> None:
        running, self._running = self._running, None
        if running is not None:
            running.link.close()
            if running.box is not None:
                running.box.close()


def examine(settings: Settings) -> Findings:
    """Every finding, as soon as it is known. The game is started two or three times."""
    probe = _Probe(start_of(settings), settings.game.answer_seconds)
    try:
        began = time.monotonic()
        hello = probe.hello
        yield ok("The game connects and says hello", f"after {time.monotonic() - began:.1f} seconds")
        rule = "The hello is complete"
        if faults := messages.hello_faults(hello):
            yield from (wrong(rule, fault, "Section 2 of PROTOCOL.md shows a hello.") for fault in faults)
            return
        yield ok(rule, f"{hello['game']}, with {', '.join(probe.names)}")
        probe.known = {action.name: action for action in messages.read_hello(hello).actions}
        yield from _advice(hello)
        for rule, check in _CHECKS:
            try:
                yield from check(probe, rule)
            except _Broken as broken:
                yield wrong(rule, broken.found, broken.fix)
        if probe.running.box is not None:
            yield from _ends(probe)
    finally:
        probe.stop()


def _advice(hello: Mapping[str, Any]) -> Findings:
    if not (hello.get("about") or "").strip():
        yield note("A player is told the goal", "`about` is empty", "Say it in a sentence or two.")
    silent = [action["name"] for action in hello["actions"] if not (action.get("description") or "").strip()]
    if silent:
        fix = "An agent sees only the name and the description."
        yield note("Every action says what it does", f"no description: {', '.join(silent)}", fix)
    for action in hello["actions"]:
        standard = STANDARD_ACTIONS.get(action["name"])
        if standard is None:
            continue
        given = (action.get("arguments") or {}).get("properties", {})
        strange = sorted(set(given) - set(standard["arguments"]["properties"]))
        missing = sorted(set(standard["arguments"].get("required", [])) - set(given))
        if strange or missing:
            found = f"it differs in {', '.join(strange + missing)}"
            fix = "Section 5 of PROTOCOL.md lists the arguments. Something else needs another name."
            yield note(f"`{action['name']}` is the same in every engine", found, fix)


_OBSERVATION = "Section 3 of PROTOCOL.md shows an observation."


def _starts(probe: _Probe, rule: str) -> Findings:
    answer = probe.begin()
    faults = probe.faults(answer)
    if not answer.get("ok") and not faults:
        faults = [f"it was refused: {answer['error']}"]
    if faults:
        yield from (wrong(rule, fault, _OBSERVATION) for fault in faults)
    elif answer["status"] != "playing":
        found = f'"status" is "{answer["status"]}" at the beginning'
        yield wrong(rule, found, "A new game is `playing`.")
    elif not (answer.get("text") or "").strip() and "screenshot" not in probe.can:
        found = "a player learns nothing: there is neither `text` nor a `screenshot`"
        yield wrong(rule, found, "Send one of them. Both is best.")
    else:
        yield ok(rule)


_PICTURE_CHANGED = "the picture changed"


def _own(answer: Answer) -> Answer:
    """What the game itself says. The screen driver adds lines that start with [tester], and numbers of its
    own in `state`: how fast a machine draws, for example, is not the game's fault."""
    said = dict(answer)
    if isinstance(said.get("text"), str):
        said["text"] = "\n".join(one for one in said["text"].splitlines() if not one.startswith("[tester]"))
    if isinstance(said.get("state"), dict):
        said["state"] = {name: value for name, value in said["state"].items() if name != "playtester"}
    return said


def _difference(before: Answer, after: Answer, *, slack: float = 0) -> str:
    before, after = _own(before), _own(after)
    for name in ("status", "text", "state", "time"):
        old, new = before.get(name), after.get(name)
        if name == "time" and messages.is_number(old) and messages.is_number(new) and abs(old - new) <= slack:
            continue
        if old != new:
            return f"`{name}` changed from {_short(old)} to {_short(new)}"
    return _PICTURE_CHANGED if before.get("screenshot") != after.get("screenshot") else ""


def _short(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) < 90 else text[:87] + "..."


def _stands_still(probe: _Probe, rule: str) -> Findings:
    probe.begin()
    before = probe.look()
    time.sleep(STILL_SECONDS)
    after = probe.look()
    changed = _difference(before, after)
    if faults := probe.faults(before) or probe.faults(after):
        yield wrong(rule, faults[0], _OBSERVATION)
    elif not changed:
        yield ok(rule)
    elif probe.hello.get("real_time"):
        yield note(rule, f"{changed}, as `real_time` in the hello says")
    elif changed == _PICTURE_CHANGED:
        yield note(rule, changed, "Stop animations too, if you can. Some run on a clock of their own.")
    else:
        found = f"{changed} within {STILL_SECONDS:g} second without any action"
        fix = 'Pause the game after each answer. If it cannot stop, say "real_time": true in the hello.'
        yield wrong(rule, found, fix)


def _pictures(probe: _Probe, rule: str) -> Findings:
    if "screenshot" not in probe.can:
        yield note(
            rule, "the game offers none", "Text is enough to play, but a picture shows what a player sees."
        )
        return
    if probe.ask("observe").get("screenshot") is not None:
        fix = 'Send a picture only if the request holds "screenshot": true. Each one costs time.'
        yield wrong(rule, "there was one that nobody asked for", fix)
        return
    answer = probe.look()
    if faults := probe.faults(answer):
        yield wrong(rule, faults[0], _OBSERVATION)
    elif answer.get("screenshot") is None:
        fix = "Leave `screenshot` out of `can` when the game runs without a display."
        yield wrong(rule, "`can` has `screenshot`, but the answer has none", fix)
    else:
        yield _judge_picture(rule, base64.b64decode(answer["screenshot"]))


def _judge_picture(rule: str, data: bytes) -> Finding:
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as picture:
            width, height = picture.size
            shades = picture.convert("L").getextrema()
    except OSError:
        return wrong(rule, "the picture is damaged", "Encode the whole picture before you send it.")
    size = f"{width} x {height}"
    if max(width, height) > LARGEST_SIDE:
        fix = f"Shrink it to {LARGEST_SIDE} on its longest side, and scale the x and y of a click back."
        return wrong(rule, f"it has {size} pixels", fix)
    if shades[0] == shades[1]:
        fix = "Take it after the frame is drawn. WebGL in a browser needs preserveDrawingBuffer."
        return note(rule, f"it has only one colour ({size})", fix)
    return ok(rule, f"{size}, {max(1, len(data) // 1024)} KB")


def _mistakes(probe: _Probe) -> Iterator[tuple[str, str, dict[str, Any]]]:
    yield "an unknown op", "playtester_test", {}
    yield "an unknown action", "act", {"name": "playtester_test", "arguments": {}}
    now = [probe.known[name] for name in probe.names]
    for action in now:
        if action.arguments.get("required"):
            yield f"`{action.name}` without its arguments", "act", {"name": action.name, "arguments": {}}
            break
    for action in now:
        for name, schema in action.arguments.get("properties", {}).items():
            if schema.get("enum"):
                arguments = {**sample(action.arguments), name: "playtester_test"}
                words = f"`{action.name}` with a wrong `{name}`"
                yield words, "act", {"name": action.name, "arguments": arguments}
                return


def _refusals(probe: _Probe, rule: str) -> Findings:
    probe.begin()
    fine = []
    for words, op, fields in _mistakes(probe):
        before = probe.ask("observe")
        answer = probe.ask(op, **fields)
        if answer.get("ok") is not False:
            fix = 'Answer {"ok": false, "error": "<why>"} and do nothing.'
            yield wrong(rule, f"{words} was accepted", fix)
        elif faults := probe.faults(answer):
            yield wrong(rule, f"{words}: {faults[0]}", "Say why in a sentence for the player.")
        elif not probe.hello.get("real_time") and (changed := _difference(before, probe.ask("observe"))):
            found = f"{words} was refused, but {changed}"
            yield wrong(rule, found, "Check the whole request before you begin to do it.")
        else:
            fine.append(words)
    if fine:
        yield ok(rule, ", ".join(fine))


def _long_message(probe: _Probe, rule: str) -> Findings:
    answer = probe.ask("observe", playtester_test={"any": ["thing"]}, playtester_note=LONG_TEXT)
    if answer.get("ok") is True:
        yield ok(rule)
        return
    size = len(LONG_TEXT.encode()) // 1000
    found = f"a request with two unknown fields and {size} KB was refused: {answer.get('error')}"
    yield wrong(rule, found, "Ignore what you do not know. Read until the newline, however long the line is.")


def sample(schema: Mapping[str, Any]) -> Any:
    """The simplest value that fits a schema: only what is required, so that defaults are tried too."""
    if "default" in schema:
        return schema["default"]
    if schema.get("enum"):
        return schema["enum"][0]
    match schema.get("type"):
        case "object":
            properties = schema.get("properties", {})
            return {name: sample(properties[name]) for name in schema.get("required", ())}
        case "array":
            return [sample(schema.get("items", {}))] * max(1, int(schema.get("minItems", 1)))
        case "number" | "integer":
            return max(schema.get("minimum", 0), min(1, schema.get("maximum", 1)))
        case "boolean":
            return False
        case _:
            return "a"


def _all_actions(probe: _Probe, rule: str) -> Findings:
    fine, refused, slow = True, [], []
    answer = probe.begin()
    for name in probe.names:
        if answer.get("status", "playing") != "playing":
            probe.begin()
        began = time.monotonic()
        try:
            answer = probe.act(name)
        except _Broken as broken:
            fine = False
            yield wrong(rule, f"{name}: {broken.found}", broken.fix)
            answer = probe.begin()
            continue
        if time.monotonic() - began > probe.seconds / 2:
            slow.append(name)
        if faults := probe.faults(answer):
            fine = False
            yield wrong(rule, f"{name}: {faults[0]}", _OBSERVATION)
        elif not answer["ok"]:
            refused.append(f"{name} ({answer['error']})")
        elif answer.get("problems"):
            found = f"{name} caused an error in the game: {answer['problems'][0]}"
            yield note(rule, found, "The adapter reports it as it should. The error is the game's own.")
    if fine:
        yield ok(rule, f"refused at the start: {', '.join(refused)}" if refused else "")
    if slow:
        found = f"{', '.join(slow)} took more than half of the {probe.seconds:g} seconds"
        yield note(rule, found, "Raise answer_seconds under [game], or do less in one action.")


def _time(probe: _Probe, rule: str) -> Findings:
    if "wait" not in probe.names or "seconds" not in probe.known["wait"].arguments.get("properties", {}):
        return
    before = probe.begin().get("time")
    after = probe.ask("act", name="wait", arguments={"seconds": 1}).get("time")
    if not messages.is_number(before) or not messages.is_number(after):
        yield note(rule, "`time` is missing", "Send the seconds of game time since the last reset.")
    elif before > 1:
        yield wrong(rule, f"`time` is {before:g} right after a reset", "Count from the last reset.")
    elif not 0.8 <= after - before <= 1.3:
        found = f"`wait` with 1 second moved `time` by {after - before:.2f}"
        yield wrong(rule, found, "`seconds` means game time, however fast the game is drawn.")
    else:
        yield ok(rule)


_JITTER = 0.1  # seconds. A program that cannot be stepped is stopped a little sooner or later each time


def _same_again(probe: _Probe, rule: str) -> Findings:
    """Plays the same few actions twice from the beginning."""

    def play() -> list[Answer]:
        answers = [probe.begin()]
        for name in probe.names[:4]:
            if answers[-1].get("status", "playing") != "playing":
                break
            answers.append(probe.act(name))
        return answers

    first, second = play(), play()
    changes = [_difference(*pair, slack=_JITTER) for pair in zip(first, second, strict=False)]
    if changes[0] and "seed" in probe.can:
        fix = "Reset everything, also what outlives a level, and use the seed for every random number."
        yield wrong(rule, f"after a second reset with the same seed, {changes[0]}", fix)
    elif changes[0]:
        fix = "If that is chance, take a `seed`. If not, something of the last game is left."
        yield note(rule, f"after a second reset, {changes[0]}", fix)
    elif any(changes):
        found = f"the same actions led to something else: {next(filter(None, changes))}"
        yield note(rule, found, "Fixed time steps and one seed make a crash much easier to find again.")
    else:
        yield ok(rule)


_CHECKS: tuple[tuple[str, Callable[[_Probe, str], Findings]], ...] = (
    ("A new game begins", _starts),
    ("The game stands still between requests", _stands_still),
    ("A picture comes when it is asked for", _pictures),
    ("What cannot be done is refused, and changes nothing", _refusals),
    ("Unknown fields and long messages are fine", _long_message),
    ("Every action gets a proper answer", _all_actions),
    ("`time` and `seconds` are game time", _time),
    ("The same game can be played again", _same_again),
)


def _ends(probe: _Probe) -> Findings:
    rule = "The game quits when it is asked to"
    box = probe.running.box
    assert box is not None
    try:
        answer = probe.ask("quit")
    except _Broken as broken:
        yield wrong(rule, broken.found, "Send the answer to `quit` before you end.")
    else:
        if answer.get("ok") is not True:
            yield wrong(rule, f"the answer was {_short(answer)}", 'Answer {"ok": true}.')
        elif box.wait(EXIT_SECONDS) is None:
            found = f"it still runs {EXIT_SECONDS:g} seconds later"
            yield wrong(rule, found, "End the whole program after the answer.")
        else:
            yield ok(rule)
    probe.stop()
    rule = "The game quits when the tester is gone"
    running = probe.running
    assert running.box is not None
    running.link.close()
    if running.box.wait(EXIT_SECONDS) is None:
        found = f"it still runs {EXIT_SECONDS:g} seconds after the connection closed"
        yield wrong(rule, found, "End the program when the connection closes, or it stays forever.")
    else:
        yield ok(rule)


def show(finding: Finding) -> str:
    first, *more = finding.found.splitlines() or [""]
    lines = [f"{finding.mark:<6}{finding.rule}" + (f": {first}" if first else "")]
    lines += [f"        | {line}" for line in more]
    if finding.fix and finding.mark is not Mark.OK:
        lines.append(f"        fix: {finding.fix}")
    return "\n".join(lines)


def _settings(args: argparse.Namespace) -> Settings:
    command = args.program[1:] if args.program[:1] == ["--"] else args.program
    if command:
        return Settings(root=Path.cwd(), game=GameSettings(command=tuple(command), way="adapter"))
    return load_settings(args.settings)


def conformance(args: argparse.Namespace) -> int:
    settings = _settings(args)
    if args.answer_seconds is not None:
        game = dataclasses.replace(settings.game, answer_seconds=args.answer_seconds)
        settings = dataclasses.replace(settings, game=game)
    counts = dict.fromkeys(Mark, 0)
    try:
        with contextlib.closing(examine(settings)) as findings:
            for finding in findings:
                counts[finding.mark] += 1
                print(show(finding), flush=True)
    except GameError as error:
        log = f"\n{error.log}" if error.log else ""
        raise PlaytesterError(error.message + log, error.fix) from error
    print()
    if counts[Mark.WRONG]:
        print(f"{counts[Mark.WRONG]} to mend, {counts[Mark.NOTE]} to think about.")
        return 1
    notes = f" {counts[Mark.NOTE]} to think about." if counts[Mark.NOTE] else ""
    print(f"This game speaks {messages.PROTOCOL}.{notes}")
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "conformance",
        help="test whether a game speaks the protocol",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example without a playtester.toml: playtester conformance -- ./build/MyGame --windowed",
    )
    parser.add_argument("--settings", metavar="FILE", help="another playtester.toml than the one here")
    parser.add_argument("--answer-seconds", type=float, metavar="N", help="how long an answer may take")
    parser.add_argument("program", nargs=argparse.REMAINDER, help="the game's command, after --")
    parser.set_defaults(run=conformance)
