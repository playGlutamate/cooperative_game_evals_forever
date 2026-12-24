"""Games made with Pygame, played without a change to them: ours, and one that comes with Pygame."""

import os
import re
import shutil
import sys
import textwrap
from pathlib import Path

import pytest

import playtester
from playtester.conformance import Mark, examine
from playtester.engines import engine
from playtester.settings import load_settings

pytest.importorskip("pygame")
STARFALL = Path(playtester.__file__).parent / "examples" / "starfall.py"


@pytest.fixture
def open_pygame(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    games = []

    def start(command: str, code: str = ""):
        (tmp_path / "game.py").write_text(textwrap.dedent(code), encoding="utf-8")
        text = f'[game]\nengine = "pygame"\ncommand = "{command}"\nanswer_seconds = 20\n'
        (tmp_path / "playtester.toml").write_text(text, encoding="utf-8")
        games.append(playtester.open_game(tmp_path))
        return games[-1]

    yield start
    for game in games:
        game.close()


def catch(game, seed: int):
    """Plays Starfall as a person would: go under the lowest star."""
    seen = game.reset(seed=seed)
    news = []
    while seen.status == "playing":
        basket = float(re.search(r"Basket at x=(\d+)", seen.text)[1])
        stars = [(float(y), float(x)) for x, y in re.findall(r"x=(\d+) y=(\d+)", seen.text)]
        away = max(stars)[1] - basket if stars else 0
        seen = (
            game.act("wait", {"seconds": 0.1})
            if abs(away) < 30
            else game.act("left" if away < 0 else "right")
        )
        news += seen.events
    return seen, news


def test_starfall_can_be_won_and_the_same_dice_give_the_same_game(open_pygame, tmp_path) -> None:
    shutil.copy(STARFALL, tmp_path / "starfall.py")
    game = open_pygame("python3 starfall.py")
    assert game.info.name == "Starfall" and "Catch 10 stars" in game.info.about
    first, news = catch(game, seed=7)
    assert first.status == "won" and news.count("You caught a star.") == 10
    assert not game.act("left").ok
    assert catch(game, seed=7) == (first, news)
    assert catch(game, seed=8)[0].time != first.time


def test_a_game_that_nobody_changed(open_pygame) -> None:
    """Aliens comes with Pygame. The tank stands in the middle and is driven to the left."""
    from io import BytesIO

    from PIL import Image, ImageChops

    game = open_pygame("python3 -m pygame.examples.aliens")
    before = game.act("wait", {"seconds": 0.5}, screenshot=True)
    after = game.act("press", {"keys": ["ArrowLeft"], "seconds": 1}, screenshot=True, frames=4)
    assert after.time - before.time == pytest.approx(1, abs=0.1)
    assert len(after.frames) == 4 and len(set(after.frames)) > 1
    tank = (270, 415, 370, 480)
    pictures = [Image.open(BytesIO(seen.screenshot)).convert("RGB").crop(tank) for seen in (before, after)]
    assert ImageChops.difference(*pictures).getbbox() is not None


ECHO = """
    import sys, time, pygame
    pygame.init()
    screen = pygame.display.set_mode((1600, 900))
    pygame.time.set_timer(pygame.USEREVENT, 250)
    log, ticks, started = [], 0, time.time()
    import playtester_pygame
    def observe(): return {"text": " ".join(log), "events": [f"{ticks} {time.time() - started:.1f}"]}
    playtester_pygame.connect(observe=observe)
    while True:
        event = pygame.event.wait()
        if event.type == pygame.QUIT: break
        if event.type == pygame.USEREVENT: ticks += 1
        if event.type == pygame.KEYDOWN:
            log.append(f"+{pygame.key.name(event.key)}{pygame.key.get_pressed()[event.key]:d}")
            if event.key == pygame.K_q: pygame.quit(); sys.exit()
            if event.key == pygame.K_w: sys.exit(5)
            if event.key == pygame.K_e: raise RuntimeError("no such key")
        if event.type == pygame.KEYUP: log.append(f"-{pygame.key.name(event.key)}")
        if event.type == pygame.TEXTINPUT: log.append(repr(event.text))
        if event.type == pygame.MOUSEBUTTONDOWN: log.append(f"down{event.button}{event.pos}")
        if event.type == pygame.MOUSEBUTTONUP: log.append(f"up{event.button}{event.pos}")
        if event.type == pygame.MOUSEWHEEL: log.append(f"wheel{event.y}")
        screen.fill((len(log) % 255, 0, 0)); pygame.display.flip()
"""


def test_every_control_arrives_also_in_a_game_that_waits_for_events(open_pygame) -> None:
    game = open_pygame("python3 game.py", ECHO)

    def new(name: str, **arguments) -> str:
        before = game.observe().text
        return game.act(name, arguments).text.removeprefix(before).strip()

    assert new("press", keys=["Shift", "a"], seconds=0.2) == "+left shift1 +a1 'A' -a -left shift"
    # the picture is 1280 pixels wide, and the game 1600
    assert new("click", x=640, y=360) == "down1(800, 450) up1(800, 450)"
    assert (
        new("click", x=0, y=0, button="right", double=True) == "down3(0, 0) up3(0, 0) down3(0, 0) up3(0, 0)"
    )
    assert new("drag", x=0, y=0, to_x=80, to_y=40) == "down1(0, 0) up1(100, 50)"
    assert new("scroll", x=8, y=8, down=2) == "down5(10, 10) up5(10, 10) down5(10, 10) up5(10, 10) wheel-2"
    assert "'H'" in new("type_text", text="Hi!") and "'!'" in game.observe().text
    assert game.act("press", {"keys": ["warp"]}).error == "There is no key warp."


def test_timers_and_clocks_follow_the_game(open_pygame) -> None:
    game = open_pygame("python3 game.py", ECHO)
    ticks, clock = map(float, game.observe().events[0].split())
    seen = game.act("wait", {"seconds": 10})
    later, then = map(float, seen.events[0].split())
    assert later - ticks == pytest.approx(40, abs=1) and then - clock == pytest.approx(10, abs=0.2)


def test_how_a_game_ends(open_pygame) -> None:
    game = open_pygame("python3 game.py", ECHO)
    seen = game.act("press", {"keys": ["q"]}, screenshot=True)
    assert (seen.status, seen.text) == ("over", "The game has closed itself.")
    assert seen.media_type == "image/png" and seen.screenshot
    assert game.act("wait", {"seconds": 1}).error == "The game has ended."
    assert game.reset().status == "playing"
    with pytest.raises(playtester.GameCrashed, match="exit code 5"):
        game.act("press", {"keys": ["w"]})
    game.reset()
    with pytest.raises(playtester.GameCrashed) as crash:
        game.act("press", {"keys": ["e"]})
    assert crash.value.log.endswith("RuntimeError: no such key")


def test_an_adapter_without_a_mistake(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    shutil.copy(STARFALL, tmp_path / "starfall.py")
    text = engine("pygame").settings(tmp_path)
    assert 'command = "python3 starfall.py"' in text
    (tmp_path / "playtester.toml").write_text(text, encoding="utf-8")
    findings = list(examine(load_settings(tmp_path)))
    assert {finding.mark for finding in findings} == {Mark.OK}, findings


def test_nothing_happens_when_nobody_tests(tmp_path) -> None:
    import subprocess

    code = "import sys, sitecustomize, pygame; "
    code += "print('playtester_pygame' in sys.modules, pygame.time.Clock.__module__)"
    start = STARFALL.parents[1] / "adapters" / "python" / "start"
    done = subprocess.run(
        [sys.executable, "-c", code],
        env={**os.environ, "PYTHONPATH": str(start)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.splitlines()[-1] == "False pygame.time"


def test_two_players_press_keys_in_the_same_frame(open_pygame, tmp_path) -> None:
    """Both boats have to follow the next fish together, or the net tears."""
    shutil.copy(STARFALL.with_name("two_boats.py"), tmp_path)
    game = open_pygame("python3 two_boats.py")
    assert game.info.players == ("red", "blue") and "together" in game.info.can
    seen = game.reset(seed=1)
    assert seen.text.startswith("Your boat is at y=120, blue's at y=200.")
    both = game.act_together({"red": ("up", {}), "blue": ("up", {})})
    assert both["red"].time == both["blue"].time == pytest.approx(0.37, abs=0.05)
    assert "blue's at y=1" in both["red"].text and "red's at y=" in both["blue"].text
    while seen.status == "playing":
        red, blue = (float(y) for y in re.findall(r"at y=(\d+)", seen.text))
        fish = [(float(x), float(y)) for x, y in re.findall(r"x=(\d+) y=(\d+)", seen.text)]
        away = min(fish)[1] - (red + blue) / 2 if fish else 0
        move = "rest" if abs(away) < 25 else "up" if away < 0 else "down"
        seen = game.act_together({"red": (move, {}), "blue": (move, {})})["red"]
    assert seen.status == "won"
    game.reset(seed=1)
    for _ in range(4):
        seen = game.act("down", player="blue")
    assert seen.status == game.observe(player="red").status == "lost"
    assert not game.act("up", player="red").ok
