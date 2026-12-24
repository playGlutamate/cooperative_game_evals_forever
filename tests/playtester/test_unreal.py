"""The Unreal plugin, as far as it can be tried without Unreal: its engine-free part over the real protocol, and
the rest only through a compiler, against headers of our own that prove nothing about Unreal."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from playtester.adapters import unreal
from playtester.games import open_game
from playtester.settings import load_settings
from tests.playtester.unreal.stand_in import write

HERE = Path(__file__).parent / "unreal"
PLUGIN = Path(unreal.__file__).parent / "Plugins/Playtester"
PRIVATE = PLUGIN / "Source/Playtester/Private"
COMPILER = shutil.which("clang++") or shutil.which("g++")
pytestmark = pytest.mark.skipif(COMPILER is None or os.name == "nt", reason="there is no C++ compiler")
STRICT = ["-std=c++17", "-Wall", "-Wextra", "-Wshadow", "-Werror", "-fno-exceptions", "-fno-rtti"]


def compiled(*words):
    result = subprocess.run([COMPILER, *map(str, words)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr[-3000:]


@pytest.fixture(scope="module")
def game(tmp_path_factory):
    program = tmp_path_factory.mktemp("unreal") / "core_game"
    core = PRIVATE / "Core"
    compiled(*STRICT, "-Wconversion", f"-I{core}", "-o", program, HERE / "core_game.cpp", *core.glob("*.cpp"))
    return program


def test_the_json_part_is_right(game):
    env = {name: value for name, value in os.environ.items() if not name.startswith("PLAYTESTER")}
    result = subprocess.run([game], capture_output=True, text=True, env=env, check=False)
    assert result.stdout == "ok\n"


def test_the_engine_free_part_speaks_the_protocol(game, tmp_path):
    (tmp_path / "playtester.toml").write_text(
        f"[game]\nname = 'Steps'\ncommand = [{json.dumps(str(game))}]\n"
    )
    with open_game(tmp_path) as played:
        assert [action.name for action in played.actions()] == ["walk", "wait"]
        assert played.reset(seed=3, screenshot=True).screenshot.startswith(b"\x89PNG")
        refused = played.act("walk", {"direction": "left"})
        assert (refused.ok, refused.error) == (False, "There is a wall on the left.")
        for _ in range(5):
            seen = played.act("walk", {"direction": "right"})
        assert (seen.status, seen.state) == ("won", {"place": 5})
        assert played.act("wait", {"seconds": 1}).ok is False
        assert played.reset().status == "playing"


@pytest.mark.parametrize("name", ["PlaytesterHands", "PlaytesterSubsystem", "PlaytesterModule"])
def test_a_compiler_can_read_the_engine_part(name, tmp_path):
    write(PLUGIN, tmp_path)
    folders = [tmp_path, PRIVATE, PLUGIN / "Source/Playtester/Public"]
    includes = [f"-I{folder}" for folder in folders]
    compiled("-std=c++20", "-fsyntax-only", "-Wall", "-Wno-unused", *includes, PRIVATE / f"{name}.cpp")


def test_the_editor_is_found_and_started_as_a_game(tmp_path, monkeypatch):
    engine, project = tmp_path / "engine", tmp_path / "game"
    editor = engine / unreal._EDITORS["linux"]
    editor.parent.mkdir(parents=True)
    editor.touch()
    project.mkdir()
    (project / "Garden.uproject").write_text('{"EngineAssociation": "5.6"}')
    (project / "playtester.toml").write_text('[game]\nengine = "unreal"\n')
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setenv("UE_ROOT", str(engine))
    command, _ = unreal.start(load_settings(project))
    assert command[:3] == [str(editor), str(project / "Garden.uproject"), "-game"]
    assert unreal.name(project) == "Garden"
    assert [need.ok for need in unreal.needs(project)] == [True, False, False]
