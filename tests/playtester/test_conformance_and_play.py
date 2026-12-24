"""`playtester conformance` finds every mistake of an adapter, and `playtester play` needs no model."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from playtester import Action
from playtester.conformance import Mark, examine
from playtester.controls import STANDARD_ACTIONS
from playtester.examples.lantern import Lantern
from playtester.messages import argument_fault
from playtester.play import Misread, read_line
from playtester.settings import read_settings

REPO = Path(__file__).parents[2]

# A correct game, written without our adapter. Each test breaks one thing in it with a line of code.
GAME = """
import json, os, socket, sys, time
host, port = os.environ["PLAYTESTER_ADDRESS"].split(":")
link = socket.create_connection((host, int(port)))
lines = link.makefile("rb")
def say(message): link.sendall(json.dumps(message).encode() + b"\\n")
STEP = {"name": "step", "description": "Walk", "arguments": {"type": "object",
        "properties": {"to": {"type": "string", "enum": ["left", "right"]}}, "required": ["to"]}}
WAIT = {"name": "wait", "description": "Wait", "arguments": {"type": "object",
        "properties": {"seconds": {"type": "number"}}, "required": ["seconds"]}}
hello = {"op": "hello", "protocol": "playtester/1", "token": os.environ["PLAYTESTER_TOKEN"], "game": "Tiny",
         "about": "Walk.", "actions": [STEP, WAIT], "can": ["reset", "seed", "state"]}
steps, clock, status, closing = 0, 0.0, "playing", True
def see(**more): return {"ok": True, "status": status, "text": f"{steps} steps", "time": clock, **more}
def no(why): return {"ok": False, "error": why}
def reset(request):
    global steps, clock
    steps, clock = 0, 0.0
    return see()
def act(request):
    global steps, clock
    given = request.get("arguments", {})
    if request["name"] == "wait" and "seconds" in given:
        clock += given["seconds"]; return see()
    if request["name"] == "step" and given.get("to") in ("left", "right"):
        steps += 1; return see()
    return no("You cannot do that.")
def observe(request): return see()
def quit(request): return {"ok": True}
def answer(request):
    work = {"reset": reset, "act": act, "observe": observe, "quit": quit}.get(request["op"])
    return work(request) if work else no("Unknown op.")
#BREAK
say(hello)
for line in lines:
    request = json.loads(line)
    say({"id": request["id"], **answer(request)})
    if request["op"] == "quit" and closing: break
while not closing: time.sleep(1)
"""


def examined(folder: Path, change: str = ""):
    (folder / "game.py").write_text(GAME.replace("#BREAK", change), encoding="utf-8")
    text = '[game]\ncommand = "python game.py"\nanswer_seconds = 1'
    return list(examine(read_settings(text, folder / "playtester.toml")))


OWN_LINES = """
import itertools
count = itertools.count()
def see(**more):
    text = f"{steps} steps\\n[tester] The picture moves by itself. {next(count)}"
    state = {"playtester": {"frames_per_second": next(count)}, "steps": steps}
    return {"ok": True, "status": status, "text": text, "state": state, "time": clock + next(count) % 5 / 100}
"""


def test_a_game_is_not_blamed_for_what_we_wrote_ourselves(tmp_path) -> None:
    same = next(one for one in examined(tmp_path, OWN_LINES) if one.rule.startswith("The same game"))
    assert same.mark is Mark.OK, same.found


def test_a_game_is_still_told_what_it_says_differently_itself(tmp_path) -> None:
    changed = OWN_LINES.replace("{steps} steps", "{next(count)} steps")
    same = next(one for one in examined(tmp_path, changed) if one.rule.startswith("The same game"))
    assert same.mark is Mark.WRONG and "`text` changed" in same.found


def test_a_correct_game_has_nothing_to_mend(tmp_path) -> None:
    findings = examined(tmp_path)
    assert [finding for finding in findings if finding.mark is Mark.WRONG] == []
    assert len([finding for finding in findings if finding.mark is Mark.OK]) == 11
    assert [finding.found for finding in findings if finding.mark is Mark.NOTE] == ["the game offers none"]


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ("hello['protocol'] = 'playtester/9'", '"protocol" must be "playtester/1"'),
        ("STEP['name'] = 'step left'", "must have 1 to 64 letters"),
        ("del STEP['arguments']['properties']", 'step requires "to", but does not describe it'),
        ("def reset(request): return see()", "after a second reset with the same seed, `text` changed"),
        ("def reset(request): return {'ok': True}", '"status" must be one of'),
        ("status = 'won'", '"status" is "won" at the beginning'),
        ("def see(**more): return {'ok': True, 'status': status}", "neither `text` nor a `screenshot`"),
        ("def observe(request): return see(text=str(time.time()))", "within 1 second without any action"),
        ("hello['can'].append('screenshot')", "but the answer has none"),
        (
            "def observe(request): return see(screenshot='AAAA')\nhello['can'].append('screenshot')",
            "nobody asked",
        ),
        ("def no(why): return see()", "an unknown op was accepted"),
        ("def no(why): return {'ok': False}", "an unknown op: an answer with"),
        (
            "def no(why):\n    global steps\n    steps += 1\n    return {'ok': False, 'error': 'x'}",
            "was refused, but",
        ),
        ("lines = iter(lambda: lines_.readline(65536), b'')\nlines_ = link.makefile('rb')", "exit code 1"),
        ("def act(request): sys.exit('no such level')", "no such level"),
        ("def act(request): time.sleep(3)", "no answer to `step` within 1 seconds"),
        ("def act(request, right=act): return {**right(request), 'time': 0}", "moved `time` by 0.00"),
        ("def answer(request, right=answer): return {**right(request), 'id': 0}", '"id": 0'),
    ],
)
def test_each_mistake_is_found(tmp_path, change: str, found: str) -> None:
    findings = [finding for finding in examined(tmp_path, change) if finding.mark is Mark.WRONG]
    assert any(found in finding.found for finding in findings), findings
    assert all(finding.fix for finding in findings)


def test_a_game_that_stays_is_found(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("playtester.conformance.EXIT_SECONDS", 0.5)
    found = [one.found for one in examined(tmp_path, "closing = False") if one.mark is Mark.WRONG]
    assert found == [
        "it still runs 0.5 seconds later",
        "it still runs 0.5 seconds after the connection closed",
    ]


def test_an_object_is_examined_too() -> None:
    settings = read_settings(
        '[game]\npython = "playtester.examples.lantern:Lantern"', REPO / "playtester.toml"
    )
    marks = {finding.mark for finding in examine(settings)}
    assert marks == {Mark.OK}


def actions(*names: str) -> list[Action]:
    return [Action(name, "", STANDARD_ACTIONS[name]["arguments"]) for name in names]


@pytest.mark.parametrize(
    ("line", "arguments"),
    [
        ("click 320 200", {"x": 320.0, "y": 200.0}),
        ("click 1 2 button=right double=yes", {"x": 1.0, "y": 2.0, "button": "right", "double": True}),
        ("press space+right 0.5", {"keys": ["space", "right"], "seconds": 0.5}),
        ("press +", {"keys": ["+"]}),
        ("gamepad left=0,-1", {"left": [0.0, -1.0]}),
        ("type_text hello there", {"text": "hello there"}),
        ('type_text "hi"', {"text": "hi"}),
        ('press {"keys": ["a"]}', {"keys": ["a"]}),
        ("fly", {}),
    ],
)
def test_what_a_person_types(line: str, arguments: dict) -> None:
    known = actions("click", "press", "gamepad", "type_text")
    assert read_line(line, known) == (line.split()[0], arguments)
    schema = {action.name: action.arguments for action in known}.get(line.split()[0], {})
    assert argument_fault(schema, arguments) is None


@pytest.mark.parametrize("line", ["click a b", "wait 1 2", 'click "1', "click {x"])
def test_what_a_person_types_wrong(line: str) -> None:
    with pytest.raises(Misread):
        read_line(line, actions("click", "wait"))


def command(folder: Path, *words: str, typed: str = "") -> subprocess.CompletedProcess:
    (folder / "playtester.toml").write_text('[game]\npython = "playtester.examples.lantern:Lantern"\n')
    env = {**os.environ, "PYTHONPATH": str(REPO)}
    return subprocess.run(
        [sys.executable, "-m", "playtester", *words],
        cwd=folder,
        env=env,
        input=typed,
        capture_output=True,
        text=True,
    )


def way_out(seed: int) -> list[str]:
    """The shortest way through the cave, from a search that knows the map."""
    from playtester.examples.lantern import SIZE, STEPS

    game, moves = Lantern(), []
    game.reset(seed)
    here = game.me
    for goal in (game.key, game.door):
        ways, edge = {here: []}, [here]
        while edge:
            place = edge.pop(0)
            for name, (dx, dy) in STEPS.items():
                there = (place[0] + dx, place[1] + dy)
                if there not in ways and there not in game.walls and min(there) >= 0 and max(there) < SIZE:
                    ways[there] = [*ways[place], name]
                    edge.append(there)
        moves += ways[goal]
        here = goal
    return moves


@pytest.mark.parametrize("seed", range(5))
def test_a_script_wins(tmp_path, seed: int) -> None:
    moves = [f"move {step}" for step in way_out(seed)]
    done = command(tmp_path, "play", "--seed", str(seed), "--json", "--pictures", "shots", *moves)
    assert done.returncode == 0, done.stderr
    answers = [json.loads(line) for line in done.stdout.splitlines()]
    assert (answers[-1]["status"], len(answers)) == ("won", len(moves) + 1)
    assert "state" not in answers[-1]
    assert len(list((tmp_path / "shots").glob("*.png"))) == len(answers)


def test_lines_from_another_program_and_a_wrong_one(tmp_path) -> None:
    done = command(tmp_path, "play", typed="# a comment\nlisten\nreset 7\nquit\nmove up\n")
    assert done.returncode == 0 and "Oil: 27" in done.stdout and done.stdout.count("Oil") == 3
    done = command(tmp_path, "play", "fly")
    assert done.returncode == 2 and "There is no action `fly`. The actions are: move, listen." in done.stderr


def test_the_command_line_of_conformance(tmp_path) -> None:
    done = command(tmp_path, "conformance", "--", "python3", "-m", "playtester.examples.lantern")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "This game speaks playtester/1." in done.stdout
    done = command(tmp_path, "conformance", "--", "python3", "-c", "print('hi')")
    assert done.returncode == 2 and "before it connected" in done.stderr
