"""The Godot adapter. What needs the engine is skipped unless Godot 4 is found (or named in GODOT)."""

from __future__ import annotations

import shutil
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

import playtester
from playtester.adapters import godot
from playtester.adapters.godot import engine
from playtester.engines import engine as adapter

PROJECT = Path(__file__).parent / "godot_project"
Open = Callable[..., playtester.Game]


def _godot_is_here() -> bool:
    try:
        engine.find(PROJECT)
    except engine.GodotError:
        return False
    return True


needs_godot = pytest.mark.skipif(not _godot_is_here(), reason="Godot 4 is not installed")


# Without the engine


def test_the_autoload_comes_first_and_only_once():
    old = 'config_version=5\n\n[autoload]\n\nGlobals="*res://globals.gd"\n\n[display]\n'
    new = godot.with_autoload(old)
    assert new.index("Playtester=") < new.index("Globals=")
    assert godot.with_autoload(new) == new
    assert new.replace(godot.AUTOLOAD + "\n", "") == old


def test_a_project_without_autoloads_gets_the_section():
    assert godot.with_autoload("config_version=5\n").endswith(f"\n[autoload]\n\n{godot.AUTOLOAD}\n")


SCRIPT = ".bat" if sys.platform == "win32" else ""


def _fake(folder: Path, name: str, version: str) -> Path:
    file = folder / f"{name}{SCRIPT}"
    file.write_text(f"@echo {version}\n" if SCRIPT else f"#!/bin/sh\necho {version}\n")
    file.chmod(0o755)
    return file


def test_it_takes_the_godot_that_fits_the_project(tmp_path, monkeypatch):
    monkeypatch.delenv("GODOT", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    if not SCRIPT:
        monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    (tmp_path / "project.godot").write_text('config_version=5\nconfig/features=PackedStringArray("4.4")\n')
    monkeypatch.setattr(engine, "_places", lambda: [str(tmp_path / f"{n}{SCRIPT}") for n in ("a", "b", "c")])
    with pytest.raises(engine.GodotError, match="not found"):
        engine.find(tmp_path)
    _fake(tmp_path, "a", "4.2.stable.official.x")
    with pytest.raises(engine.GodotError, match=r"made with Godot 4\.4"):
        engine.find(tmp_path)
    _fake(tmp_path, "b", "4.4.1.stable.official.x")
    _fake(tmp_path, "c", "4.6.stable.official.x")
    assert engine.find(tmp_path).number == (4, 4)
    (tmp_path / "Game.csproj").touch()
    with pytest.raises(engine.GodotError, match=r"without \.NET"):
        engine.find(tmp_path)
    monkeypatch.setenv("GODOT", str(_fake(tmp_path, "d", "4.2.stable.mono.official.x")))
    assert engine.find(tmp_path).csharp


@pytest.mark.parametrize(
    "file",
    [
        "Downloads/Godot_v4.5.1-stable_win64.exe",
        "Downloads/Godot_v4.5.1-stable_mono_win64/Godot_v4.5.1-stable_mono_win64.exe",
        "Local/Microsoft/WinGet/Packages/GodotEngine.GodotEngine_x/Godot_v4.5.1-stable_win64.exe",
    ],
)
def test_the_usual_places_on_windows_are_looked_at(tmp_path, monkeypatch, file: str):
    program = tmp_path / file
    program.parent.mkdir(parents=True)
    program.touch()
    monkeypatch.setattr(engine.sys, "platform", "win32")
    monkeypatch.setattr(engine.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(engine.shutil, "which", lambda name: None)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    assert str(program) in list(engine._places())


# With the engine


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("ruler") / "game"
    shutil.copytree(PROJECT, root, ignore=shutil.ignore_patterns(".godot"))
    found = adapter("godot")
    for source, target in found.copies(root):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target)
    for change in found.changes(root):
        (root / change.path).write_text(change.text)
    assert found.changes(root) == []
    (root / "playtester.toml").write_text('[game]\nengine = "godot"\n')
    return root


@pytest.fixture
def play(project: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Open]:
    games: list[playtester.Game] = []

    def start(mode: str = "") -> playtester.Game:
        monkeypatch.setenv("RULER", mode)
        games.append(playtester.open_game(project))
        return games[-1]

    yield start
    for game in games:
        game.close()


@needs_godot
def test_the_game_stands_still_while_nobody_asks(play: Open):
    game = play()
    before = game.act("wait", {"seconds": 0.5}).state
    time.sleep(1.0)
    after = game.act("wait", {"seconds": 1.0}).state
    assert after["frames"] - before["frames"] == 60
    assert after["steps"] - before["steps"] == 60
    assert after["timer"] - before["timer"] == 10
    assert after["longest"] < 0.017


@needs_godot
@pytest.mark.parametrize("mode", ["", "queue off"])
def test_a_control_is_pressed_once_and_let_go(play: Open, mode: str):
    seen = play(mode).act("input", {"actions": ["jump"], "seconds": 0.5}).state
    assert (seen["jumps"], seen["jumps_in_physics"], seen["releases"], seen["held"]) == (1, 1, 1, 30)


@needs_godot
def test_mouse_and_keyboard(play: Open):
    game = play()
    assert 'button "Press me" at 360, 220' in game.observe().text
    assert "Nobody can read this" not in game.observe().text
    seen = game.act("click", {"x": 360, "y": 220}).state
    assert (seen["button"], seen["clicks"], seen["mouse"]) == (1, [[360, 220]], [360, 220])
    game.act("click", {"x": 400, "y": 320})
    assert 'field "Ada L."' in game.act("type_text", {"text": "Ada L."}).text
    assert game.act("press", {"keys": ["ctrl", "a"]}).state["keys"][-1] == "Ctrl+A"
    assert game.act("scroll", {"x": 10, "y": 500, "down": 3}).state["scrolled"] == 3
    assert game.act("drag", {"x": 100, "y": 500, "to_x": 300, "to_y": 500}).state["drag"] == 200
    assert game.act("input", {"actions": ["fire", "unbound"]}).state["fires"] == 1
    refused = game.act("click", {"x": 9999, "y": 1})
    assert not refused.ok
    assert "799" in (refused.error or "")


@needs_godot
def test_the_makers_own_actions(play: Open):
    game = play("actions")
    assert game.info.about == "Measure things."
    assert "input" not in [action.name for action in game.actions()]
    seen = game.act("add", {"count": 2, "way": "up"})
    assert list(seen.events) == ["added 2 up"]
    assert seen.text == "You have jumped 0 times."
    assert list(game.act("slide").events) == ["arrived at 400"]
    assert game.act("wall").error == "There is a wall."
    odd = game.act("odd")
    assert odd.events[0].split() == ["one", "two", "\\v", '"ä"', "🌱", "end"]
    assert (odd.state or {})["odd"] == ["inf", "nan", "(1, 2)", {"3": "three"}]
    broken = game.act("break")
    if game.info.engine >= "godot 4.5":
        assert "main.gd:" in broken.problems[0]
    assert "buy" in [action.name for action in game.act("shop").actions or ()]
    assert game.reset(seed=42).state["seed"] == 42
    assert game.act("win").status == "won"
    assert game.reset().status == "playing"
    assert game.act("leave").status == "over"


@needs_godot
def test_pictures(play: Open):
    game = play("actions")
    seen = game.act("slide", screenshot=True, frames=3)
    assert seen.screenshot is not None
    assert seen.screenshot[:4] == b"\x89PNG"
    assert len(seen.frames) == 3
