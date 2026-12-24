"""The C# adapter without an engine: a console game speaks the protocol with this test over a real socket.

It needs the .NET SDK 8 or later. Without it these tests are skipped.
"""

import base64
import io
import json
import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest
from PIL import Image

HERE = Path(__file__).parent / "csharp"
DOTNET = shutil.which("dotnet")
pytestmark = pytest.mark.skipif(
    DOTNET is None, reason="needs the .NET SDK: https://dotnet.microsoft.com/download"
)


def build(project: Path, out: Path) -> Path:
    # Everything goes under `out`, so that the repository stays clean and parallel tests do not meet.
    command = [
        DOTNET,
        "build",
        str(project),
        "-c",
        "Release",
        "--nologo",
        "-v",
        "q",
        "--artifacts-path",
        str(out),
    ]
    done = subprocess.run(command, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    return out / "bin" / project.stem / "release"


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    return build(HERE / "bench" / "bench.csproj", tmp_path_factory.mktemp("bench")) / "bench.dll"


class Line:
    """The other end of the line, as small as it can be."""

    def __init__(self, command, seconds=30):
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.listener.settimeout(seconds)
        address = f"127.0.0.1:{self.listener.getsockname()[1]}"
        environment = {**os.environ, "PLAYTESTER_ADDRESS": address, "PLAYTESTER_TOKEN": "a secret"}
        # A file and not a pipe: a game that writes many errors would fill a pipe that nobody reads, and hang.
        self.errors = tempfile.TemporaryFile()
        self.process = subprocess.Popen(command, env=environment, stderr=self.errors)
        self.socket, _ = self.listener.accept()
        self.socket.settimeout(seconds)
        self.reader = self.socket.makefile("rb")
        self.id = 0
        self.hello = self.read()

    def read(self):
        return json.loads(self.reader.readline())

    def send_raw(self, data: bytes):
        self.socket.sendall(data)
        return self.read()

    def ask(self, op, **fields):
        self.id += 1
        answer = self.send_raw(json.dumps({"id": self.id, "op": op, **fields}).encode() + b"\n")
        assert answer["id"] == self.id
        return answer

    def act(self, action, screenshot=False, frames=None, **arguments):
        extra = {} if frames is None else {"frames": frames}
        return self.ask("act", name=action, arguments=arguments, screenshot=screenshot, **extra)

    def log(self):
        self.errors.seek(0)
        return self.errors.read().decode(errors="replace")

    def close(self):
        self.reader.close()
        self.socket.close()
        self.listener.close()
        try:
            return self.process.wait(10)
        finally:
            self.process.kill()
            self.errors.close()


@pytest.fixture
def start(bench):
    testers = []

    def go(way):
        testers.append(Line([DOTNET, str(bench), way]))
        return testers[-1]

    yield go
    for tester in testers:
        assert tester.close() == 0, "the game must quit when the line closes"


def picture(data: str) -> Image.Image:
    image = Image.open(io.BytesIO(base64.b64decode(data)))
    image.load()
    return image


def test_without_the_variable_nothing_happens(bench):
    environment = {name: value for name, value in os.environ.items() if not name.startswith("PLAYTESTER_")}
    done = subprocess.run([DOTNET, str(bench)], env=environment, capture_output=True, text=True, timeout=30)
    assert (done.returncode, done.stdout.strip()) == (0, "not playtested")


def test_nobody_answers(bench):
    environment = {**os.environ, "PLAYTESTER_ADDRESS": "127.0.0.1:9"}
    done = subprocess.run([DOTNET, str(bench)], env=environment, capture_output=True, text=True, timeout=30)
    assert "Cannot connect to the tester at 127.0.0.1:9" in done.stderr


def test_hello(start):
    hello = start("walker").hello
    assert (hello["op"], hello["protocol"], hello["token"]) == ("hello", "playtester/1", "a secret")
    assert (hello["game"], hello["version"], hello["engine"]) == ("Walker", "0.1", "bench 1")
    assert hello["can"] == ["reset", "seed", "screenshot", "frames", "state"]
    walk = hello["actions"][0]
    assert walk["arguments"] == {
        "type": "object",
        "properties": {
            "direction": {"type": "string", "description": "Where to", "enum": ["left", "right"]},
            "by": {"type": "integer", "description": "How far", "minimum": 1, "maximum": 500},
        },
        "required": ["direction", "by"],
    }
    assert "arguments" not in hello["actions"][1]
    assert "press" not in [action["name"] for action in hello["actions"]], (
        "a game with actions has no raw controls"
    )


def test_actions_of_the_game(start):
    game = start("walker")
    first = game.ask("reset", seed=7)
    assert first["ok"] and first["status"] == "playing"
    assert first["text"] == "You stand at 7. ü 🌱"
    assert first["events"] == ["a new day"]
    assert first["state"] == {"x": 7, "not_a_number": None, "list": [1, 2]}
    assert first["actions"] == ["walk", "rest", "break_it", "sulk", "leave", "jump"]
    walked = game.act("walk", direction="right", by=150)
    assert walked["text"].startswith("You stand at 157.")
    assert walked["time"] == pytest.approx(0.6, abs=0.05), "it runs until the walker stands"
    assert walked["actions"] == ["walk", "break_it", "leave", "jump"]
    assert game.act("rest") == {"id": 3, "ok": False, "error": "rest does not work now."}
    assert "actions" not in game.ask("observe")
    won = game.act("walk", direction="right", by=300)
    assert won["status"] == "won"
    assert game.act("walk", direction="left", by=1)["error"] == "The game has ended."
    assert game.ask("reset")["text"].startswith("You stand at 100.")


def test_time_stands_still(start):
    game = start("walker")
    game.ask("reset")
    assert game.act("rest")["time"] == pytest.approx(1.1, abs=0.04)
    assert game.act("sulk")["time"] == pytest.approx(3.1, abs=0.06), "an action that never ends is cut off"
    assert game.ask("observe")["time"] == game.ask("observe")["time"]


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"direction": "up", "by": 1}, "direction must be one of: left, right."),
        ({"direction": "left"}, "walk needs by."),
        ({"direction": "left", "by": 1.5}, "by must be a whole number."),
        ({"direction": "left", "by": "1"}, "by must be a number."),
        ({"direction": "left", "by": 0}, "by must be at least 1."),
        ({"direction": "left", "by": 501}, "by must be at most 500."),
        ({"direction": "left", "by": 13}, "There is a wall."),
    ],
)
def test_a_refusal_changes_nothing(start, arguments, error):
    game = start("walker")
    before = game.ask("observe")
    assert game.act("walk", **arguments) == {"id": 2, "ok": False, "error": error}
    after = game.ask("observe")
    assert {**before, "id": 0, "actions": 0} == {**after, "id": 0, "actions": 0}


def test_an_error_in_the_game_is_a_problem_and_not_the_end(start):
    game = start("walker")
    broken = game.act("break_it")
    assert not broken["ok"] and "a broken wheel" not in broken["error"]
    assert "a broken wheel" in broken["problems"][0] and "Program.cs" in broken["problems"][0]
    assert "problems" not in game.act("rest")


def test_messages_that_are_wrong(start):
    game = start("walker")
    assert game.send_raw(b"not json\n")["ok"] is False
    assert game.send_raw(b"[1]\r\n")["ok"] is False
    assert game.send_raw(b"[" * 5000 + b"\n")["ok"] is False
    assert game.ask("dance")["error"] == 'There is no op "dance".'
    assert game.act("fly")["error"] == 'There is no action "fly".'
    assert game.ask("act")["ok"] is False
    assert game.ask("act", name="walk", arguments=[1])["error"] == "The arguments must be an object."
    assert game.ask("observe", something_new={"a": [None, True, "\ud83c\udf31\n"]})["ok"]
    assert game.send_raw(b'{"id": 9.0, "op":\t"observe"}\r\n')["id"] == 9


def test_a_message_in_pieces_and_a_long_one(start):
    game = start("walker")
    game.socket.sendall(b'\n{"id": 1, "op": "obs')
    assert game.send_raw(b'erve"}\n')["ok"]
    assert game.ask("observe", filler="x" * 5_000_000)["ok"]


def test_quit(start):
    game = start("walker")
    assert game.ask("quit") == {"id": 1, "ok": True}
    assert game.process.wait(10) == 0


def test_a_player_who_quits_did_not_crash_the_game(start):
    game = start("walker")
    left = game.act("leave")
    assert (left["ok"], left["status"], left["events"]) == (True, "over", ["The game was closed."])
    assert game.process.wait(10) == 0


def about(answer):
    assert answer["ok"], answer
    return json.loads(answer["text"])


def test_controls_have_the_names_of_the_protocol(start):
    names = [action["name"] for action in start("plain").hello["actions"]]
    assert names == ["press", "click", "move_mouse", "look", "drag", "scroll", "type_text", "gamepad", "wait"]


def test_press(start):
    game = start("plain")
    x = about(game.ask("observe"))["x"]
    held = about(game.act("press", keys=["right", "space"], seconds=0.5))
    assert held["x"] - x == pytest.approx(50, abs=2)
    assert (held["jumps"], held["held"]) == (1, [])
    assert about(game.act("press", keys=["space"], seconds=0))["jumps"] == 2, (
        "even the shortest press is seen"
    )
    before = about(game.ask("observe"))
    for keys in ([], ["Space"], ["banana"], ["~"], [7]):
        assert game.act("press", keys=keys)["ok"] is False
    assert game.act("press", keys="space")["error"] == "keys must be a list."
    assert game.act("press", keys=["a"], seconds=11)["ok"] is False
    assert about(game.ask("observe")) == before


def test_mouse(start):
    game = start("plain")
    seen = game.act("click", x=639, y=359, screenshot=True)
    assert picture(seen["screenshot"]).size == (1280, 720)  # and the window is 1600 wide
    assert about(seen)["clicks"] == 1
    assert about(seen)["mouse"] == pytest.approx([799.4, 449.4], abs=0.5), (
        "the picture is smaller than the window"
    )
    assert about(game.act("click", x=0, y=0, double=True))["clicks"] == 3
    dragged = about(game.act("drag", x=0, y=0, to_x=1279, to_y=719))
    assert dragged["mouse"] == pytest.approx([1599.4, 899.4], abs=0.5)
    turned = about(game.act("look", right=-100, down=50))
    assert turned["mouse"] == pytest.approx([1499.4, 949.4], abs=0.5)
    scrolled = about(game.act("scroll", x=5, y=5, down=-3, right=2))
    assert (scrolled["down"], scrolled["right"]) == (-3, 2)
    assert "1280 pixels wide and 720 high" in game.act("click", x=1280, y=0)["error"]
    assert game.act("click", x=-1, y=0)["ok"] is False


def test_typing_and_gamepad(start):
    game = start("plain")
    typed = about(game.act("type_text", text="Hé 🌱!"))
    assert (typed["text"], typed["typed"]) == ("Hé 🌱!", 5)
    assert game.act("gamepad", buttons=["a"], left=[0, 1])["ok"]
    assert game.act("gamepad")["ok"] is False
    assert game.act("gamepad", left=[0, 2])["ok"] is False
    assert game.act("gamepad", buttons=["start", "banana"])["ok"] is False


def walker_in(image):
    return min(x for x in range(image.width) if image.getpixel((x, 300)) == (255, 0, 40))


def test_pictures(start):
    game = start("walker")
    assert "screenshot" not in game.ask("observe")
    image = picture(game.ask("observe", screenshot=True)["screenshot"])
    assert (image.size, image.mode) == ((1280, 720), "RGB")
    assert image.getpixel((80, 300)) == (255, 0, 40), "the walker is at 100 of 1600"
    red, _, blue = image.getpixel((900, 360))
    assert abs(red - 127) < 3 and blue == 40
    many = game.act("walk", direction="right", by=200, frames=4)
    assert len(many["frames"]) == 4
    # Where the walker is in each picture: it only ever goes to the right.
    places = [walker_in(picture(f)) for f in many["frames"]]
    assert places == sorted(places) and places[0] < places[-1]
    assert len(game.act("walk", direction="left", by=1, frames=4)["frames"]) <= 4


def test_a_game_that_draws_nothing(start):
    game = start("blind")
    assert game.hello["can"] == []
    assert "click" not in [action["name"] for action in game.hello["actions"]]
    seen = game.ask("observe", screenshot=True)
    assert seen["ok"] and "screenshot" not in seen


def test_a_game_that_never_looks_at_the_keyboard(start):
    game = start("deaf")
    assert "problems" not in game.act("wait", seconds=0.1)
    assert game.act("press", keys=["a"])["problems"] == ["The game never looked at the keyboard."]
    assert "problems" not in game.act("press", keys=["a"]), "once is enough"


def test_a_tester_that_does_not_accept_the_game(start):
    game = start("walker")
    game.socket.sendall(b'{"op": "refused", "error": "wrong token"}\n')
    assert game.process.wait(10) == 0
    assert "wrong token" in game.log()


def moves(**each):
    return {who: {"name": name} for who, name in each.items()}


def test_two_players_act_at_the_same_moment(start):
    game = start("duo")
    assert game.hello["players"] == ["red", "blue"]
    assert "together" in game.hello["can"]
    before = game.ask("observe", player="red")
    both = game.ask("act", together=moves(red="run", blue="run"), screenshot=True)
    red, blue = both["players"]["red"], both["players"]["blue"]
    assert red["text"] == blue["text"].replace("blue", "red") == "You are red at 50."
    assert red["time"] - before["time"] == pytest.approx(0.52, abs=0.03), "time passed once, not twice"
    assert picture(blue["screenshot"]).size == (1280, 720)
    longer = game.ask("act", together=moves(red="rest", blue="run"))["players"]
    assert longer["blue"]["time"] - red["time"] == pytest.approx(1, abs=0.03), "until the longest is done"
    assert (longer["red"]["status"], longer["blue"]["status"]) == ("lost", "won")


def test_two_players_with_the_same_key(start):
    game = start("duo")
    seen = game.ask("act", together=moves(red="both", blue="both"))["players"]["red"]
    assert seen["state"]["jumps"] == 1
    assert game.ask("act", player="red", name="both", arguments={})["state"]["jumps"] == 2, "it was released"


def test_one_who_cannot_does_not_stop_the_other(start):
    game = start("duo")
    each = game.ask("act", together=moves(red="run", blue="paint"))["players"]
    assert each["red"]["ok"] and each["blue"] == {"ok": False, "error": "paint does not work now."}
    clock = game.ask("observe", player="red")["state"]["clock"]
    nobody = game.ask("act", together=moves(red="fly", blue="paint"))
    assert nobody["ok"] and not nobody["players"]["red"]["ok"]
    assert game.ask("observe", player="red")["state"]["clock"] == clock
    assert game.ask("act", together=moves(green="run"))["ok"] is False
    assert game.ask("act", together={})["ok"] is False


def test_each_player_is_told_what_is_theirs(start):
    game = start("duo")
    assert "events" not in game.ask("act", player="red", name="paint", arguments={})
    assert game.ask("observe", player="blue")["events"] == ["red paints"]
    assert "events" not in game.ask("observe", player="blue")
    assert "red, blue" in game.ask("observe")["error"]
    assert game.ask("observe", player="green")["ok"] is False


def test_turns(start):
    game = start("turns")
    assert "together" not in game.hello["can"]
    assert game.ask("observe", player="blue")["turn"] == ["red"]
    assert game.ask("act", player="blue", name="move")["error"] == "It is not your turn."
    moved = game.ask("act", player="red", name="move")
    assert (moved["text"], moved["turn"]) == ("You are red at 10.", ["blue"])
    assert game.ask("act", player="blue", name="move")["turn"] == ["red"]
    assert game.ask("act", together=moves(red="move"))["ok"] is False
