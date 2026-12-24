"""One meaning for a program over TCP or a WebSocket and for an object, and what happens when one fails."""

import base64
import json
import os
import re
import socket
import struct
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

import playtester
from playtester import GameCrashed, GameHung, GameNotStarted, ProtocolError, UnknownAction
from playtester.examples.lantern import Lantern
from playtester.wire import BadMessage, ConnectionLost, Listener, NoAnswer

REPO = Path(__file__).parents[2]


@pytest.fixture
def open_program(tmp_path):
    """Writes a game that uses the adapter, starts it, and closes it at the end."""
    games = []

    def start(code: str, settings: str = "", **options):
        (tmp_path / "game.py").write_text(textwrap.dedent(code), encoding="utf-8")
        (tmp_path / "playtester.toml").write_text(
            f'[game]\ncommand = "python game.py"\nenv = {{ PYTHONPATH = {str(REPO)!r} }}\n{settings}',
            encoding="utf-8",
        )
        games.append(playtester.open_game(tmp_path, **options))
        return games[-1]

    yield start
    for game in games:
        game.close()


SERVE_LANTERN = """
    from playtester.adapters.python.playtester_adapter import serve
    from playtester.examples.lantern import Lantern
    serve(Lantern())
"""
TINY = """
    import os, sys, time
    from playtester.adapters.python.playtester_adapter import Refused, serve
    class Tiny:
        actions = [{"name": name} for name in ("step", "refuse", "bug", "exit", "hang")]
        count = 0
        def act(self, name, arguments):
            if name == "refuse": raise Refused("There is a wall.")
            if name == "bug": self.count += 1; {}["missing"]
            if name == "exit": print("the reactor is on fire", flush=True); os._exit(3)
            if name == "hang": time.sleep(60)
            self.count += 1
        def observe(self): return f"count {self.count}"
    serve(Tiny())
"""


def play(game) -> list:
    moves = [("move", {"direction": "up"}), ("listen", None), ("move", {"direction": "sideways"})]
    return [
        game.reset(seed=7, screenshot=True),
        *(game.act(name, arguments, screenshot=True) for name, arguments in moves),
        game.observe(),
    ]


def test_an_object_and_a_program_give_the_same_answers(open_program) -> None:
    program, thing = open_program(SERVE_LANTERN), playtester.open_game(Lantern)
    assert program.info == thing.info
    answers = play(program)
    assert answers == play(thing)
    assert answers[0].screenshot.startswith(b"\x89PNG") and answers[0].media_type == "image/png"
    assert not answers[3].ok and '"direction" must be one of' in answers[3].error
    assert answers[4].screenshot is None


def test_a_refusal_is_an_answer_and_a_wrong_name_is_an_error(open_program) -> None:
    game = open_program(TINY)
    refusal = game.act("refuse")
    assert (refusal.ok, refusal.error, refusal.status) == (False, "There is a wall.", "playing")
    with pytest.raises(UnknownAction, match=r"There is no action `stepp`\. The actions are: step, refuse"):
        game.act("stepp")
    assert game.act("step").text == "count 1"


def test_a_bug_in_the_game_is_reported_and_the_game_goes_on(open_program) -> None:
    game = open_program(TINY)
    seen = game.act("bug")
    assert seen.ok and seen.text == "count 1"
    assert "KeyError: 'missing'" in seen.problems[0]
    assert game.act("step").problems == ()


def test_a_crash_says_how_and_shows_the_log_and_reset_starts_again(open_program) -> None:
    game = open_program(TINY)
    game.act("step")
    with pytest.raises(GameCrashed, match="ended during `exit`, with exit code 3") as crash:
        game.act("exit")
    assert crash.value.exit_code == 3
    assert "the reactor is on fire" in crash.value.log
    with pytest.raises(GameCrashed, match="not running"):
        game.act("step")
    assert game.reset().text == "count 0"


def test_a_game_that_does_not_answer_is_ended(open_program) -> None:
    game = open_program(TINY, "answer_seconds = 0.5\n")
    with pytest.raises(GameHung, match=r"did not answer `hang` within 0\.5 seconds"):
        game.act("hang")
    assert game.reset().text == "count 0"


def test_a_game_that_cannot_reset_is_started_again(open_program) -> None:
    game = open_program(TINY)
    assert "reset" not in game.info.can
    game.act("step")
    assert game.reset().text == "count 0"


def test_close_from_another_thread_stops_a_call_that_hangs(open_program) -> None:
    game = open_program(TINY)
    threading.Timer(0.3, game.close).start()
    started = time.monotonic()
    with pytest.raises(GameCrashed):
        game.act("hang")
    assert time.monotonic() - started < 10
    game.close()


@pytest.mark.skipif(sys.platform == "win32", reason="reads processes as POSIX does")
def test_nothing_is_left_running(open_program, tmp_path) -> None:
    start_child = f"""
    import subprocess, sys
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    open({str(tmp_path / "child")!r}, "w").write(str(child.pid))
"""
    game = open_program(start_child + SERVE_LANTERN)
    child = int((tmp_path / "child").read_text())
    game.close()
    for _ in range(50):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        state = Path(f"/proc/{child}/stat")
        if state.exists() and state.read_text().rpartition(")")[2].split()[0] == "Z":
            return
        time.sleep(0.1)
    pytest.fail("the game's child still runs")


@pytest.mark.parametrize(
    ("code", "settings", "message"),
    [
        ("print('no licence found'); raise SystemExit(4)", "", "ended with exit code 4 before it connected"),
        ("import time; time.sleep(60)", "start_seconds = 0.5\n", "did not connect within 0.5 seconds"),
    ],
)
def test_a_game_that_never_connects(open_program, code: str, settings: str, message: str) -> None:
    with pytest.raises(GameNotStarted, match=message) as error:
        open_program(code, settings)
    assert error.value.fix
    if "licence" in code:
        assert error.value.log == "no licence found"


def test_a_missing_program_and_a_failed_prepare(tmp_path) -> None:
    settings = tmp_path / "playtester.toml"
    settings.write_text('[game]\ncommand = "moon-garden-3000"\n')
    with pytest.raises(GameNotStarted, match="moon-garden-3000"):
        playtester.open_game(tmp_path)
    settings.write_text(
        """[game]\ncommand = "python x.py"\n"""
        """prepare = ["python", "-c", "print('no compiler'); raise SystemExit(2)"]\n"""
    )
    with pytest.raises(GameNotStarted, match="`prepare` command ended with exit code 2") as error:
        playtester.open_game(tmp_path)
    assert error.value.log == "no compiler"


HELLO = {
    "op": "hello",
    "protocol": "playtester/1",
    "game": "Wire",
    "actions": [{"name": "go"}],
    "can": ["reset"],
}


class Raw:
    """A game written by hand, to say wrong things."""

    def __init__(self, listener: Listener, **changes) -> None:
        host, port = listener.address.split(":")
        self.socket = socket.create_connection((host, int(port)))
        self.lines = self.socket.makefile("rb")
        self.say({**HELLO, "token": listener.token, **changes})

    def say(self, message, end: bytes = b"\n") -> None:
        self.socket.sendall(json.dumps(message).encode() + end)

    def hear(self) -> dict:
        return json.loads(self.lines.readline())


@pytest.fixture
def pair():
    """A tester's game, and a function that answers its next request."""
    from playtester.session import ProtocolGame, Running

    with Listener() as listener:
        raw = Raw(listener)
        game = ProtocolGame(lambda seed=None: Running(listener.wait(5)), answer_seconds=1)

        def answer(*messages, call=lambda: game.act("go")):
            def reply():
                request = raw.hear()
                for message in messages:
                    raw.say({"id": request["id"], **message}, end=b"\r\n")

            thread = threading.Thread(target=reply)
            thread.start()
            try:
                return call()
            finally:
                thread.join()

        yield game, answer
        raw.socket.close()
        game.close()


@pytest.mark.parametrize(
    ("message", "fault"),
    [
        ({"ok": True}, '"status" must be one of "playing", "won", "lost", "over", but is null'),
        ({"status": "playing"}, '"ok" must be true or false'),
        ({"ok": False}, 'must say why in "error"'),
        ({"ok": True, "status": "playing", "text": 7}, '"text" must be a text, but is 7'),
        (
            {"ok": True, "status": "playing", "actions": ["fly"]},
            'names "fly", which the game has never described',
        ),
        ({"ok": True, "status": "playing", "screenshot": "data:image/png;base64,AA"}, "base64 alone"),
        ({"ok": True, "status": "playing", "screenshot": "R0lGODlh"}, "neither a PNG nor a JPEG"),
        ({"id": 99, "ok": True, "status": "playing"}, 'the answer to request 1 has "id": 99'),
    ],
)
def test_a_wrong_answer_is_explained(pair, message: dict, fault: str) -> None:
    _, answer = pair
    with pytest.raises(ProtocolError) as error:
        answer(message)
    assert fault in str(error.value)


def test_null_unknown_fields_busy_and_late_answers_are_fine(pair) -> None:
    _, answer = pair
    late = {"id": 0, "ok": True, "status": "won"}
    good = {
        "ok": True,
        "status": "playing",
        "text": "hi",
        "state": None,
        "events": None,
        "mood": 5,
        "time": 2,
    }
    seen = answer(late, {"busy": True}, good)
    assert (seen.text, seen.time, seen.state) == ("hi", 2.0, None)


def test_actions_change_until_the_next_reset(pair) -> None:
    game, answer = pair
    buy = {"name": "buy", "description": "Buy a lamp"}
    answer({"ok": True, "status": "playing", "actions": [buy]})
    assert [action.name for action in game.actions()] == ["buy"]
    assert "`go` is not possible now. Possible now: buy." in game.act("go").error
    seen = answer({"ok": True, "status": "playing", "actions": ["go", "buy"]}, call=lambda: game.act("buy"))
    assert [action.name for action in seen.actions] == ["go", "buy"]
    answer({"ok": True, "status": "playing"}, call=game.reset)
    assert [action.name for action in game.actions()] == ["go"]


def test_a_program_without_the_token_is_turned_away() -> None:
    with Listener() as listener:
        stranger = Raw(listener, token="guess")
        assert "PLAYTESTER_TOKEN" in stranger.hear()["error"]
        assert stranger.lines.read() == b""
        silent = socket.create_connection(tuple(listener.address.split(":")))
        Raw(listener)
        connection = listener.wait(5)
        assert connection is not None and connection.hello["game"] == "Wire"
        connection.close()
        silent.close()


def _frame(data: bytes, kind: int = 1, *, last: bool = True) -> bytes:
    mask = b"\x11\x22\x33\x44"
    size = len(data)
    head = struct.pack(">B", kind | (128 if last else 0))
    head += (
        struct.pack(">BH", 128 | 126, size)
        if 125 < size < 65536
        else (struct.pack(">B", 128 | size) if size < 126 else struct.pack(">BQ", 128 | 127, size))
    )
    return head + mask + bytes(byte ^ mask[i % 4] for i, byte in enumerate(data))


def _open_websocket(listener: Listener, token: str) -> socket.socket:
    raw = socket.create_connection(tuple(listener.address.split(":")))
    raw.sendall(
        f"GET /{token} HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
        "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
    )
    return raw


def test_a_websocket_on_the_same_port() -> None:
    with Listener() as listener:
        raw = _open_websocket(listener, listener.token)
        assert b"s3pPLMBiTxaQ9kYGzzhZRbK+xOo=" in raw.recv(4096)
        hello = json.dumps(HELLO).encode()
        raw.sendall(_frame(hello[:10], last=False) + _frame(b"ping", 9) + _frame(hello[10:], 0))
        connection = listener.wait(5)
        assert connection is not None and connection.is_websocket and connection.hello == HELLO
        assert raw.recv(6) == b"\x8a\x04ping"
        picture = base64.b64encode(os.urandom(300_000)).decode()
        raw.sendall(_frame(json.dumps({"id": 1, "ok": True, "x": picture}).encode()))
        assert connection.ask({"id": 1, "op": "observe"}, 5)["x"] == picture
        connection.close()
        raw.close()


def test_a_websocket_without_the_token_is_turned_away() -> None:
    with Listener() as listener:
        raw = _open_websocket(listener, "guess")
        assert raw.recv(4096).startswith(b"HTTP/1.1 403")
        assert listener.wait(0.3) is None
        raw.close()


@pytest.mark.parametrize(("text", "listen"), [('command = "unused"', True), ("by_hand = true", False)])
def test_a_game_started_by_hand(tmp_path, text: str, listen: bool) -> None:
    (tmp_path / "playtester.toml").write_text(f"[game]\n{text}\n")

    def editor() -> None:
        file = tmp_path / ".playtester" / "connect.json"
        while not (file.exists() and file.read_text()):
            time.sleep(0.02)
        if os.name == "posix":
            assert file.stat().st_mode & 0o077 == 0
        found = json.loads(file.read_text())
        raw = socket.create_connection(tuple(found["address"].split(":")))
        raw.sendall(json.dumps({**HELLO, "token": found["token"]}).encode() + b"\n")
        raw.recv(100)
        raw.close()

    thread = threading.Thread(target=editor)
    thread.start()
    said: list[str] = []
    game = playtester.open_game(tmp_path, listen=listen, notice=said.append)
    assert game.info.name == "Wire" and "start your game" in said[0]
    assert not (tmp_path / ".playtester" / "connect.json").exists()
    game.close()
    thread.join()


def test_an_object_can_offer_an_action_later() -> None:
    class Shop:
        actions = ({"name": "enter"},)
        did = ""

        def act(self, name, arguments):
            self.did = name

        def observe(self):
            return {"text": self.did, "actions": [{"name": "buy"}] if self.did == "enter" else ["enter"]}

    with playtester.open_game(Shop) as game:
        game.act("enter")
        assert game.act("buy").text == "buy"
        assert not game.act("buy").ok


def test_the_settings_can_name_the_game_and_say_what_it_is_about(open_program) -> None:
    info = open_program(SERVE_LANTERN, 'name = "Deep Cave"\n').info
    assert info.name == "Deep Cave" and info.about.startswith("You are in a dark cave")


def test_an_observation_prints_only_what_is_there() -> None:
    with playtester.open_game(Lantern) as game:
        assert repr(game.act("move")) == (
            "Observation(status='playing', ok=False, error='\"direction\" is missing.')"
        )
        # not every system packs a picture equally small
        assert re.search(r"screenshot=<PNG, \d KB>", repr(game.reset(screenshot=True)))


def test_an_error_shows_the_lines_of_the_game_and_not_ours() -> None:
    class Unfinished:
        actions = ({"name": "go"},)

        def act(self, name, arguments):
            pass

        def observe(self):
            raise NotImplementedError("say what a player sees")

    with playtester.open_game(Unfinished) as game, pytest.raises(GameCrashed) as crash:
        game.observe()
    assert "say what a player sees" in str(crash.value) and __file__ in str(crash.value)
    assert "playtester_adapter.py" not in str(crash.value)


class Two:
    """Two players who take turns."""

    players = ("red", "blue")
    actions = ({"name": "pass"},)

    def __init__(self) -> None:
        self.now = 0

    def act(self, name, arguments, player):
        if player != self.players[self.now]:
            raise playtester.Refused("It is not your turn.")
        self.now = 1 - self.now

    def observe(self, player):
        return {"text": f"You are {player}", "turn": [self.players[self.now]]}


def test_several_players() -> None:
    with playtester.open_game(Two) as game:
        assert game.reset().text == "You are red"
        assert game.act("pass", player="blue").error == "It is not your turn."
        assert game.act("pass", player="red").turn == ("blue",)
        with pytest.raises(ValueError, match="Say which one: red, blue"):
            game.act("pass")


class Rowers(Two):
    """Two who row at the same time. The boat goes straight only if both pull."""

    actions = ({"name": "pull"}, {"name": "rest"})
    strokes = 0
    at = 0

    def act(self, name, arguments, player):
        self.act_together({player: (name, arguments)})

    def act_together(self, moves):
        self.strokes += 1
        pulls = [name == "pull" for name, _ in moves.values()]
        self.at += pulls == [True, True]

    def observe(self, player):
        status = {"red": "won", "blue": "lost"}[player] if self.at >= 2 else "playing"
        return {"text": f"{player}: {self.at} after {self.strokes}", "status": status}


class Colours(Two):
    """Both can paint, and each has colours of their own."""

    def __init__(self) -> None:
        self.painted = []

    def act(self, name, arguments, player):
        self.painted.append((player, arguments["colour"]))

    def observe(self, player):
        choices = {"red": ["pink", "ruby"], "blue": ["navy", "sky"]}[player]
        properties = {"colour": {"type": "string", "enum": choices}}
        paint = {"type": "object", "properties": properties, "required": ["colour"]}
        return {"text": str(self.painted), "actions": [{"name": "paint", "arguments": paint}]}


def test_two_players_have_an_action_of_the_same_name_with_choices_of_their_own() -> None:
    with playtester.open_game(Colours) as game:
        for player in ("red", "blue"):  # blue comes last, and must not decide for red
            game.observe(player=player)
        assert game.act("paint", {"colour": "ruby"}, player="red").ok
        assert game.act("paint", {"colour": "navy"}, player="blue").ok
        assert "pink" in game.act("paint", {"colour": "navy"}, player="red").error


def test_players_who_act_at_the_same_moment() -> None:
    pull, rest = ("pull", {}), ("rest", {})
    with playtester.open_game(Rowers) as game:
        assert game.act_together({"red": pull, "blue": rest})["blue"].text == "blue: 0 after 1"
        seen = game.act_together({"red": pull, "blue": ("pull", {"hard": True})})
        assert seen["red"].ok and "no argument" in seen["blue"].error
        game.act_together({"red": pull, "blue": pull})
        seen = game.act_together({"red": pull, "blue": pull})
        assert [seen[player].status for player in ("red", "blue")] == ["won", "lost"]
    with playtester.open_game(Two) as game:
        seen = game.act_together({"red": ("pass", {}), "blue": ("pass", {})})
        assert seen["red"].ok and seen["blue"].ok


@pytest.mark.parametrize("failure", [ConnectionLost, NoAnswer, BadMessage])
def test_a_closed_game_fails_in_one_way_wherever_the_call_was(failure: type[Exception]) -> None:
    from playtester.session import ProtocolGame, Running

    class Link:
        hello = HELLO

        def ask(self, request, seconds):
            if request["op"] == "act":
                game.close()
            raise failure

        def close(self) -> None:
            pass

    game = ProtocolGame(lambda seed=None: Running(Link()))
    with pytest.raises(GameCrashed, match="has been closed"):
        game.act("go")


def test_a_program_may_connect_first_and_load_then(open_program) -> None:
    slow = """
        import os, socket, time
        host, port = os.environ["PLAYTESTER_ADDRESS"].split(":")
        link = socket.create_connection((host, int(port)))
        time.sleep(60)
    """
    with pytest.raises(GameNotStarted, match="did not say hello within 1 seconds") as error:
        open_program(slow, "start_seconds = 1\n")
    assert "raise start_seconds" in error.value.fix
