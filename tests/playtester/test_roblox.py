"""The Roblox adapter without Roblox Studio, which runs on Windows and macOS only.

What `init` writes is tested everywhere. The Luau module runs for real in Lune, a free Luau runtime, against a
stand-in for Roblox's classes, over a real WebSocket. Rojo is asked too, where it is installed. Both are found
on the PATH, or in the variables LUNE and ROJO. Without them those tests are skipped.
"""

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import pytest

import playtester
from playtester import engines
from playtester.adapters import roblox
from playtester.wire import Listener

HERE = Path(__file__).parent / "roblox"
FILES = Path(roblox.__file__).parent / "files"
LUNE = os.environ.get("LUNE") or shutil.which("lune")
ROJO = os.environ.get("ROJO") or shutil.which("rojo")
lune = pytest.mark.skipif(LUNE is None, reason="needs Lune: https://github.com/lune-org/lune")
rojo = pytest.mark.skipif(ROJO is None, reason="needs Rojo: https://rojo.space")

USUAL = """{
  "name": "Coins",
  "tree": {
    "$className": "DataModel",

    "ServerScriptService": {
      "Server": { "$path": "src/server" }
    }
  }
}
"""


@pytest.fixture
def place(tmp_path):
    (tmp_path / "default.project.json").write_text(USUAL)
    (tmp_path / "src/server").mkdir(parents=True)
    (tmp_path / "src/server/main.server.luau").write_text("print('hi')\n")
    return tmp_path


def set_up(root):
    engine = engines.engine("roblox")
    for source, target in engine.copies(root):
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(source.read_bytes())
    for change in roblox.changes(root):
        (root / change.path).write_text(change.text)
    (root / "playtester.toml").write_text(engine.settings(root))


def test_one_line_is_added_to_the_project(place):
    (change,) = roblox.changes(place)
    added = '      "Playtester": { "$path": "Playtester" },\n'
    assert change.text == USUAL.replace('      "Server"', added + '      "Server"')
    set_up(place)
    assert roblox.changes(place) == []
    assert roblox.name(place) == "Coins"
    assert all(need.ok or need.optional for need in roblox.needs(place))


@pytest.mark.parametrize(
    "tree",
    [
        {"$className": "DataModel"},
        {"$className": "DataModel", "ServerScriptService": {}},
        {"$className": "DataModel", "ServerScriptService": {"$path": "src"}, "Workspace": {"$path": "map"}},
    ],
)
@pytest.mark.parametrize("indent", [None, 2])
def test_other_projects(tmp_path, tree, indent):
    values = {"name": "Coins", "tree": tree}
    (tmp_path / "default.project.json").write_text(json.dumps(values, indent=indent))
    assert roblox.find(tmp_path) == tmp_path
    (change,) = roblox.changes(tmp_path)
    after = json.loads(change.text)
    assert after["tree"]["ServerScriptService"].pop("Playtester") == {"$path": "Playtester"}
    assert after["tree"] == {"ServerScriptService": {}, **tree}


def test_a_project_with_comments_is_left_to_the_person(tmp_path):
    text = '{\n  // ours\n  "tree": { "ServerScriptService": {} }\n}'
    (tmp_path / "default.project.json").write_text(text)
    assert roblox.find(tmp_path) == tmp_path
    assert roblox.changes(tmp_path) == []
    assert '"$path": "Playtester"' in roblox.steps(tmp_path)[0]


def test_a_library_is_no_game(tmp_path):
    (tmp_path / "default.project.json").write_text('{"name": "lib", "tree": {"$path": "src"}}')
    assert roblox.find(tmp_path) is None


class Studio:
    """The module in the stand-in, connected to a real listener."""

    def __init__(self, kind, folder=FILES):
        self.listener = Listener()
        command = [LUNE, "run", str(HERE / "stand_in.luau"), str(folder), kind]
        command += [self.listener.address, self.listener.token]
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.connection = self.listener.wait(10)
        self.id = 0

    @property
    def hello(self):
        assert self.connection is not None, self.log()
        return self.connection.hello

    def ask(self, op, **more):
        self.id += 1
        return self.connection.ask({"id": self.id, "op": op, **more}, 15)

    def act(self, action, player=None, **arguments):
        who = {} if player is None else {"player": player}
        return self.ask("act", name=action, arguments=arguments, **who)

    def log(self):
        try:
            return self.process.communicate(timeout=10)[0]
        except subprocess.TimeoutExpired:
            self.process.kill()
            return self.process.communicate()[0] + "\n(did not end)"

    def close(self):
        if self.connection:
            self.connection.close()
        self.listener.close()
        self.process.kill()


@pytest.fixture
def studio():
    open_ones = []

    def go(kind, **more):
        open_ones.append(Studio(kind, **more))
        return open_ones[-1]

    yield go
    for one in open_ones:
        one.close()


@lune
def test_hello(studio):
    hello = studio("coins").hello
    assert (hello["game"], hello["engine"], hello["about"]) == ("Coins", "roblox", "Take the coin.")
    assert hello["real_time"] is True and "players" not in hello
    assert hello["can"] == ["reset", "seed", "state"]
    actions = {action["name"]: action for action in hello["actions"]}
    assert "arguments" not in actions["jump"]
    assert actions["buy"]["arguments"] == {
        "type": "object",
        "properties": {
            "thing": {"type": "string", "description": "What", "enum": ["sword", "boots"]},
            "many": {"type": "integer", "description": "How many", "minimum": 1, "maximum": 5},
        },
        "required": ["thing"],
    }


@lune
def test_walk_to_the_coin(studio):
    game = studio("coins")
    seen = game.ask("observe")
    assert seen["text"].splitlines() == [
        "You stand at x 0, y 3, z 0. y is up. Health 100 of 100.",
        "Coins: 0",
        "Near: Coin at x 10, y 3, z 5",
    ]
    assert seen["actions"] == ["walk_to", "jump", "wait", "buy", "break_it", "shout"]
    walked = game.act("walk_to", x=10, z=5)
    assert walked["ok"] and walked["status"] == "won" and "Coins: 1" in walked["text"]
    assert "x 10, y 3, z 5" in walked["text"].splitlines()[0], "it waits until the walk is over"
    assert walked["time"] - seen["time"] < 3
    assert walked["actions"] == ["walk_to"]
    assert game.act("walk_to", x=0, z=0)["error"] == "The game has ended."


@lune
def test_refusals_and_errors(studio):
    game = studio("coins")
    assert game.act("jump")["state"] == {"jumps": 1}
    assert game.act("buy", thing="boots") == {"id": 2, "ok": False, "error": "You need 10 coins."}
    assert game.act("buy", thing="sword", many=2)["events"] == ["somebody bought 2 sword"]
    for arguments, error in [
        ({}, "buy needs thing."),
        ({"thing": 1}, "thing must be a text."),
        ({"thing": "hat"}, "thing must be one of: sword, boots."),
        ({"thing": "sword", "many": 1.5}, "many must be a whole number."),
        ({"thing": "sword", "many": 6}, "many must be at most 5."),
    ]:
        assert game.act("buy", **arguments)["error"] == error
    assert game.act("fly")["error"] == 'There is no action "fly".'
    assert game.ask("dance")["error"] == 'There is no op "dance".'
    broken = game.act("break_it")
    assert (
        broken["ok"] is False and "wheel" not in broken["error"] and "a broken wheel" in broken["problems"][0]
    )
    assert game.act("shout")["problems"] == ["Workspace.Door:12: attempt to index nil"]
    assert game.ask("reset", seed=7)["events"] == ["a new day 7"]


@lune
def test_quit_and_a_tester_that_leaves(studio):
    game = studio("coins")
    assert game.ask("quit")["ok"]
    assert "test ended" in game.log()
    gone = studio("coins")
    gone.connection.close()
    assert "test ended" in gone.log()
    # Where Roblox does not let a script end the test, the person is told.
    stubborn = studio("stubborn")
    stubborn.connection.close()
    assert "press Stop" in stubborn.log()


@lune
def test_two_players_together(studio):
    game = studio("two")
    assert game.hello["players"] == ["player1", "player2"] and "together" in game.hello["can"]
    assert "account" not in json.dumps(game.hello), "account names are nobody's business"
    before = game.ask("observe", player="player1")["time"]
    both = game.ask(
        "act", together={p: {"name": "wait", "arguments": {"seconds": 1}} for p in ("player1", "player2")}
    )
    first, second = both["players"]["player1"], both["players"]["player2"]
    assert "x 0," in first["text"] and "x 4," in second["text"]
    assert first["time"] - before < 1.8, "time passes once"
    mixed = game.ask("act", together={"player1": {"name": "fly"}, "player2": {"name": "jump"}})["players"]
    assert not mixed["player1"]["ok"] and mixed["player2"]["ok"]
    assert game.act("buy", "player1", thing="sword")["events"] == ["somebody bought 1 sword"]
    assert game.ask("observe", player="player2")["events"] == ["somebody bought 1 sword"]
    assert game.ask("observe", player="player9")["ok"] is False


@lune
def test_turns(studio):
    game = studio("turns")
    assert "together" not in game.hello["can"]
    assert game.act("pass", "player2")["error"] == "It is not your turn."
    assert game.act("pass", "player1")["turn"] == ["player2"]


@lune
def test_the_address_may_come_from_the_command_bar(studio):
    assert studio("attributes").hello["game"] == "Coins"


@lune
def test_http_requests_must_be_allowed(studio):
    game = studio("forbidden")
    assert game.connection is None
    game.process.kill()
    assert "Allow HTTP Requests" in game.process.communicate()[0]


@lune
@pytest.mark.parametrize(("kind", "address"), [("live", ["127.0.0.1:9", "x"]), ("coins", [])])
def test_it_does_nothing_in_a_live_game_or_without_a_tester(kind, address):
    command = [LUNE, "run", str(HERE / "stand_in.luau"), str(FILES), kind, *address]
    done = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert done.stdout.strip() == "still there", done.stdout + done.stderr


@lune
def test_from_init_to_a_game(place, monkeypatch):
    """open_game waits, the address appears where Rojo looks, the maker's own file runs, and all is tidy."""
    monkeypatch.setattr("playtester.games.LISTEN_SECONDS", 20)
    set_up(place)
    connect = place / "Playtester" / "PlaytesterConnect.json"
    said, started = [], []

    def person():
        for _ in range(100):
            if connect.exists():
                where = json.loads(connect.read_text())
                command = [LUNE, "run", str(HERE / "stand_in.luau"), str(place / "Playtester"), "template"]
                started.append(subprocess.Popen([*command, where["address"], where["token"]]))
                return
            time.sleep(0.05)

    threading.Thread(target=person).start()
    with playtester.open_game(place, notice=said.append) as game:
        assert "press Play in Roblox Studio" in said[-1] and "{token}" not in said[-1]
        assert not connect.exists(), "the secret goes as soon as the game is there"
        assert game.info.real_time and [action.name for action in game.actions()] == [
            "walk_to",
            "jump",
            "wait",
        ]
        assert game.act("walk_to", {"x": 3, "z": 0}).ok
    assert started[0].wait(10) == 0


@rojo
def test_rojo_syncs_the_address_while_it_is_there(place):
    set_up(place)
    subprocess.run([ROJO, "build", str(place), "-o", str(place / "a.rbxlx")], check=True, capture_output=True)
    built = (place / "a.rbxlx").read_text()
    assert '<string name="Name">Playtester</string>' in built and ">PlaytesterConnect<" not in built
    with Listener() as spare:
        port = spare.address.rsplit(":", 1)[1]
    server = subprocess.Popen([ROJO, "serve", str(place), "--port", port], stdout=subprocess.DEVNULL)

    def there():
        def ask(path):
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api{path}", timeout=5) as answer:
                return json.load(answer)

        instances = ask("/read/" + ask("/rojo")["rootInstanceId"])["instances"].values()
        return "PlaytesterConnect" in {one["Name"] for one in instances}

    def becomes(wanted):
        for _ in range(60):
            try:
                if there() is wanted:
                    return True
            except OSError:
                pass  # it is still starting
            time.sleep(0.1)
        return False

    try:
        connect = place / "Playtester" / "PlaytesterConnect.json"
        assert becomes(False)
        for _ in range(2):
            connect.write_text('{"address": "127.0.0.1:9", "token": "x"}')
            assert becomes(True)
            connect.unlink()
            assert becomes(False)
    finally:
        server.kill()
        server.wait()
