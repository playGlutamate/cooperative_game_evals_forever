from pathlib import Path

from xxgamexx.env import DIRECTIONS, XxClassxX

from core.probes import probe_environment
from interfaces import Action, Status


def walk_to(game, x, y):
    while game.state()["player"] != [x, y]:
        at_x, at_y = game.state()["player"]
        name = "right" if at_x < x else "left" if at_x > x else "down" if at_y < y else "up"
        game.step(Action(name))


def test_it_is_deterministic_and_resumes():
    checks = probe_environment(Path(__file__).resolve().parent.parent)
    assert all(check.passed for check in checks), checks


def test_every_seed_can_be_won():
    for seed in range(20):
        game = XxClassxX()
        game.reset(seed)
        assert game.status() is Status.PLAYING
        for stone in game.state()["stones"]:
            walk_to(game, *stone)
        assert game.status() is Status.WON


def test_it_draws_itself():
    assert XxClassxX().render_png().startswith(b"\x89PNG")
    assert set(XxClassxX().action_names()) == set(DIRECTIONS)
