"""The Unity package without Unity: compiled against a stand-in, and played in it. See csharp/unity/README.md.

The projects are made from the package's own .asmdef files, so a missing reference or define fails here.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import playtester
from playtester.adapters import unity
from playtester.errors import PlaytesterError

from .test_csharp import HERE, Line, build, picture

ADAPTER = Path(playtester.__file__).parent / "adapters" / "unity"
PACKAGE = ADAPTER / "package"
STAND_IN = HERE / "unity"
ROOT = Path(__file__).parent.parent.parent
dotnet = pytest.mark.skipif(shutil.which("dotnet") is None, reason="needs the .NET SDK")

# Unity's assemblies that a .asmdef can name, and those of the stand-in that each needs itself.
ENGINE = {
    "UnityEngine": ("engine", []),
    "UnityEditor": ("editor", ["UnityEngine"]),
    "UnityEngine.UI": ("ui", ["UnityEngine"]),
    "Unity.TextMeshPro": ("textmeshpro", ["UnityEngine", "UnityEngine.UI"]),
    "Unity.InputSystem": ("inputsystem", ["UnityEngine"]),
}
FRIENDS = ["UnityEditor", "UnityEngine.UI", "Unity.TextMeshPro", "Unity.InputSystem"]
MODULES = {"com.unity.modules.physics": 1, "com.unity.modules.physics2d": 1}
UI = {"com.unity.ugui": 2}
INPUT_SYSTEM = {"com.unity.inputsystem": 1.7}


def csproj(
    name, files, references, defines, *, strict=True, target="netstandard2.1", kind="Library", friends=()
):
    compile_ = "".join(f'<Compile Include="{pattern}" />' for pattern in files)
    refer = "".join(f'<ProjectReference Include="../{one}/{one}.csproj" />' for one in references)
    see = "".join(f'<InternalsVisibleTo Include="{one}" />' for one in friends)
    # C# 9 and .NET Standard 2.1 are what Unity 2021.3 to 6 give to a package.
    return f"""<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><AssemblyName>{name}</AssemblyName>
<TargetFramework>{target}</TargetFramework><LangVersion>9</LangVersion><OutputType>{kind}</OutputType>
<EnableDefaultCompileItems>false</EnableDefaultCompileItems><RollForward>Major</RollForward>
<InvariantGlobalization>true</InvariantGlobalization><ImplicitUsings>disable</ImplicitUsings>
<TreatWarningsAsErrors>{str(strict).lower()}</TreatWarningsAsErrors><NoWarn>CS0649;CS0067</NoWarn>
<DefineConstants>{";".join(sorted(defines))}</DefineConstants></PropertyGroup>
<ItemGroup>{compile_}{refer}{see}</ItemGroup></Project>"""


def unity_project(out, packages, symbols, *, editor=False):
    """Writes the projects that Unity would make for the package and the scripts of a game."""
    projects = {}
    installed = {"com.unity.modules.physics", *packages}
    available = {"UnityEngine", *(["UnityEditor"] if editor else [])}
    available |= {"UnityEngine.UI", "Unity.TextMeshPro"} if "com.unity.ugui" in packages else set()
    available |= {"Unity.InputSystem"} if "com.unity.inputsystem" in packages else set()
    assert installed
    for name in available:
        folder, needs = ENGINE[name]
        friends = [*FRIENDS, "player"] if name == "UnityEngine" else []
        projects[name] = csproj(
            name, [f"{STAND_IN / folder}/*.cs"], needs, symbols, friends=friends, strict=False
        )
    base = ["UnityEngine", *(["UnityEditor"] if editor else [])]
    automatic = []
    for file in sorted(PACKAGE.rglob("*.asmdef")):
        one = json.loads(file.read_text(encoding="utf-8"))
        defines = set(symbols)
        for rule in one["versionDefines"]:
            if packages.get(rule["name"], 0) >= float(rule["expression"].rsplit(".", 1)[0]):
                defines.add(rule["define"])
        if any((rule.lstrip("!") in defines) == rule.startswith("!") for rule in one["defineConstraints"]):
            continue
        if "Editor" in one["includePlatforms"] and not editor:
            continue
        # A .cs file belongs to the nearest .asmdef above it.
        inner = [other.parent for other in PACKAGE.rglob("*.asmdef") if file.parent in other.parent.parents]
        mine = [p for p in file.parent.rglob("*.cs") if not any(folder in p.parents for folder in inner)]
        names = [
            name
            for name in one["references"]
            if name in available or name in projects or name == "Playtester"
        ]
        projects[one["name"]] = csproj(one["name"], mine, [*base, *names], defines)
        if one["autoReferenced"] and one["name"] != "Playtester.Editor":
            automatic.append(one["name"])
    game = [f"{STAND_IN}/probe/*.cs", f"{PACKAGE}/Samples~/Fireflies/*.cs"]
    seen = [*available, *automatic]
    with_ui = {"WITH_UI"} if "com.unity.ugui" in packages else set()
    projects["Assembly-CSharp"] = csproj("Assembly-CSharp", game, seen, symbols | with_ui)
    every = [name for name in projects if name != "UnityEditor" or editor]
    program = csproj("player", [f"{STAND_IN}/player/*.cs"], every, symbols, target="net8.0", kind="Exe")
    projects["player"] = program
    for name, text in projects.items():
        (out / name).mkdir(parents=True, exist_ok=True)
        (out / name / f"{name}.csproj").write_text(text)
    return build(out / "player" / "player.csproj", out / "artifacts") / "player.dll"


OLD, NEW, BASE = "ENABLE_LEGACY_INPUT_MANAGER", "ENABLE_INPUT_SYSTEM", "UNITY_2021_3_OR_NEWER"


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    """A project with uGUI, TextMeshPro, and both kinds of input switched on."""
    packages = {**MODULES, **UI, **INPUT_SYSTEM}
    return unity_project(tmp_path_factory.mktemp("both"), packages, {BASE, OLD, NEW})


@pytest.fixture
def start(both, tmp_path, monkeypatch):
    lines = []

    def go(*arguments, program=both, cwd=tmp_path):
        monkeypatch.chdir(cwd)
        lines.append(Line(["dotnet", str(program), *arguments]))
        return lines[-1]

    yield go
    for line in lines:
        assert line.close() == 0


def state(answer):
    assert answer["ok"], answer
    return answer["state"]


def test_the_package_is_whole():
    check = [sys.executable, str(ROOT / ".github" / "sync_unity_package.py"), "--check"]
    done = subprocess.run(check, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + "Run python .github/sync_unity_package.py"
    numbers = [re.search(r"guid: (\w{32})", m.read_text())[1] for m in PACKAGE.rglob("*.meta")]
    assert len(numbers) == len(set(numbers))


@dotnet
@pytest.mark.parametrize(
    ("packages", "symbols", "editor"),
    [
        (MODULES, {BASE, OLD}, False),
        ({}, {BASE, OLD}, False),
        ({**MODULES, **INPUT_SYSTEM, **UI}, {BASE, NEW}, False),
        ({**MODULES, **INPUT_SYSTEM, **UI}, {BASE, OLD, NEW, "UNITY_EDITOR"}, True),
        (MODULES, {BASE, OLD, "PLAYTESTER_KEEP_INPUT"}, False),
    ],
    ids=["older input", "no modules", "newer input", "in the editor", "input switched off"],
)
def test_it_compiles_in_every_kind_of_project(tmp_path, packages, symbols, editor):
    unity_project(tmp_path, packages, symbols, editor=editor)


@dotnet
def test_without_an_agent_there_is_nothing(both, monkeypatch):
    monkeypatch.delenv("PLAYTESTER_ADDRESS", raising=False)
    done = subprocess.run(["dotnet", str(both)], capture_output=True, text=True, timeout=30)
    assert done.stdout.split("\n")[:2] == ["frames 5", "no playtester"], done.stdout + done.stderr


@dotnet
def test_hello(start):
    hello = start().hello
    assert (hello["game"], hello["version"], hello["engine"]) == ("Stand In", "0.3", "unity 6000.0.1f1")
    assert hello["about"] == "Press what you like."
    assert hello["can"] == ["screenshot", "frames", "state"]
    assert "press" in [action["name"] for action in hello["actions"]]


@dotnet
def test_time_stands_still_and_is_even(start):
    game = start()
    before = state(game.act("wait", seconds=0.5))
    after = game.act("wait", seconds=1)
    assert state(after)["updates"] - before["updates"] in (60, 61)
    assert state(after)["seconds"] - before["seconds"] == pytest.approx(1, abs=0.02)
    assert state(game.ask("observe"))["updates"] == state(after)["updates"]
    assert after["state"]["scene"] == "Main"


@dotnet
def test_the_picture_is_the_right_way_up(start):
    image = picture(start().ask("observe", screenshot=True)["screenshot"])
    assert image.size == (1280, 720)
    assert image.getpixel((5, 5)) == (10, 0, 0) and image.getpixel((5, 715)) == (255, 0, 0)


@dotnet
def test_keys_reach_both_kinds_of_input(start):
    heard = state(start().act("press", keys=["a", "f12", "0", "space", "ctrl", "up", "page_down", "/"]))
    wanted = {
        "A",
        "F12",
        "Alpha0",
        "Space",
        "LeftControl",
        "UpArrow",
        "PageDown",
        "Slash",
        "by name: left ctrl",
    }
    assert wanted == {key for key in heard["keys"] if not key.startswith("new ")}
    new = set("A F12 Digit0 Space LeftCtrl UpArrow PageDown Slash".split())
    assert new == {key[4:] for key in heard["keys"] if key.startswith("new ")}
    assert heard["jumps"] == 1, "a button is down in one frame only"


@dotnet
def test_an_axis_is_smooth(start):
    game = start()
    assert state(game.act("press", keys=["right"], seconds=0.1))["axis"] == pytest.approx(0.3, abs=0.06)
    assert state(game.act("press", keys=["d"], seconds=1))["axis"] == 1


@dotnet
def test_the_axes_of_the_project_are_used(start, tmp_path):
    settings = tmp_path / "ProjectSettings"
    settings.mkdir()
    (settings / "InputManager.asset").write_text(
        "InputManager:\n  m_Axes:\n"
        "  - serializedVersion: 3\n    m_Name: Jump\n    positiveButton: j\n    type: 0\n"
        "  - serializedVersion: 3\n    m_Name: Horizontal\n    positiveButton: l\n    sensitivity: 1000\n"
        "    type: 0\n"
    )
    game = start()
    assert state(game.act("press", keys=["space"]))["jumps"] == 0
    heard = state(game.act("press", keys=["j", "l"]))
    assert (heard["jumps"], heard["axis"]) == (1, 1)


@dotnet
def test_an_error_in_every_frame_is_told_once_and_stops_nothing(start, tmp_path):
    settings = tmp_path / "ProjectSettings"
    settings.mkdir()
    # The scripts ask for `Horizontal`, which is missing here: an error in each frame, with a long trace.
    (settings / "InputManager.asset").write_text(
        "  m_Axes:\n  - m_Name: Jump\n    positiveButton: j\n    type: 0\n"
    )
    game = start()
    for _ in range(20):
        seen = game.act("wait", seconds=0.5)
    ours = [problem for problem in seen["problems"] if "Probe" in problem]
    same = [problem for problem in ours if "Horizontal is not setup" in problem]
    # .NET calls the stand-in's scripts in a quicker way after some time, which changes a line of the trace.
    assert 1 <= len(same) <= 3
    assert sum(int(re.search(r"\((\d+) times\)$", one)[1]) if "times)" in one else 1 for one in same) in (
        30,
        31,
    )
    assert len(game.log()) > 100_000, "more than any pipe holds"


@dotnet
def test_the_mouse(start):
    game = start()
    # The picture is 1280 wide and the window 1600. Unity counts from the bottom.
    heard = state(game.act("click", x=120, y=600))
    assert heard["left"] == pytest.approx([150, 149], abs=2)
    assert heard["new_mouse"] == pytest.approx([150, 149, 1], abs=2)
    assert heard["messages"] == "enter down clicked "
    assert state(game.act("move_mouse", x=5, y=5))["messages"].endswith("exit ")
    assert state(game.act("scroll", x=5, y=5, down=1))["scroll"] == -1


@dotnet
def test_gamepad(start):
    heard = state(start().act("gamepad", buttons=["a", "x"], left=[0, 1]))
    assert heard["new_pad"] == [1 << 6 | 1 << 7, 1]


@dotnet
def test_buttons_texts_and_text_fields(start):
    game = start()
    seen = game.ask("observe")
    assert '"Start game" at 640, 360, can be clicked' in seen["text"]
    assert state(game.act("click", x=640, y=360))["clicks"] == 1
    game.act("click", x=320, y=560)
    heard = state(game.act("type_text", text="Hé B"))
    assert heard["field"] == "Hé B"
    assert heard["typed"] == "Hé B"


@dotnet
def test_an_error_in_a_script_is_a_problem(start):
    game = start()
    broken = game.act("press", keys=["b"])
    assert "a broken wheel" in broken["problems"][0] and "Probe.cs" in broken["problems"][0]
    assert game.ask("observe")["ok"]


@dotnet
def test_the_player_quits(start):
    left = start().act("press", keys=["e"])
    assert (left["status"], left["events"]) == ("over", ["The game was closed."])


@dotnet
def test_the_first_scene_is_loaded_again(start, monkeypatch):
    monkeypatch.setenv("STAND_IN_RESET", "1")
    game = start()
    assert "reset" in game.hello["can"]
    again = game.ask("reset")
    assert again["ok"] and again["time"] < 0.2
    assert game.act("press", keys=["a"])["ok"]


@dotnet
def test_without_a_screen(start):
    game = start("-batchmode")
    assert "screenshot" not in game.hello["can"]
    assert "click" not in [action["name"] for action in game.hello["actions"]]
    assert state(game.act("press", keys=["a"]))["keys"]


@dotnet
def test_the_example_can_be_won(start):
    game = start("fireflies")
    assert game.hello["game"] == "Fireflies"
    seen = game.ask("reset", seed=3)
    for _ in range(80):
        if seen["status"] != "playing":
            break
        x, x_way, _, y, y_way = re.search(r"firefly is (.*)\.$", seen["text"])[1].split()
        way, far = (x_way, float(x)) if float(x) > float(y) else (y_way, float(y))
        seen = game.act("walk", direction=way, seconds=min(4, max(0.1, far / 3)))
        assert seen["ok"], seen
    assert seen["status"] == "won", seen["text"]
    assert game.ask("reset", seed=3)["status"] == "playing"


@dotnet
def test_two_players_at_the_same_moment(start, monkeypatch):
    monkeypatch.setenv("STAND_IN_PLAYERS", "together")
    monkeypatch.setenv("STAND_IN_RESET", "1")
    game = start()
    assert game.hello["players"] == ["red", "blue"]
    assert "together" in game.hello["can"] and "reset" in game.hello["can"]
    before = state(game.ask("observe", player="red"))["updates"]
    both = game.ask("act", together={"red": {"name": "run"}, "blue": {"name": "run"}}, screenshot=True)
    red, blue = both["players"]["red"], both["players"]["blue"]
    assert (red["text"], blue["text"]) == ("red is at 1.0", "blue is at 1.0")
    assert state(red)["updates"] - before in (60, 61, 62), "a second passed once, not twice"
    assert picture(red["screenshot"]).size == picture(blue["screenshot"]).size == (1280, 720)
    assert "events" not in game.ask("act", player="red", name="whisper")
    assert game.ask("observe", player="blue")["events"] == ["red whispers"]
    ended = game.ask("act", together={"red": {"name": "rest"}, "blue": {"name": "run"}})["players"]
    assert ended["blue"]["text"] == "blue is at 2.0"
    assert (ended["red"]["status"], ended["blue"]["status"]) == ("lost", "won")
    assert game.ask("act", player="red", name="run")["ok"] is False
    assert game.ask("reset")["ok"]


@dotnet
def test_two_players_in_turns(start, monkeypatch):
    monkeypatch.setenv("STAND_IN_PLAYERS", "turns")
    game = start()
    assert "together" not in game.hello["can"]
    assert game.ask("act", player="blue", name="step")["error"] == "It is not your turn."
    for who, other in [("red", "blue"), ("blue", "red"), ("red", "blue")]:
        moved = game.ask("act", player=who, name="step")
        assert moved["ok"] and moved["turn"] == [other]
    assert (moved["status"], game.ask("observe", player="blue")["status"]) == ("won", "lost")


ASMDEF = '{\n    "name": "Game",\n    "references": [\n        "Unity.InputSystem"\n    ]\n}\n'


@pytest.fixture
def project(tmp_path):
    files = {
        "ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 6000.0.23f1\n",
        "ProjectSettings/ProjectSettings.asset": "PlayerSettings:\n  productName: Moon Garden\n",
        "Assets/Scripts/Game.asmdef": ASMDEF,
        "Assets/Scripts/Hero.cs": "class Hero { void Update() { if (Input.GetKeyDown(KeyCode.A)) Go(); } }",
        "Assets/Scripts/Tools/Tools.asmdef": '{"name": "Tools"}',
        "Assets/Scripts/Tools/Quiet.cs": "class Quiet { int x = MyInput.GetKey(); }",
        "Assets/Other/Other.asmdef": '{"name": "Other", "references": []}',
        "Assets/Other/Other.cs": "class Other { float x = Input.GetAxis(0); }",
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    return tmp_path


def test_init_adds_one_reference_where_input_is_read(project):
    changes = {change.path.name: change.text for change in unity.changes(project)}
    assert set(changes) == {"Game.asmdef", "Other.asmdef"}
    assert changes["Game.asmdef"] == ASMDEF.replace(
        '"Unity.InputSystem"', '"Playtester.Input",\n        "Unity.InputSystem"'
    )
    assert json.loads(changes["Other.asmdef"])["references"] == ["Playtester.Input"]
    for change in unity.changes(project):
        change.path.write_text(change.text)
    assert unity.changes(project) == []
    assert unity.name(project) == "Moon Garden"


@pytest.mark.parametrize(
    ("used", "fits"), [("1.0.2", False), ("1.2.0", False), ("1.3.0", True), ("1.14.0", True), (None, True)]
)
def test_an_old_input_system_is_named(project, used, fits):
    packages = {} if used is None else {"com.unity.inputsystem": used}
    (project / "Packages").mkdir()
    (project / "Packages/manifest.json").write_text(json.dumps({"dependencies": packages}))
    old = [need for need in unity.needs(project) if "Input System" in need.name and not need.ok]
    assert bool(old) is not fits


@pytest.fixture
def unity_program(tmp_path_factory, monkeypatch):
    """A stand-in for the editor's program. It notes its arguments and makes a file."""
    program = tmp_path_factory.mktemp("unity") / "Unity"
    program.write_text(
        '#!/bin/sh\necho "$@" >> "$0.calls"\nwhile [ $# -gt 0 ]; do\n'
        ' case "$1" in -playtesterOutput) out="$2";; -logFile) log="$2";; esac\n shift\ndone\n'
        '[ -f "$0.broken" ] && { echo "Hero.cs(3,1): error CS1002: ; expected" > "$log"; exit 1; }\n'
        'touch "$out"\n'
    )
    program.chmod(0o755)
    monkeypatch.setenv("UNITY_EDITOR", str(program))
    return program


@pytest.mark.skipif(sys.platform != "linux", reason="the stand-in is a shell script for Linux")
def test_the_game_is_built_only_after_a_change(project, unity_program):
    (project / "playtester.toml").write_text('[game]\nengine = "unity"\n')
    settings = playtester.load_settings(project)
    calls = unity_program.with_name("Unity.calls")
    command, _ = unity.start(settings)
    assert command[0] == "./.playtester/build/StandaloneLinux64/Game.x86_64"
    unity.start(settings)
    assert len(calls.read_text().splitlines()) == 1
    assert (
        "-executeMethod Playtester.PlaytestBuild.FromCommandLine -playtesterTarget linux" in calls.read_text()
    )
    later = (project / "Assets/Scripts/Hero.cs").stat().st_mtime + 5
    os.utime(project / "Assets/Scripts/Hero.cs", (later, later))
    unity.start(settings)
    assert len(calls.read_text().splitlines()) == 2


@pytest.mark.skipif(sys.platform != "linux", reason="the stand-in is a shell script for Linux")
def test_a_build_that_fails_shows_the_compilers_error(project, unity_program):
    unity_program.with_name("Unity.broken").touch()
    with pytest.raises(PlaytesterError, match="CS1002"):
        unity.build(project, "linux")


def test_an_open_editor_is_named(project, unity_program):
    (project / "Temp").mkdir()
    (project / "Temp/UnityLockfile").touch()
    with pytest.raises(PlaytesterError, match="open in the Unity editor"):
        unity.build(project, "linux")


def test_the_method_that_is_called_exists():
    text = (PACKAGE / "Editor" / "PlaytestBuild.cs").read_text()
    assert "namespace Playtester" in text and "public static class PlaytestBuild" in text
    assert "public static void FromCommandLine()" in text
