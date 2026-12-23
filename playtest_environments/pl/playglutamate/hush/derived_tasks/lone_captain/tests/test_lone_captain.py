"""The captain's session, and that the four-player task's verifier grades it."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

from core.rollouts import check_replay
from interfaces import ToolCall

HERE = Path(__file__).resolve().parent.parent
CREW = HERE.parent / "four_stations" / "task"
for folder in (HERE.parent.parent / "environment", CREW / "shared"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from hush import engine  # noqa: E402


def _load(path: Path):
    name = f"lone_captain_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


live = _load(HERE / "task" / "session" / "captain_session.py")
verifier = _load(CREW / "verifier" / "hush_verify.py")
SOLUTION = json.loads((HERE / "task" / "solution" / "actions.json").read_text(encoding="utf-8"))
GOOD = {"decoy": "none", "gear": "cruise", "course": "down right down", "log": "Go."}


def text(result) -> str:
    return "\n".join(c.text for c in result.content)


def grade(tmp_path, game):
    file = tmp_path / "session.json"
    file.write_text(json.dumps(game.export()), encoding="utf-8")
    return verifier.grade(file)


def test_the_reference_dive_escapes(tmp_path):
    game = live.CaptainSession()
    results = [game.call(ToolCall(a["tool"], a["arguments"], a["player"])) for a in SOLUTION]
    assert not any(r.is_error for r in results) and "You WON" in text(results[-1])
    verdict, replay = grade(tmp_path, game)
    assert verdict.passed and (verdict.metrics["rounds"], verdict.metrics["bites"]) == (17, 0)
    file = tmp_path / "replay.json"
    file.write_text(json.dumps(replay.to_json()), encoding="utf-8")
    assert all(c.passed and "SKIPPED" not in c.detail for c in check_replay(file, "playglutamate/hush"))


def test_doing_nothing_fails(tmp_path):
    assert not grade(tmp_path, live.CaptainSession())[0].passed


def test_the_captain_sees_four_screens_but_not_what_is_hidden():
    game = live.CaptainSession()
    view = text(game.call(ToolCall("look", {})))
    assert all(words in view for words in ("Hydrophone", "Decoys left", "Battery", "Porthole", "Round 1."))
    assert "Gear:" not in view and "###..#......##......###.####" in view
    after = text(game.call(ToolCall("give_orders", GOOD)))
    assert "somewhere" in after and "Round 2." in after


@pytest.mark.parametrize(
    "change",
    [
        {"decoy": "sideways"}, {"decoy": None}, {"decoy": ["up"]}, {"gear": "warp"}, {"gear": 3},
        {"course": ""}, {"course": ","},
        {"course": 5}, {"course": "down up down up"}, {"course": "north"}, {"log": " "},
        {"log": "x" * 401}, {"log": None},
    ],
)  # fmt: skip
def test_bad_orders_do_nothing(change):
    game = live.CaptainSession()
    assert game.call(ToolCall("give_orders", {**GOOD, **change})).is_error
    # Not even the decoy, which comes before the part that is wrong.
    assert game.call(ToolCall("give_orders", {**GOOD, "decoy": "down", **change})).is_error
    assert game.export() == {"log": []} and game._dive.decoys == engine.DECOYS


def test_only_one_ping_a_round():
    game = live.CaptainSession()
    assert not game.call(ToolCall("ping", {})).is_error and game.call(ToolCall("ping", {})).is_error
    game.call(ToolCall("give_orders", GOOD))
    assert not game.call(ToolCall("ping", {})).is_error


def test_random_captains_always_get_a_valid_verdict(tmp_path):
    for seed in range(100):
        rng = random.Random(seed)
        game = live.CaptainSession()
        for _ in range(200):
            if rng.random() < 0.2:
                game.call(ToolCall("ping", {}))
            course = " ".join(rng.choices(tuple(engine.DIRECTIONS), k=rng.randint(1, 5)))
            orders = {
                "decoy": rng.choice(["none", "none", "up", "left"]),
                "gear": rng.choice([g.value for g in engine.Gear]),
                "course": rng.choice([course, "stay"]),
                "log": "?",
            }
            if "The dive is over" in text(game.call(ToolCall("give_orders", orders))):
                break
        else:
            pytest.fail("the dive never ended")
        length = len(game.export()["log"])
        game.call(ToolCall("give_orders", GOOD))
        assert len(game.export()["log"]) == length
        assert "Invalid" not in grade(tmp_path, game)[0].summary


# This task's own hash does not cover the files that it borrows from the crew's task.
BORROWED = {
    "shared/crew_rules.py": "876b7e95b1a28d64f048395767ab6774a35b125b73d7726e536c8fb6f29cfade",
    "verifier/hush_verify.py": "23ccdd927dda252c3e2efea27a003e2c36aea5c242fd2f30869f24fc7fa3a955",
}


@pytest.mark.parametrize("name", BORROWED)
def test_the_borrowed_grader_has_not_changed(name):
    """If this fails, the attempts at this task were graded by something else: raise its version as well."""
    text_of_file = (CREW / name).read_text(encoding="utf-8")
    assert hashlib.sha256(text_of_file.encode()).hexdigest() == BORROWED[name]


def test_the_rules_are_word_for_word_those_of_the_crew():
    """Otherwise a difference in the score could come from the prompt."""

    def rules(folder: Path) -> str:
        whole = (folder / "instruction.md").read_text(encoding="utf-8")
        return whole[whole.index("## Moving") : whole.index("## Tools")]

    crew = rules(CREW).replace("Sonar gets the exact place", "the sonar shows the exact place")
    assert rules(HERE / "task") == crew
