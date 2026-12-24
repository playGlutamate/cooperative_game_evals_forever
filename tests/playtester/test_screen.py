"""The screen driver: programs and web pages that nobody changed. It skips what has no Xvfb or browser."""

import base64
import json
import re
import shutil
import sys
import time
from pathlib import Path

import pytest

import playtester
from playtester import wire
from playtester.messages import argument_fault
from playtester.screen.actions import Refused, offered, steps_for
from playtester.screen.body import CannotStart, Ended
from playtester.screen.browser import Page
from playtester.screen.devtools import find_browser
from playtester.screen.files import FileServer
from playtester.screen.game import ScreenGame
from playtester.screen.picture import Picture, PngPicture
from playtester.screen.program import Program, clock_library

HERE = Path(__file__).parent
SIZE = (640, 360)
needs_display = pytest.mark.skipif(shutil.which("Xvfb") is None, reason="Xvfb is not installed")
needs_clock = pytest.mark.skipif(
    not sys.platform.startswith("linux") or clock_library() is None, reason="there is no C compiler"
)
needs_browser = pytest.mark.skipif(find_browser() is None, reason="no Chrome, Edge or Chromium was found")


def act(game, name, **arguments):
    return game.answer({"op": "act", "name": name, "arguments": arguments, "screenshot": True})


# ---- what the player asks for ----


@pytest.mark.parametrize(
    ("name", "arguments", "words"),
    [
        ("press", {"keys": ["hyperspace"]}, "no key 'hyperspace'"),
        ("press", {"keys": []}, "needs `keys`"),
        ("press", {"keys": ["a"], "seconds": 11}, "from 0 to 10"),
        ("press", {"key": "a"}, "does not know `key`"),
        ("click", {"x": 640, "y": 10}, "from 0 to 639"),
        ("click", {"x": 1, "y": 1, "button": "fourth"}, "must be one of left, right, middle"),
        ("look", {}, "needs `right`, `down` or both"),
        ("type_text", {"text": "a\x1b"}, "letters only"),
        ("gamepad", {"buttons": ["z"]}, "no button 'z'"),
        ("gamepad", {"left": [2, 0]}, "from -1 to 1"),
        ("wait", {}, "needs `seconds`"),
        ("do", {"steps": [{"action": "wait", "seconds": 1}, {"action": "fly"}]}, "Step 2 needs `action`"),
        ("do", {"steps": [{"action": "press", "keys": ["?!"]}]}, "Step 1: There is no key"),
        ("do", {"steps": [{"action": "wait", "seconds": 40}] * 2}, "more than 60 seconds"),
        ("fly", {}, "no action 'fly'"),
    ],
)
def test_a_senseless_action_is_refused_in_words(name, arguments, words):
    with pytest.raises(Refused, match=words.replace("(", r"\(")):
        steps_for(name, arguments, SIZE, gamepad=True)


def test_every_offered_action_is_understood():
    examples = {
        "press": {"keys": ["ArrowRight", "Space"], "seconds": 1},
        "click": {"x": 1, "y": 2.0, "double": True},
        "move_mouse": {"x": 0, "y": 0},
        "look": {"right": -50},
        "drag": {"x": 1, "y": 1, "to_x": 9, "to_y": 9},
        "scroll": {"x": 1, "y": 1, "down": 2},
        "type_text": {"text": "Hé!\n"},
        "gamepad": {"buttons": ["a"], "left": [0, 1]},
        "wait": {"seconds": 0},
        "do": {"steps": [{"action": "hold", "keys": ["right"]}, {"action": "press", "keys": ["space"]}]},
    }
    names = [action["name"] for action in offered(SIZE, gamepad=True)]
    assert sorted(names) == sorted(examples)
    assert "gamepad" not in [action["name"] for action in offered(SIZE, gamepad=False)]
    for name in names:
        assert steps_for(name, examples[name], SIZE, gamepad=True)


def test_keys_that_are_still_held_are_let_go_at_the_end():
    class Hands:
        log: list[str] = []  # noqa: RUF012

        def key(self, name, *, down):
            self.log.append(f"{name} {'down' if down else 'up'}")

    steps = [{"action": "hold", "keys": ["right"]}, {"action": "press", "keys": ["space"], "seconds": 0.2}]
    for step in steps_for("do", {"steps": steps}, SIZE, gamepad=False):
        step.do(Hands())
    assert Hands.log == ["right down", "space down", "space up", "right up"]


# ---- pictures ----


def test_pictures_tell_what_changed():
    blank = Picture(64, 64, bytes(64 * 64 * 4))
    spot = bytearray(blank.pixels)
    spot[4 * (64 * 20 + 20)] = 255
    other = Picture(64, 64, bytes(spot))
    assert blank.is_blank() and not other.is_blank()
    assert blank.changed(blank) == 0 and blank.changed(other) == 1 / 16
    one, two = PngPicture(blank.png()), PngPicture(other.png())
    assert one.is_blank() and not two.is_blank()
    assert one.changed(PngPicture(blank.png())) == 0 and 0 < one.changed(two) <= 2 / 16


def test_a_png_is_right_in_the_eyes_of_others():
    image = pytest.importorskip("PIL.Image")
    from io import BytesIO

    pixels = bytes(value for point in range(32 * 32) for value in (point % 256, 7, 200, 0))
    for kind in ("png", "jpeg"):
        opened = image.open(BytesIO(Picture(32, 32, pixels).packed(kind))).convert("RGB")
        assert opened.size == (32, 32)
        assert abs(opened.getpixel((9, 0))[0] - 200) < 12


# ---- programs ----


@pytest.fixture
def program():
    started = []

    def start(*words, **options):
        body = Program(
            [sys.executable, str(HERE / "screen_program.py"), *words],
            **{"folder": HERE, "size": SIZE, **options},
        )
        started.append(body)
        game = ScreenGame(body, size=SIZE, picture="png")
        game.start()
        return game, body

    yield start
    for body in started:
        body.close()


@needs_display
def test_a_picture_shows_the_window_and_not_the_empty_screen(program):
    game, body = program("still", size=(1000, 700))
    act(game, "click", x=300, y=200)
    shot = body.shot()
    assert (shot.width, shot.height) == SIZE
    at = (200 * SIZE[0] + 300) * 4
    assert shot.pixels[at : at + 3] == b"\x00\xff\x00"


def square(shot):
    """Where the white square is, from the left."""
    line = shot.pixels[SIZE[0] * 4 * 110 : SIZE[0] * 4 * 111]
    return next(at for at in range(SIZE[0]) if line[at * 4 : at * 4 + 3] == b"\xff\xff\xff")


@needs_display
@needs_clock
def test_a_program_stands_still_between_two_actions(program):
    game, body = program()
    before = body.shot()
    time.sleep(1.5)
    assert body.shot().changed(before) == 0
    answer = act(game, "wait", seconds=0.5)
    # 100 pixels for each second of its own clock. The pause of 1.5 seconds must not show.
    assert 45 <= (square(body.shot()) - square(before)) % SIZE[0] <= 85
    assert "The picture moves by itself." in answer["text"]
    assert answer["status"] == "playing"


@needs_display
@needs_clock
def test_a_slow_clock_makes_the_game_slow(program):
    game, body = program(speed=0.25)
    before, began = square(body.shot()), time.monotonic()
    act(game, "wait", seconds=0.5)
    assert time.monotonic() - began > 2
    assert 45 <= (square(body.shot()) - before) % SIZE[0] <= 75


@needs_display
@needs_clock
def test_keys_and_mouse_reach_a_program(program, capfd):
    game, body = program("still")
    act(game, "press", keys=["j"], seconds=0.5)
    lines = [line.split() for line in capfd.readouterr().out.splitlines()]
    assert [line[:2] for line in lines] == [["down", "j"], ["up", "j"]]
    assert 0.45 <= float(lines[1][2]) - float(lines[0][2]) <= 0.7
    act(game, "click", x=300, y=200)
    at = (200 * SIZE[0] + 300) * 4
    assert body.shot().pixels[at : at + 3] == b"\x00\xff\x00"


@needs_display
def test_pictures_on_the_way_show_what_the_last_one_hides(program):
    game, _ = program("still")
    answer = game.answer(
        {"op": "act", "name": "press", "arguments": {"keys": ["j"], "seconds": 0.5}, "frames": 3}
    )
    assert len(answer["frames"]) == 3
    image = pytest.importorskip("PIL.Image")
    from io import BytesIO

    middle = image.open(BytesIO(base64.b64decode(answer["frames"][1]))).convert("RGB")
    assert middle.getpixel((400, 300)) == (0xAA, 0, 0)


@needs_display
def test_a_crash_is_reported_with_its_signal_and_a_reset_starts_anew(program):
    game, _ = program()
    with pytest.raises(Ended, match="SIGSEGV") as end:
        act(game, "press", keys=["c"], seconds=1)
    assert end.value.code == -11
    assert game.answer({"op": "reset"})["status"] == "playing"


@needs_display
def test_a_program_that_ends_well_is_over(program):
    game, _ = program()
    assert act(game, "press", keys=["q"], seconds=1)["status"] == "over"
    assert act(game, "wait", seconds=1)["ok"] is False
    assert game.answer({"op": "reset"})["status"] == "playing"


@needs_display
def test_a_program_that_hangs_is_reported_once(program):
    game, body = program()
    if not body._display.counts_frames:
        pytest.skip("libXdamage is not installed")
    act(game, "press", keys=["h"])
    answer = act(game, "press", keys=["j"], seconds=5)
    assert "seems to hang" in answer["problems"][0]
    assert any("It may hang" in event for event in answer["events"])
    assert "problems" not in act(game, "press", keys=["j"], seconds=1)


@needs_display
def test_a_program_without_a_window_is_explained():
    body = Program(
        [sys.executable, "-c", "import time; time.sleep(60)"], folder=HERE, size=SIZE, start_seconds=1
    )
    with pytest.raises(CannotStart, match="opened no window"):
        body.start()
    body.close()


# ---- web pages ----


@pytest.fixture(scope="module")
def shared_page():
    body = Page("screen_page.html", folder=HERE, size=SIZE)
    yield body
    body.close()


@pytest.fixture
def page(shared_page):
    game = ScreenGame(shared_page, size=SIZE)
    game.start()
    return game, shared_page


def seen(body):
    code = "JSON.stringify({...seen, now: performance.now() - seen.start, wall: Date.now() - seen.date})"
    result = body._ask("Runtime.evaluate", {"expression": code})["result"]
    return json.loads(result["value"])


@needs_browser
def test_a_page_stands_still_between_two_actions(page, monkeypatch):
    game, body = page
    # A slow machine gets fewer pictures for the same time, on purpose. Here we count every one of them.
    monkeypatch.setattr(body, "_measure", lambda cost: None)
    monkeypatch.setattr(body, "_step", 1)
    before, picture = seen(body), body.shot()
    time.sleep(1)
    assert body.shot().changed(picture) == 0
    assert "The picture moves by itself." in act(game, "wait", seconds=1)["text"]
    after = seen(body)
    assert after["frames"] - before["frames"] in range(65, 68)  # one second, and 0.1 to see whether it moves
    assert after["timers"] - before["timers"] in range(10, 13)
    assert 1090 <= after["now"] - before["now"] <= 1130
    assert 1090 <= after["wall"] - before["wall"] <= 1130


@needs_browser
def test_keys_mouse_and_gamepad_reach_a_page(page):
    game, body = page
    act(game, "press", keys=["j"], seconds=1)
    assert seen(body)["pressed"] == 1
    assert 9 <= seen(body)["repeats"] <= 11  # as a keyboard does: after half a second, twenty times a second
    act(game, "type_text", text="Hi, é!")
    assert seen(body)["text"].endswith("Hi, é!")
    act(game, "look", right=-1000)  # further than the page is wide
    assert seen(body)["moved"] == -1000
    act(game, "gamepad", buttons=["a"], left=[0, 1])
    assert (seen(body)["pad"], seen(body)["stick"]) == (1, -1)


@needs_browser
def test_a_page_that_catches_the_mouse_can_be_turned_around():
    server = FileServer(HERE)
    body = Page(f"{server.address}/screen_page.html?lock", folder=HERE, size=SIZE)
    game = ScreenGame(body, size=SIZE)
    try:
        game.start()
        act(game, "click", x=300, y=100)
        assert seen(body)["locked"]
        before = seen(body)["moved"]
        act(game, "look", right=1000, down=100)
        assert seen(body)["moved"] - before == 1000
    finally:
        body.close()
        server.close()


@needs_browser
def test_errors_and_boxes_of_a_page_are_told(page):
    game, _ = page
    answer = act(game, "press", keys=["e"])
    assert "undefinedFunction is not defined" in answer["problems"][0]
    answer = act(game, "press", keys=["a"])
    assert answer["events"] == ["The page said in a box: 'Really?'. It was answered with OK."]


@needs_browser
def test_a_page_that_hangs_is_reported(monkeypatch):
    monkeypatch.setattr("playtester.screen.browser._ANSWER", 2.0)
    body = Page("screen_page.html", folder=HERE, size=SIZE)
    game = ScreenGame(body, size=SIZE)
    try:
        game.start()
        with pytest.raises(Ended, match="hangs"):
            act(game, "press", keys=["h"])
    finally:
        body.close()


@needs_browser
def test_a_websocket_does_as_well_as_a_pipe():
    body = Page("screen_page.html", folder=HERE, size=SIZE, websocket=True)
    game = ScreenGame(body, size=SIZE)
    try:
        game.start()
        assert act(game, "type_text", text="ok")["ok"]
        assert seen(body)["text"] == "ok"
    finally:
        body.close()


@pytest.fixture(params=["[1:FATAL:zygote.cc(1)] No usable sandbox!", "#5 content::ZygoteHostImpl::Init()"])
def broken_browser(tmp_path, request):
    """As an unpacked Chromium behaves on Ubuntu 24.04."""
    path = tmp_path / "chromium"
    noise = "echo noise; " * 500
    path.write_text(f"#!/bin/sh\necho '{request.param}' >&2\n{noise}\nexit 1\n")
    path.chmod(0o755)
    return str(path)


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script")
@pytest.mark.parametrize("websocket", [False, True])
def test_a_browser_that_does_not_start_says_why(broken_browser, monkeypatch, websocket):
    monkeypatch.setenv("PLAYTESTER_BROWSER", broken_browser)
    body = Page("screen_page.html", folder=HERE, size=SIZE, websocket=websocket)
    with pytest.raises(CannotStart, match=r"(No usable sandbox!|ZygoteHostImpl)(.|\n)*Install Google Chrome"):
        body.start()
    body.close()


@needs_browser
def test_the_next_browser_is_taken_if_one_does_not_start(broken_browser, monkeypatch):
    monkeypatch.setattr("playtester.screen.browser.browsers", lambda: [broken_browser, find_browser()])
    body = Page("screen_page.html", folder=HERE, size=SIZE)
    try:
        body.start()
        assert not body.shot().is_blank()
    finally:
        body.close()


@needs_browser
def test_a_page_that_is_not_there_is_explained():
    body = Page("http://127.0.0.1:9/", folder=HERE, size=SIZE)
    with pytest.raises(CannotStart, match="cannot be opened"):
        body.start()
    body.close()
    with pytest.raises(CannotStart, match="There is no page"):
        Page("nowhere", folder=HERE).start()


def test_packed_files_of_a_unity_build_are_served_as_what_they_are(tmp_path):
    import urllib.request

    (tmp_path / "game.wasm.br").write_bytes(b"packed")
    server = FileServer(tmp_path)
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{server.address}/game.wasm.br") as answer:
            headers = answer.headers
        assert headers["Content-Encoding"] == "br"
        assert headers["Content-Type"] == "application/wasm"
        assert headers["Cross-Origin-Opener-Policy"] == "same-origin"
    finally:
        server.close()


def test_the_example_in_the_description_of_do_is_accepted() -> None:
    """A model copies it. Once every step with `keys` was refused before it reached the game."""
    [do] = [one for one in offered((1280, 720), gamepad=False) if one["name"] == "do"]
    steps = json.loads(re.search(r"\[\{.*\}\]", do["description"])[0])
    assert argument_fault(do["arguments"], {"steps": steps}, "do") is None


def test_a_slow_machine_gets_fewer_pictures_for_the_same_time():
    body = Page("game.html")
    for _ in range(30):
        body._measure(0.2)
    assert body.measures()["frames_per_second"] == 20
    for _ in range(30):
        body._measure(0.01)
    assert body.measures()["frames_per_second"] == 60


@needs_browser
def test_a_page_may_take_longer_to_start_than_a_program_has_to_say_hello(tmp_path, monkeypatch):
    monkeypatch.setattr(wire, "HELLO_PATIENCE", 0.5)
    (tmp_path / "index.html").write_text(
        "<p>Slow</p><script>const e = Date.now() + 1500; while (Date.now() < e);</script>"
    )
    (tmp_path / "playtester.toml").write_text(
        '[game]\nurl = "index.html"\nway = "screen"\n[container]\nuse = "none"\n'
    )
    with playtester.open_game(tmp_path) as game:
        assert "Slow" in game.reset().text
