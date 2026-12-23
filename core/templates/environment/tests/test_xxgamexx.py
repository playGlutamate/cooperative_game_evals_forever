from pathlib import Path

from xxgamexx.env import XxClassxX

from core.probes import probe_environment
from interfaces import Action, Status


def test_it_is_deterministic_and_resumes():
    checks = probe_environment(Path(__file__).resolve().parent.parent)
    assert all(check.passed for check in checks), checks


# If your levels are random and you can write a solver, let it win these 20 seeds too.
def test_every_seed_starts_a_game_that_can_be_played():
    for seed in range(20):
        game = XxClassxX()
        game.reset(seed)
        assert game.status() is Status.PLAYING, f"seed {seed} is over before anybody has moved"
        for name in game.action_names():
            game.step(Action(name))


def test_it_draws_itself():
    assert XxClassxX().render_png().startswith(b"\x89PNG")
