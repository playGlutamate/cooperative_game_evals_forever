"""playtester.toml: small, with good defaults, and errors that name the line and the fix."""

from pathlib import Path

import pytest

from playtester.controls import KEYS, STANDARD_ACTIONS, key_name, tidy_arguments
from playtester.messages import action_faults
from playtester.settings import SettingsError, load_settings, read_settings


def read(text: str):
    return read_settings(text, Path.cwd() / "playtester.toml")


def test_one_line_is_enough() -> None:
    settings = read('[game]\ncommand = "godot --path ."')
    assert (settings.game.how, settings.game.start_seconds, settings.container.use) == (
        "adapter",
        120,
        "none",
    )
    assert read('[game]\nurl = "https://example.com"').game.how == "screen"
    assert read('[game]\nurl = "http://localhost:1"\ncommand = "npm start"').game.how == "adapter"
    assert read('[game]\npython = "my.game:Game"').game.how == "python"


@pytest.mark.parametrize(
    ("text", "message", "fix"),
    [
        ('[game]\ncomand = "x"', "line 2: [game] has no setting `comand`", "Did you mean `command`?"),
        ('[gmae]\ncommand = "x"', "line 1: playtester.toml has no section `gmae`", "Did you mean `game`?"),
        (
            '[game]\ncommand = "x"\n\nmodel = "y"',
            "line 4: [game] has no setting `model`",
            "belongs under [agent]",
        ),
        (
            '[game]\ncommand = "x"\nseed = "7"',
            "line 3: `seed` must be a whole number, but is '7'",
            "Write seed = 60",
        ),
        ('[game]\ncommand = "x"\nway = "vr"', 'must be "adapter" or "screen" or "python"', 'way = "adapter"'),
        ('[game]\nname = "x"', "line 1: [game] does not say how to start the game", "command ="),
        (
            '[game]\ncommand = "x"\npython = "a:b"',
            "line 2: [game] has both `python` and `command`",
            "Keep one",
        ),
        ('[game]\npython = "game.py"', "line 2: `python` must be a module and a name", "my_game:MyGame"),
        ('[game]\ncommand = "x"\nfolder = "nowhere"', "line 3: there is no folder", "start at this file"),
        (
            '[game]\ncommand = "x"\n[agent]\nmax_actions = 0',
            "line 4: `max_actions` must be more than 0",
            "= 4",
        ),
        (
            '[game]\ncommand = "x"\n[screen]\nsize = "big"',
            "line 4: `size` must be width x height",
            "1280x720",
        ),
        ('[game]\ncommand = "build\\Game.exe"', "not valid TOML", "backslash"),
        ("[game]\ncommand = godot", "not valid TOML", "in quotes"),
        ("game = 3", "`game` must be a section", "[game]"),
        ('[game]\ncommand = "x"\nway = "python"', "does not fit the other settings", "Leave `way` out"),
    ],
)
def test_a_mistake_names_the_line_and_the_fix(text: str, message: str, fix: str) -> None:
    with pytest.raises(SettingsError) as error:
        read(text)
    assert message in error.value.message
    assert fix in error.value.fix


def test_the_file_is_found_from_a_folder_below(tmp_path, monkeypatch) -> None:
    (tmp_path / "playtester.toml").write_text('\ufeff[game]\ncommand = "x"\n', encoding="utf-8")
    (tmp_path / "src").mkdir()
    monkeypatch.chdir(tmp_path / "src")
    assert load_settings().root == tmp_path.resolve()
    with pytest.raises(SettingsError, match="no file"):
        load_settings(tmp_path / "other")


@pytest.mark.parametrize(
    ("written", "meant"),
    [
        *[("ArrowUp", "up"), ("Space", "space"), (" ", "space"), ("Control", "ctrl"), ("LeftShift", "shift")],
        *[
            ("shift_right", "right_shift"),
            ("KeyW", "w"),
            ("Digit1", "1"),
            ("PageUp", "page_up"),
            ("Esc", "escape"),
        ],
        *[("W", "w"), ("-", "-"), ("F1", "f1"), ("Page-Down", "page_down"), ("up_arrow", "up")],
    ],
)
def test_other_spellings_of_keys(written: str, meant: str) -> None:
    assert key_name(written) == meant


def test_every_key_keeps_its_name() -> None:
    assert {key_name(key) for key in KEYS} == KEYS
    assert all(key_name(key) == key for key in KEYS)


def test_keys_as_one_text() -> None:
    assert tidy_arguments("press", {"keys": "ctrl+S"})["keys"] == ["ctrl", "s"]
    assert tidy_arguments("press", {"keys": "+"})["keys"] == ["+"]
    assert tidy_arguments("say", {"keys": "ArrowUp"}) == {"keys": "ArrowUp"}


def test_the_standard_actions_are_valid() -> None:
    assert [fault for action in STANDARD_ACTIONS.values() for fault in action_faults(action)] == []


def test_an_engine_is_enough_too_and_lists_have_types() -> None:
    settings = read(
        '[game]\nengine = "godot"\n[agent]\nprice = [1, 5]\nplayers = ["breaker"]\n[screen]\nspeed = 0.5'
    )
    assert settings.agent.price == (1.0, 5.0)
    assert (settings.agent.players, settings.screen.speed) == (("breaker",), 0.5)
    with pytest.raises(SettingsError, match="must be a list of numbers"):
        read('[game]\nengine = "godot"\n[agent]\nprice = ["cheap", "dear"]')
