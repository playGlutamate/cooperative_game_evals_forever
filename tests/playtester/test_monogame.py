"""The MonoGame adapter: what `init` finds and writes, and two real games on a virtual screen.

The games need the .NET SDK, Xvfb, and nuget.org for MonoGame itself. Without the first two they are skipped.
"""

import json
import shutil
from pathlib import Path

import pytest

from playtester.adapters import monogame

from .test_csharp import HERE, Line, about, build, picture

ADAPTER = Path(monogame.__file__).parent
screen = pytest.mark.skipif(
    shutil.which("dotnet") is None or shutil.which("xvfb-run") is None, reason="needs the .NET SDK and Xvfb"
)

PROGRAM = "using var game = new Pond.Game1();\ngame.Run();\n"
READS = "class Hero { void Update() { var keys = Keyboard.GetState(); } }\n"


def project(package="DesktopGL", kind="WinExe", target="net8.0", more=""):
    return f"""<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
<OutputType>{kind}</OutputType><TargetFramework>{target}</TargetFramework></PropertyGroup>
<ItemGroup><PackageReference Include="MonoGame.Framework.{package}" Version="3.8.*" />{more}
</ItemGroup></Project>"""


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


@pytest.fixture
def one_project(tmp_path):
    return write(tmp_path, {"Pond.csproj": project(), "Program.cs": PROGRAM, "Hero.cs": READS})


@pytest.fixture
def two_projects(tmp_path):
    refers = '<ProjectReference Include="..\\Pond.Core\\Pond.Core.csproj" />'
    return write(
        tmp_path,
        {
            "Pond.sln": "",
            "Pond.Android/Pond.Android.csproj": project("Android", "Exe"),
            "Pond.WindowsDX/Pond.WindowsDX.csproj": project("WindowsDX", more=refers),
            "Pond.WindowsDX/Program.cs": PROGRAM,
            "Pond.DesktopGL/Pond.DesktopGL.csproj": project(more=refers),
            "Pond.DesktopGL/Program.cs": PROGRAM,
            "Pond.Core/Pond.Core.csproj": project(kind="Library"),
            "Pond.Core/Hero.cs": READS,
        },
    )


def test_one_project(one_project):
    assert monogame.find(one_project) == one_project
    targets = [target for _, target in monogame.copies(one_project)]
    assert "Playtester/MonoGamePlaytest.cs" in targets and "Playtester/Session.cs" in targets
    (change,) = monogame.changes(one_project)
    assert change.path == one_project / "Program.cs"
    assert change.text == "using var game = new Pond.Game1();\nPlaytester.MonoGamePlaytest.Run(game);\n"


def test_the_adapter_goes_where_the_input_is_read(two_projects):
    assert monogame.find(two_projects) == two_projects
    assert monogame.find(two_projects / "Pond.Core") is None
    assert all(target.startswith("Pond.Core/Playtester/") for _, target in monogame.copies(two_projects))
    (change,) = monogame.changes(two_projects)
    assert change.path == two_projects / "Pond.DesktopGL" / "Program.cs"


def test_every_file_is_there():
    for source, _ in monogame.copies(HERE / "monogame_probe"):
        assert (ADAPTER / source).is_file()


def test_a_second_init_changes_nothing(one_project):
    (change,) = monogame.changes(one_project)
    change.path.write_text(change.text)
    for source, target in monogame.copies(one_project):
        write(one_project, {target: (ADAPTER / source).read_text(encoding="utf-8")})
    assert monogame.changes(one_project) == []
    assert all(need.ok for need in monogame.needs(one_project) if need.name != ".NET SDK")


@pytest.mark.parametrize(
    ("program", "changed"),
    [
        ("using var game = new A.B(); game.Run();", "using var game = new A.B(); RUN(game);"),
        ("using (var g = new B())\n    g.Run();\n", "using (var g = new B())\n    RUN(g);\n"),
        ("using (var g = new B()) { g.Run(); }", "using (var g = new B()) { RUN(g); }"),
        ("static void Main() => new A.B(1).Run();", "static void Main() => RUN(new A.B(1));"),
        (
            "B game = null;\ngame = new B(args);\ngame . Run ( ) ;",
            "B game = null;\ngame = new B(args);\nRUN(game);",
        ),
    ],
)
def test_other_ways_to_start_a_game(one_project, program, changed):
    (one_project / "Program.cs").write_text(program)
    (change,) = monogame.changes(one_project)
    assert change.text == changed.replace("RUN", "Playtester.MonoGamePlaytest.Run")
    assert monogame.steps(one_project) == []


@pytest.mark.parametrize(
    "program",
    [
        "game.Run();\n",
        "// using var game = new A(); game.Run();\n",
        PROGRAM + "using var other = new B(); other.Run();\nother.Run();\n",
        "// nothing\n",
    ],
)
def test_an_unusual_start_is_left_to_the_person(one_project, program):
    (one_project / "Program.cs").write_text(program)
    assert monogame.changes(one_project) == []
    assert "MonoGamePlaytest.Run(game)" in monogame.steps(one_project)[0]
    (missing,) = [need for need in monogame.needs(one_project) if "through the adapter" in need.name]
    assert not missing.ok and "MonoGamePlaytest.Run(game)" in missing.fix


def test_other_projects_are_not_monogame(tmp_path):
    write(tmp_path, {"Tool.csproj": "<Project><OutputType>Exe</OutputType></Project>", "Tool.sln": ""})
    assert monogame.find(tmp_path) is None


def test_an_old_target_needs_a_newer_language(tmp_path):
    write(tmp_path, {"Pond.csproj": project(target="netcoreapp3.1"), "Program.cs": PROGRAM})
    assert any("LangVersion" in need.fix for need in monogame.needs(tmp_path) if not need.ok)


def on_a_screen(program, *arguments):
    return Line(["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24", str(program), *arguments], seconds=60)


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    out = build(HERE / "monogame_probe" / "monogame_probe.csproj", tmp_path_factory.mktemp("probe"))
    line = on_a_screen(out / "monogame_probe")
    yield line
    assert line.close() == 0


@screen
def test_hello_of_a_game_without_a_word_about_itself(probe):
    assert probe.hello["engine"] == "monogame 3.8.4"
    assert probe.hello["can"] == ["screenshot", "frames"]
    names = [action["name"] for action in probe.hello["actions"]]
    assert names == ["press", "click", "move_mouse", "look", "drag", "scroll", "type_text", "gamepad", "wait"]


@screen
def test_time_is_even_and_stands_still(probe):
    before = about(probe.act("wait", seconds=0.1))
    after = about(probe.act("wait", seconds=2))
    assert after["updates"] - before["updates"] in (120, 121)
    assert after["draws"] - before["draws"] == after["updates"] - before["updates"]
    assert after["seconds"] - before["seconds"] == pytest.approx(2, abs=0.02)
    assert about(probe.ask("observe"))["updates"] == after["updates"]
    assert not after["inactive"]


@screen
def test_the_picture_shows_the_last_frame(probe):
    seen = probe.act("wait", seconds=0.1, screenshot=True)
    image = picture(seen["screenshot"])
    assert image.size == (1280, 720)
    assert image.getpixel((640, 360)) == (about(seen)["updates"] % 256, 20, 200)


@screen
def test_every_key_arrives_under_its_name(probe):
    keys = "a z 0 9 f1 f12 up space enter escape backspace page_up shift right_ctrl - = / ;".split()
    names = "A Z D0 D9 F1 F12 Up Space Enter Escape Back PageUp LeftShift RightControl OemMinus OemPlus"
    names = {*names.split(), "OemQuestion", "OemSemicolon"}
    heard = about(probe.act("press", keys=keys))
    assert names <= set(heard["keys"])
    assert names <= set(heard["down"]) and set(heard["down"]) == set(heard["up"])
    assert probe.act("press", keys=["é"])["ok"] is False


@screen
def test_the_mouse(probe):
    assert about(probe.act("click", x=0, y=0))["left"] == [0, 0]
    clicked = about(probe.act("click", x=1279, y=719, button="right"))
    assert clicked["right"] == pytest.approx([1599, 899], abs=1)
    before = clicked["wheel"]
    after = about(probe.act("scroll", x=10, y=10, down=2, right=1))["wheel"]
    assert (after[0] - before[0], after[1] - before[1]) == (-240, 120)
    assert about(probe.act("click", x=10, y=10, button="middle"))["mouse"] == [800, 450], "SetPosition works"
    assert about(probe.act("look", right=60, down=-30))["mouse"] == [860, 420]


@screen
def test_typing(probe):
    heard = about(probe.act("type_text", text="Hello, 2 pöts"))
    assert heard["typed"].endswith("Hello, 2 pöts")


@screen
def test_the_gamepad_is_plugged_in_when_it_is_used(probe):
    assert "pad_since" not in about(probe.ask("observe"))
    heard = about(probe.act("gamepad", buttons=["a", "lt", "dpad_up", "left_stick"], left=[0.5, 1]))
    assert {"A", "LeftTrigger", "DPadUp", "LeftStick"} <= set(heard["pad"])
    assert heard["stick"][1] > 0


@pytest.fixture(scope="module")
def fireflies(tmp_path_factory):
    return build(ADAPTER / "example" / "Fireflies.csproj", tmp_path_factory.mktemp("fireflies")) / "Fireflies"


def to_a_firefly(text, choose=lambda flies: flies[0]):
    """The arguments of `walk` for the way to a firefly that the text names. The nearest comes first."""
    flies = []
    for fly in text.split("Fireflies: ")[1].strip(".").split(", "):
        x, x_way, _, y, y_way = fly.split()
        flies.append((int(x) * (-1 if x_way == "left" else 1), int(y) * (-1 if y_way == "up" else 1)))
    x, y = choose(flies)
    direction = ("left" if x < 0 else "right") if abs(x) > abs(y) else ("up" if y < 0 else "down")
    return {"direction": direction, "seconds": min(4, max(0.1, round(max(abs(x), abs(y)) / 160, 2)))}


@screen
def test_the_example_game_can_be_won(fireflies):
    game = on_a_screen(fireflies)
    try:
        seen = game.ask("reset", seed=3)
        assert seen["state"]["places"] == {"red": [480, 270]}
        assert seen["text"] == game.ask("reset", seed=3)["text"], "the same seed is the same garden"
        for _ in range(60):
            if seen["status"] != "playing":
                break
            seen = game.act("walk", **to_a_firefly(seen["text"]))
            assert seen["ok"], json.dumps(seen)
        assert seen["status"] == "won", seen["text"]
        assert game.act("walk", direction="up", seconds=1)["error"] == "The game has ended."
        assert game.ask("reset", seed=3)["status"] == "playing"
        left = game.act("press", keys=["escape"])
        assert left["status"] == "over", "a player who quits did not crash the game"
    finally:
        game.close()


@screen
@pytest.mark.parametrize("way", ["--co-op", "--race"])
def test_two_play_the_example(fireflies, way):
    game = on_a_screen(fireflies, way)
    try:
        assert game.hello["players"] == ["red", "blue"] and "together" in game.hello["can"]
        game.ask("reset", seed=3)
        seen = {who: game.ask("observe", player=who) for who in ("red", "blue")}
        for _ in range(40):
            if seen["red"]["status"] != "playing":
                break
            # One takes those on the left, the other those on the right, so they do not run after the same.
            side = {"red": min, "blue": max}
            walks = {who: to_a_firefly(seen[who]["text"], side[who]) for who in seen}
            each = {who: {"name": "walk", "arguments": walk} for who, walk in walks.items()}
            seen = game.ask("act", together=each)["players"]
        caught = seen["red"]["state"]["caught"]
        assert sum(caught.values()) == 6 and min(caught.values()) > 0
        results = [seen["red"]["status"], seen["blue"]["status"]]
        if way == "--co-op":
            assert results == ["won", "won"]
        else:
            winner = {who: "won" if n > sum(caught.values()) - n else "lost" for who, n in caught.items()}
            assert results == [winner["red"], winner["blue"]]
    finally:
        game.close()
