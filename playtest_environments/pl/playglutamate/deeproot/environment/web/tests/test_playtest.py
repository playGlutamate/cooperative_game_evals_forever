import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import playtest
import playtest_film

WEB = Path(playtest.__file__).parent


def play(orders, seed=7):
    session = playtest.PlaytestSession(seed)
    for name, args in orders:
        session.order(name, args)
    return session


def tree(session):
    """A trunk that a new player can walk to."""
    x, _, z = session.here
    logs = {playtest.ID["log"], playtest.ID["pale_log"]}
    cells = [(i % 64, i // 4096, i // 64 % 64) for i, b in enumerate(session.game.blocks) if b in logs]
    return list(min(cells, key=lambda c: (abs(c[0] - x) + abs(c[2] - z), c[1])))


@pytest.fixture
def walked():
    session = playtest.PlaytestSession(7)
    mark = tree(session)
    session.order("go", {"at": mark})
    session.order("dig", {"where": "mark", "at": mark, "blocks": 3})
    return session


def test_an_order_is_made_of_the_games_own_steps(walked):
    assert walked.game.milestones == ["wood"]
    assert walked.game.step_count == len(walked.taken) > 4
    again = playtest_film.play_again(7, walked.taken)
    assert again["frames"] == walked.recorder.film()["frames"]


def test_a_refused_order_says_why(walked):
    walked.order("craft", {"item": "stone_pick"})
    assert walked.told.startswith("Stone pick needs")


def test_digging_down_never_ends_in_a_deadly_fall():
    session = play([("dig", {"where": "down", "blocks": 8})] * 6)
    assert session.game.players[0].health == 20


def test_waiting_stops_at_dusk():
    session = play([("wait", {"steps": 200}), ("wait", {"steps": 200})])
    assert session.game.step_count == 360
    assert "Night falls" in session.told


@pytest.mark.parametrize("order", [("fly", {}), ("walk", {"way": "up"}), ("dig", {"where": "there"})])
def test_nonsense_is_an_error(order):
    with pytest.raises(ValueError, match=r"unknown order|no such"):
        play([order])


def test_a_run_becomes_a_film(walked, tmp_path):
    first, rest = walked.taken[:3], walked.taken[3:]

    def step(begun, actions, game=2):
        state = {"game": game, "seed": 7, "from": begun, "actions": actions}
        return json.dumps({"type": "step", "player": "1", "state": state})

    lines = [step(0, first), step(3, rest), step(3, rest), step(0, first, game=3)]
    (tmp_path / "transcript.jsonl").write_text("\n".join(lines), encoding="utf-8")
    assert playtest_film.read_run(tmp_path) == [(7, walked.taken), (7, first)]
    script = [
        sys.executable,
        str(WEB / "playtest_film.py"),
        str(tmp_path),
        "--film",
        str(tmp_path / "f.json"),
    ]
    said = subprocess.run(script, check=True, capture_output=True, text=True).stdout
    assert "playing: wood" in said
    film = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))
    assert film["schema"] == "deeproot-film/1"
    assert len(film["frames"]) == len(walked.taken) + 1


def test_the_settings_start_this_file():
    settings = tomllib.loads((WEB.parent / "playtester.toml").read_text(encoding="utf-8"))
    assert settings["game"]["command"] == "python web/playtest.py"
    assert set(settings["goals"]) == {"short", "long"}
